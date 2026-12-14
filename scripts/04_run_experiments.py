# -*- coding: utf-8 -*-
"""复用建模脚本，按现场时刻采样，导出剧本比较、纯排队数据和校准误差。"""

import csv
from bisect import bisect_right
from statistics import mean, stdev
import importlib.util
import json
import math
import os
import re
import shutil
import struct
import time
import win32com.client

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROC_DIR = os.path.join(BASE_DIR, "processed_data")
DAT_DIR = os.path.join(PROC_DIR, "output_analyzer_dat")
TMP_DIR = os.path.join(PROC_DIR, "_tmp_exp_run")
os.makedirs(DAT_DIR, exist_ok=True)
os.makedirs(TMP_DIR, exist_ok=True)

REPS = 30

# t_{0.975, df} 用于 95% 置信区间半宽
T_CRIT_95 = {
    1: 12.7062, 2: 4.3027, 3: 3.1824, 4: 2.7764, 5: 2.5706,
    6: 2.4469, 7: 2.3646, 8: 2.3060, 9: 2.2622, 10: 2.2281,
    14: 2.1448, 19: 2.0930, 29: 2.0452,
}


def load_builder():
    builder_path = os.path.join(BASE_DIR, "scripts", "02_build_arena_model.py")
    spec = importlib.util.spec_from_file_location("westgate_builder", builder_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def mean_hw95(vals):
    n = len(vals)
    if n == 0:
        return 0.0, 0.0
    mu = sum(vals) / n
    if n < 2:
        return mu, 0.0
    var = sum((x - mu) ** 2 for x in vals) / (n - 1)
    t_val = T_CRIT_95[n - 1]
    return mu, t_val * math.sqrt(var / n)


def native_wait_stats(folder, scenario, n_reps):
    """直接汇总 Output Analyzer 的双精度等待值，避免 .out 中间舍入。"""
    result = {}
    for kind, unit in (("vis", "min"), ("campus", "sec")):
        name = f"{scenario}_{kind}_wait.dat"
        with open(os.path.join(folder, name), "rb") as stream:
            raw = stream.read().split(b"\x1a", 1)[1]
        obs = [(x, y) for x, y in struct.iter_unpack("<dd", raw) if x > 0]
        if [x for x, _ in obs] != list(range(1, n_reps + 1)):
            raise ValueError(f"Missing or unordered replications in {name}")
        avg, hw = mean_hw95([y for _, y in obs])
        result[f"{kind}_wait_avg_{unit}"] = round(avg, 3)
        result[f"{kind}_wait_hw95_{unit}"] = round(hw, 3)
    return result


def _f(s):
    return 0.0 if s in ("--", "") else float(s)


def parse_out_replications(out_path):
    """解析 Arena .out 文本报告中每次重复 (Replication 1..K) 的 Tally / DStat / Frequency / Output。"""
    with open(out_path, "r", encoding="latin1", errors="ignore") as f:
        text = f.read()

    # 按 "Summary for Replication k of N" 切分
    # 最后一段后跟全局均值表。若不截断，最后一次重复的 Output 会被总体均值覆盖。
    text = text.split("Output Summary for", 1)[0]
    chunks = re.split(r"Summary for Replication\s+\d+\s+of\s+\d+", text)
    reps = []
    num_pat = r"(?:--|-?\d*\.?\d+(?:[Ee][+-]?\d+)?)"
    for chunk in chunks[1:]:
        rep = {"tally": {}, "dstat": {}, "output": {}, "freq": {}}
        section = None
        last_freq_id = None
        for raw_line in chunk.splitlines():
            line = raw_line.rstrip()
            up = line.strip()
            if up == "TALLY VARIABLES":
                section = "tally"
                continue
            elif up == "DISCRETE-CHANGE VARIABLES":
                section = "dstat"
                continue
            elif up == "OUTPUTS":
                section = "output"
                continue
            elif up == "FREQUENCIES":
                section = "freq"
                continue
            elif up.startswith("Simulation run time") or up.startswith("ARENA Simulation Results"):
                section = None
                continue
            if not up or up.startswith("Identifier") or up.startswith("___") or up.startswith("--Occurrences--"):
                continue

            if section == "tally":
                m = re.match(
                    rf"^(\S+(?:\s+\S+)*?)\s{{2,}}({num_pat})\s+(?:\([^)]+\)|{num_pat})\s+({num_pat})\s+({num_pat})\s+(\d+)",
                    line.strip(),
                )
                if m:
                    rep["tally"][m.group(1).strip()] = {
                        "avg": _f(m.group(2)),
                        "min": _f(m.group(3)),
                        "max": _f(m.group(4)),
                        "obs": int(m.group(5)),
                    }
            elif section == "dstat":
                m = re.match(
                    rf"^(\S+(?:\s+\S+)*?)\s{{2,}}({num_pat})\s+(?:\([^)]+\)|{num_pat})\s+({num_pat})\s+({num_pat})\s+({num_pat})",
                    line.strip(),
                )
                if m:
                    rep["dstat"][m.group(1).strip()] = {
                        "avg": _f(m.group(2)),
                        "min": _f(m.group(3)),
                        "max": _f(m.group(4)),
                        "final": _f(m.group(5)),
                    }
            elif section == "output":
                m = re.match(rf"^(\S+(?:\s+\S+)*?)\s{{2,}}({num_pat})", line.strip())
                if m:
                    rep["output"][m.group(1).strip()] = _f(m.group(2))
            elif section == "freq":
                # 必须先判断缩进续行，避免类别名被误当成 Identifier!
                if raw_line.startswith(" ") and last_freq_id:
                    m_sub = re.match(
                        rf"^\s+([A-Za-z0-9_ ]+?)\s{{2,}}(\d+)\s+({num_pat})\s+({num_pat})",
                        raw_line,
                    )
                    if m_sub:
                        cat = m_sub.group(1).strip()
                        rep["freq"].setdefault(last_freq_id, {})[cat] = _f(m_sub.group(4))
                else:
                    m_full = re.match(
                        rf"^([A-Za-z_]\w*)\s{{2,}}([A-Za-z0-9_ ]+?)\s{{2,}}(\d+)\s+({num_pat})\s+({num_pat})",
                        raw_line,
                    )
                    if m_full:
                        last_freq_id = m_full.group(1).strip()
                        cat = m_full.group(2).strip()
                        rep["freq"].setdefault(last_freq_id, {})[cat] = _f(m_full.group(5))
        if rep["tally"] or rep["dstat"]:
            reps.append(rep)
    return reps


def read_dstat(dat_path, expected_reps):
    """Arena 每次重复以负时间标记结束，保留同一时刻的状态顺序。"""
    with open(dat_path, "rb") as stream:
        raw = stream.read()
    sep = raw.index(b"\x1a")
    payload = raw[sep + 1:]
    n_pairs = len(payload) // 16
    reps_series = []
    cur = []
    for k in range(n_pairs):
        x, y = struct.unpack_from("<dd", payload, k * 16)
        if x < 0:
            if cur:
                reps_series.append(cur)
                cur = []
        else:
            cur.append((x, y))
    if cur:
        reps_series.append(cur)
    if len(reps_series) != expected_reps:
        raise ValueError(f"Bad trajectory: {dat_path}, {len(reps_series)} replications")

    return reps_series


def parse_dstat_dat_trajectory(dat_path, sample_times, expected_reps):
    """Arena DStat 是分段常数。按观测时刻回取该时刻及以前的最后一项。"""
    reps_series = read_dstat(dat_path, expected_reps)
    avg_traj = []
    for t_target in sample_times:
        vals = []
        for ser in reps_series:
            # 阶梯函数: 取最后一个 x <= t_target 的 y 值
            v = ser[0][1]
            for x, y in ser:
                if x <= t_target + 1e-6:
                    v = y
                else:
                    break
            vals.append(v)
        avg_traj.append(round(sum(vals) / len(vals), 1))
    return avg_traj


def expand_counter(series):
    """展开累计人数。批次导致计数一次跳过多人，不能只留一个时刻。"""
    times = []
    for t, count in series:
        if not count.is_integer() or count < len(times):
            raise ValueError("Cumulative count must be a nondecreasing integer")
        times.extend([t] * (int(count) - len(times)))
    return times


def grouped_waits(scenario, n, offset):
    series = [read_dstat(os.path.join(TMP_DIR, scenario+suffix), n) for suffix in ("_joins.dat","_heads.dat")]
    early, late = [], []
    for joins, heads in zip(*series, strict=True):
        waits = [(a+offset, b-a) for a,b in zip(expand_counter(joins),expand_counter(heads))]
        for sample, group in (([w for t,w in waits if 4<=t<=7], early),
                              ([w for t,w in waits if t>=33], late)):
            if sample:
                group.append(mean(sample))
    return mean(early), mean(late)


def export_observation_checks(scenario="S0_Baseline", n=REPS):
    """独立于动画运行。只比较相同时段，不把主队离队数当成功入校数。"""
    def load_csv(name):
        with open(os.path.join(PROC_DIR, name), encoding="utf-8-sig") as stream:
            return list(csv.DictReader(stream))

    def output(name, records):
        with open(os.path.join(PROC_DIR, name), "w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=records[0].keys())
            writer.writeheader()
            writer.writerows(records)

    joins, heads = [[expand_counter(s) for s in read_dstat(
        os.path.join(TMP_DIR, scenario + suffix), n
    )] for suffix in ("_joins.dat", "_heads.dat")]
    reps = parse_out_replications(os.path.join(TMP_DIR, scenario + ".out"))
    pairs = list(zip(joins, heads, strict=True))
    for (arr, dep), rep in zip(pairs, reps, strict=True):
        total = rep["tally"]["Tally_Vis_TotalWait"]
        if len(arr) != rep["dstat"]["CountJoinsHistory"]["final"] or len(dep) != total["obs"]:
            raise ValueError("DStat counters disagree with Arena report")
        waits = [b-a for a, b in zip(arr, dep)]
        if min(waits) < -1e-6 or abs(mean(waits) - total["avg"]) > 0.001:
            raise ValueError("Reconstructed FIFO waits disagree with Arena tally")

    checks = []
    for r in load_csv("validation_wait_samples.csv"):
        t = float(r["enter_elapsed_min"])
        # 每次重复对附近一分钟内入队且到达队首的人取均值，再跨重复平均。
        # 不用零代替整个时段无人入队或都未到队首的情形。
        sample, nearest, matched_people = [], [], []
        for arr, dep in pairs:
            waits = [b-a for a, b in zip(arr, dep) if abs(a-t) <= 0.5]
            if waits:
                sample.append(mean(waits))
                matched_people.append(len(waits))
                # 打点器的追踪槽不保存到达记录 ID。另算最接近的一批，检查配对敏感性。
                closest = min(arr, key=lambda a: abs(a-t))
                group = [b-a for a,b in zip(arr,dep) if abs(a-closest)<1e-8]
                if group:
                    nearest.append(mean(group))
        if not sample:
            raise ValueError(f"No completed sidewalk waits near {t}")
        real = float(r["wait_sec"]) / 60
        checks.append(dict(sample=int(r["sample_idx"]), entry=r["enter_clock_hms"],
                           exit=r["exit_clock_hms"], observed_min=round(real, 3),
                           matched_mean_min=round(mean(sample), 4), matched_reps=len(sample),
                           previous_60s_people=r["people_previous_60s"], observed_sec=r["wait_sec"],
                           window_people_avg=round(mean(matched_people),1),
                           nearest_party_mean_sec=round(mean(nearest)*60,1) if nearest else "",
                           nearest_party_reps=len(nearest),
                           matched_mean_sec=round(mean(sample)*60,1),
                           matched_rep_sd_sec=round(stdev(sample)*60,1) if len(sample)>1 else "",
                           error_sec=round(mean(sample)*60-float(r["wait_sec"]),1),
                           error_min=round(mean(sample)-real, 3),
                           role="calibration" if int(r["sample_idx"]) <= 2 else "check"))
    output("wait_validation_comparison.csv", checks)

    with open(os.path.join(PROC_DIR, "arena_model_parameters.json"), encoding="utf8") as fh:
        horizon = json.load(fh)["simulation_length_min"]
    # 五分钟计数以通过或劝离为准。队首人数另列，便于核对边界。
    passed, rejected = [[expand_counter(s) for s in read_dstat(
        os.path.join(TMP_DIR, scenario+suffix), n
    )] for suffix in ("_passed.dat", "_rejected.dat")]
    for rep, (arr, dep), ok, no in zip(reps, pairs, passed, rejected, strict=True):
        if not (len(ok)+len(no) <= len(dep) and len(no)==rep["dstat"]["CountRejectionsHistory"]["final"]
                and len(ok) >= rep["output"]["Out_Passed"]):
            raise ValueError("Inconsistent gate completion counts")
    windows = []
    for r in load_csv("split_windows.csv"):
        lo, hi = float(r["start_elapsed_min"]), float(r["end_elapsed_min"])
        # 第一窗从开模之前开始，保留原始分流计数，但不推算缺失部分。
        matched = lo >= 0 and hi <= horizon
        counts = [bisect_right(dep, hi)-bisect_right(dep, lo) for dep in heads] if matched else []
        actual = int(r["total_people"])
        if matched:
            accepted, denied = [mean(bisect_right(seq,hi)-bisect_right(seq,lo) for seq in series)
                                for series in (passed, rejected)]
        windows.append(dict(start=r["start_hms"], end=r["end_hms"], observed_people=actual,
                            tail_arrivals=r["tail_arrivals_same_window"],
                            mean_left_line=round(mean(counts), 1) if counts else "",
                            observed_passed=r["passed_people"],
                            observed_rejected=int(float(r["rej_people"])),
                            simulated_passed=round(accepted,1) if matched else "",
                            simulated_rejected=round(denied,1) if matched else "",
                            simulated_total=round(accepted+denied,1) if matched else "",
                            error=round(accepted+denied-actual, 1) if matched else "",
                            role="check" if counts else "partial_window"))
    output("split_validation_comparison.csv", windows)


def attach_experiment_probes(builder, m, scen_id):
    """添加按入队时刻分组的等待统计，并导出原生队长轨迹和均值。"""
    # 扫描顶层与全部 Submodel 中的模块，重定向 .dat 路径
    by_name = {}
    targets = [m] + [m.Submodels.Item(k).Model for k in range(1, m.Submodels.Count + 1)]
    for tm in targets:
        for i in range(1, tm.Modules.Count + 1):
            md = tm.Modules.Item(i)
            try:
                by_name[md.Data("Name")] = md
            except Exception:
                pass

    # 必须传纯 ASCII 相对文件名 (SIMAN 校验拒绝绝对路径中的中文目录!), 运行后再拷贝至 output_analyzer_dat/
    if "Out_Vis_Wait_Avg" in by_name:
        by_name["Out_Vis_Wait_Avg"].SetData("DOutputFile", f"{scen_id}_vis_wait.dat")
    if "Out_Campus_Wait_Avg" in by_name:
        by_name["Out_Campus_Wait_Avg"].SetData("DOutputFile", f"{scen_id}_campus_wait.dat")
    # DStat 每次队长变化都会记录当前时刻和新值。
    # 两条累计曲线按 FIFO 序号还原单人等待，不增加实体、不影响选道。
    builder.create_var(m, "Var_HeadCount", init_val=0)
    for idx, (name, expr, suffix) in enumerate([
        ("CountJoins", "Var_Joined", "_joins.dat"),
        ("CountHeads", "Var_HeadCount", "_heads.dat"),
        ("CountGatePass", "Var_GatePassed", "_passed.dat"),
        ("CountRejections", "Var_Vis_Rejected", "_rejected.dat"),
    ]):
        probe = m.Modules.Create("AdvancedProcess", "Statistic", 8600+idx*400, 13700)
        for field, val in [("Name", name), ("Type", "Time-Persistent"), ("DExp", expr),
                           ("DLabel", name+"History"), ("DOutputFile", scen_id+suffix)]:
            probe.SetData(field, val)
    if "DStat_Total_Snake_Q" in by_name:
        by_name["DStat_Total_Snake_Q"].SetData("DOutputFile", f"{scen_id}_q_hist.dat")

    # 按累计入队与到达队首的时间序列在 Python 计算分组等待，节省学生版对象。
    stamp = by_name["Measure Sidewalk Wait"]
    stamp.SetData("Type(2)", "Variable")
    stamp.SetData("VName(2)", "Var_HeadCount")
    stamp.SetData("Value(2)", "Var_HeadCount + 1")
    out_specs = [
        ("Out_Passed", "Var_Vis_Passed", "Out_Passed"),
        ("Out_Vis_UsedTidal", "Var_Vis_UsedTidal", "Out_Vis_UsedTidal_Cnt"),
        ("Out_Redirected", "Var_Vis_Redirected", "Out_Redirected_Cnt"),
    ]
    for k, (nm, expr, lbl) in enumerate(out_specs):
        st = m.Modules.Create("AdvancedProcess", "Statistic", 6200 + k * 400, 13200)
        st.SetData("Name", nm)
        st.SetData("Type", "Output")
        st.SetData("DExp", expr)
        st.SetData("DLabel", lbl)


def run_one_scenario(app, builder, scen_id, overrides, demand_scale=1.0, n_reps=10, template=None, replay=True):
    """每种需求量用同源基线做副本。不会改动两个演示模型。"""
    tmp_doe = os.path.join(TMP_DIR, f"{scen_id}.doe")
    out_path = os.path.join(TMP_DIR, f"{scen_id}.out")
    for ext in (".doe", ".out", ".p", ".opw", ".err", ".db", "_vis_wait.dat", "_campus_wait.dat", "_q_hist.dat", "_joins.dat", "_heads.dat", "_passed.dat", "_rejected.dat"):
        p = os.path.join(TMP_DIR, f"{scen_id}{ext}")
        if os.path.exists(p):
            os.remove(p)

    if template is None:
        m = builder.build_master_model(
            app, tmp_doe, ctrl_overrides=overrides, demand_scale=demand_scale,
            n_reps=n_reps, add_animation=False, replay=replay,
        )
        attach_experiment_probes(builder, m, scen_id)
    else:
        shutil.copy2(template, tmp_doe)
        m = app.Models.Open(tmp_doe)
        m.QuietMode = True
        targets = dict(overrides)
        files = {"Out_Vis_Wait_Avg": "_vis_wait.dat", "Out_Campus_Wait_Avg": "_campus_wait.dat",
                 "DStat_Total_Snake_Q": "_q_hist.dat", "CountJoins": "_joins.dat", "CountHeads": "_heads.dat",
                 "CountGatePass": "_passed.dat", "CountRejections": "_rejected.dat"}
        for i in range(1, m.Modules.Count + 1):
            md = m.Modules.Item(i)
            try:
                name = md.Data("Name")
            except Exception:
                continue
            if name in targets:
                md.SetData("Initial Value(1)", str(targets.pop(name)))
            elif name in files:
                md.SetData("DOutputFile", scen_id + files.pop(name))
        if files or targets:
            m.Close()
            raise RuntimeError(f"Unresolved scenario fields: {files}, {targets}")
    if m.AreDemoLimitsExceeded:
        m.Close()
        raise RuntimeError(f"Experiment probe model exceeded limits on {scen_id}!")

    m.BatchMode = True
    m.QuietMode = True
    m.DisableReportDatabase = True
    m.DisplayDefaultReport = 0
    m.SaveAs(tmp_doe)
    m.Go(1)

    if m.State != 12:
        err_p = os.path.join(TMP_DIR, f"{scen_id}.err")
        state = m.State
        err_txt = open(err_p, "r", encoding="latin1", errors="ignore").read()[:1000] if os.path.exists(err_p) else ""
        m.End()
        m.Close()
        raise RuntimeError(f"{scen_id} failed State={state}: {err_txt}")

    m.End()
    if m.AreDemoLimitsExceeded:
        m.Close()
        raise RuntimeError("Arena demo limit exceeded after execution")
    m.Close()

    # 解析各次重复，再校验 Output Analyzer 原生文件。
    reps = parse_out_replications(out_path)
    if len(reps) != n_reps:
        raise RuntimeError(f"{scen_id}: expected {n_reps} reps in .out, parsed {len(reps)}")

    wait_stats = native_wait_stats(TMP_DIR, scen_id, n_reps)
    for suf in ("_vis_wait.dat", "_campus_wait.dat"):
        src_dat = os.path.join(TMP_DIR, f"{scen_id}{suf}")
        shutil.copy2(src_dat, os.path.join(DAT_DIR, f"{scen_id}{suf}"))

    # 首次快照用于初始化，最后一次在 14:30 之后。这两个点不能当成预测。
    with open(os.path.join(PROC_DIR, "validation_queue_trajectory.csv"), encoding="utf-8-sig") as fh:
        observed = [r for r in csv.DictReader(fh) if builder.PARAMS["start_min_after_1300"] < float(r["sim_min"]) <= 90]
    times = [float(r["elapsed_min"]) for r in observed]
    q_snap = parse_dstat_dat_trajectory(os.path.join(TMP_DIR, f"{scen_id}_q_hist.dat"), times, n_reps)
    errors = [abs(q - int(r["observed_queue"])) for q, r in zip(q_snap, observed)]

    def get_t(key, field="avg"):
        return [r["tally"][key][field] for r in reps]

    def get_d(key, field="avg"):
        return [r["dstat"][key][field] for r in reps]

    def get_o(key):
        return [r["output"][key] for r in reps]

    def get_f(cat):
        return [r["freq"].get("Sidewalk_Congestion_Level", {}).get(cat, 0.0) for r in reps]

    joined = get_d("CountJoinsHistory", "final")
    if replay:
        initial = builder.PARAMS["initial_backlog_people"]
        expected = [ms / 60000 for ms in builder.replay_arrivals()]
        for series in read_dstat(os.path.join(TMP_DIR, scen_id + "_joins.dat"), n_reps):
            observed_times = expand_counter(series)[initial:]
            if len(observed_times) != len(expected) or any(abs(a-b)>1e-6 for a,b in zip(observed_times,expected)):
                raise ValueError(f"Arrival replay does not match field records in {scen_id}")
    left = get_d("Total_Snake_Queue", "final")
    for start, end, n in zip(joined, left, get_t("Tally_Vis_TotalWait", "obs")):
        if start - end != n:
            raise ValueError(f"Sidewalk conservation failed: {start} - {end} != {n}")
    vis_max, _ = mean_hw95(get_t("Tally_Vis_TotalWait", "max"))
    early_avg, late_avg = grouped_waits(scen_id, n_reps, builder.PARAMS["start_min_after_1300"])
    st_avg, st_hw = mean_hw95(get_t("Tally_Stroller_Wait", "avg"))
    left_w, _ = mean_hw95(get_t("Left Wide Gate.Queue.WaitingTime", "avg"))
    q_avg, q_hw = mean_hw95(get_d("Total_Snake_Queue", "avg"))
    q_max, _ = mean_hw95(get_d("Total_Snake_Queue", "max"))
    tidal_act, _ = mean_hw95([x * 100.0 for x in get_d("Tidal_Gate_Active", "avg")])
    camp_o30, _ = mean_hw95([x * 100.0 for x in get_t("Tally_Campus_Over30s", "avg")])

    u_mid, _ = mean_hw95([x * 100.0 for x in get_d("Res_Gate_Mid.Utilization", "avg")])
    u_right, _ = mean_hw95([x * 100.0 for x in get_d("Res_Gate_Right.Utilization", "avg")])
    u_left, _ = mean_hw95([x * 100.0 for x in get_d("Res_Gate_Left.Utilization", "avg")])
    u_cfix, _ = mean_hw95([x * 100.0 for x in get_d("Res_Campus_Fixed.Utilization", "avg")])
    u_ctid, _ = mean_hw95([x * 100.0 for x in get_d("Res_Campus_Tidal.Utilization", "avg")])

    vis_pass, _ = mean_hw95(get_o("Out_Passed"))
    vis_rej, _ = mean_hw95(get_d("CountRejectionsHistory", "final"))
    diverted = get_o("Out_Redirected_Cnt")
    refusals = get_d("CountRejectionsHistory", "final")
    if any(not 0 <= count <= total for count, total in zip(diverted, refusals)):
        raise ValueError(f"Redirected count outside visitor refusals in {scen_id}")
    vis_tid, _ = mean_hw95(get_o("Out_Vis_UsedTidal_Cnt"))
    vis_str, _ = mean_hw95(get_t("Tally_Stroller_Wait", "obs"))
    camp_pass, _ = mean_hw95(get_t("Tally_Campus_WaitSec", "obs"))

    f_empty, _ = mean_hw95(get_f("Empty_0"))
    f_front, _ = mean_hw95(get_f("Front_1_45"))
    f_mod, _ = mean_hw95(get_f("Moderate_46_100"))
    f_heavy, _ = mean_hw95(get_f("Heavy_101_200"))
    f_over, _ = mean_hw95(get_f("OUT OF RANGE"))

    row = {
        "scenario": scen_id,
        "replications": n_reps,
        "demand_scale": demand_scale,
        "arrival_mode": "replay" if replay else "schedule_5min",
        "late_factor": overrides.get("Ctrl_LateFactor", builder.LATE_FACTOR),
        "recovery_stop_min": overrides.get("Ctrl_EndRecovery", builder.CAL["recovery_stop_min"]),
        "peak_factor": overrides.get("Ctrl_PeakFactor", builder.PEAK_FACTOR),
        "recovery_factor": overrides.get("Ctrl_Recovery", builder.RECOVERY_FACTOR),
        "redirect_share": overrides.get("Ctrl_RedirectShare", builder.REDIRECT_SHARE),
        "joined": round(mean_hw95(joined)[0], 2),
        "remaining_sidewalk": round(mean_hw95(left)[0], 2),
        "queue_mae": round(sum(errors)/len(errors), 2) if scen_id.startswith(("S0_", "Cal_")) else "",
        "middle_scans": round(mean_hw95(get_o("Res_Gate_Mid.NumberSeized"))[0], 2),
        "right_scans": round(mean_hw95(get_o("Res_Gate_Right.NumberSeized"))[0], 2),
        "vis_wait_avg_min": wait_stats["vis_wait_avg_min"],
        "vis_wait_hw95_min": wait_stats["vis_wait_hw95_min"],
        "vis_wait_max_min": round(vis_max, 3),
        "vis_early_wait_min": round(early_avg, 3),
        "vis_late_wait_min": round(late_avg, 3),
        "stroller_wait_avg_min": round(st_avg, 3),
        "stroller_wait_hw95_min": round(st_hw, 3),
        "left_gate_wait_min": round(left_w, 3),
        "snake_q_avg": round(q_avg, 3),
        "snake_q_hw95": round(q_hw, 3),
        "snake_q_max": round(q_max, 1),
        "tidal_active_pct": round(tidal_act, 2),
        "campus_wait_avg_sec": wait_stats["campus_wait_avg_sec"],
        "campus_wait_hw95_sec": wait_stats["campus_wait_hw95_sec"],
        "campus_over30s_pct": round(camp_o30, 2),
        "util_mid": round(u_mid, 2),
        "util_right": round(u_right, 2),
        "util_left": round(u_left, 2),
        "util_campus_fixed": round(u_cfix, 2),
        "util_campus_tidal": round(u_ctid, 2),
        "vis_passed": round(vis_pass, 1),
        "vis_rejected": round(vis_rej, 1),
        "vis_redirected": round(mean(diverted), 2),
        "vis_leaving": round(mean(refusals) - mean(diverted), 2),
        "realized_redirect_pct": round(100 * sum(diverted) / sum(refusals), 2) if sum(refusals) else 0,
        "vis_used_tidal": round(vis_tid, 1),
        "vis_stroller_pass": round(vis_str, 1),
        "campus_passed": round(camp_pass, 1),
        "freq_empty_pct": round(f_empty, 2),
        "freq_front_1_45_pct": round(f_front, 2),
        "freq_mod_46_100_pct": round(f_mod, 2),
        "freq_heavy_101_200_pct": round(f_heavy, 2),
        "freq_overflow_gt200_pct": round(f_over, 2),
    }
    return row, q_snap


def main():
    t0 = time.time()
    builder = load_builder()
    app = win32com.client.gencache.EnsureDispatch("Arena.Application")
    app.Visible = True
    experiments = [
        ("S0_Baseline", {}, 1.0),
        ("S1_Reminder", builder.REMINDER, 1.0),
        ("S2_Guidance", builder.GUIDANCE, 1.0),
        ("S3_Sharing", builder.SHARING, 1.0),
        ("S4_Combined", builder.COMBINED, 1.0),
        ("Sens_Reminder05", {"Ctrl_ReminderGain": 0.05}, 1.0),
        ("Sens_Reminder15", {"Ctrl_ReminderGain": 0.15}, 1.0),
        ("Cal_100", {"Ctrl_PeakFactor": 1.0, "Ctrl_Recovery": 1.0, "Ctrl_LateFactor": 1.0}, 1.0),
        ("Cal_NoBurst", {"Ctrl_Recovery": 1.0, "Ctrl_LateFactor": 1.0}, 1.0),
        ("Sens_Flat_S4", {**builder.COMBINED, "Ctrl_PeakFactor": 1.0, "Ctrl_Recovery": 1.0, "Ctrl_LateFactor": 1.0}, 1.0),
        ("Sens_Redirect30", {"Ctrl_RedirectShare": builder.REDIRECT_HIGH}, 1.0),
        ("Sens_Redirect30_S4", {**builder.COMBINED, "Ctrl_RedirectShare": builder.REDIRECT_HIGH}, 1.0),
        ("Schedule_S0", {}, 1.0),
        ("Schedule_S4", builder.COMBINED, 1.0),
        ("Stress_1.3x_Baseline", {}, 1.3),
        ("Stress_1.3x_Combined", builder.COMBINED, 1.3),
    ]

    rows = []
    trajs = {}
    templates = {}
    for idx, (scen_id, overrides, scale) in enumerate(experiments, start=1):
        print(f"[{idx:2d}/{len(experiments)}] Running {REPS} reps: {scen_id} (scale={scale}) ...")
        replay = not scen_id.startswith(("Schedule_", "Stress_"))
        key = (scale, replay)
        row, q_snap = run_one_scenario(app, builder, scen_id, overrides, demand_scale=scale,
                                       n_reps=REPS, template=templates.get(key), replay=replay)
        if not overrides:
            templates[key] = os.path.join(TMP_DIR, scen_id + ".doe")
        rows.append(row)
        trajs[scen_id] = q_snap
        print(
            f"   -> VisWait={row['vis_wait_avg_min']:.2f}±{row['vis_wait_hw95_min']:.2f}m "
            f"(Early={row['vis_early_wait_min']:.2f}m, Late={row['vis_late_wait_min']:.2f}m) | "
            f"Stroller={row['stroller_wait_avg_min']:.2f}m | Camp={row['campus_wait_avg_sec']:.1f}s "
            f"(>30s:{row['campus_over30s_pct']:.1f}%) | Q={row['snake_q_avg']:.1f} (Max {row['snake_q_max']:.0f}) | "
            f"Tidal={row['tidal_active_pct']:.1f}% | >100:{row['freq_heavy_101_200_pct']+row['freq_overflow_gt200_pct']:.1f}%"
        )

    export_observation_checks()
    csv_path = os.path.join(PROC_DIR, "arena_multi_rep_results.csv")
    with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    traj_path = os.path.join(PROC_DIR, "arena_q_trajectories.json")
    with open(traj_path, "w", encoding="utf-8") as f:
        json.dump(trajs, f, ensure_ascii=False, indent=2)

    # 保留被 Git 忽略的原生报告，方便抽查每次重复。
    print(f"\nAll {len(experiments)} scenarios x {REPS} reps completed in {time.time() - t0:.1f}s!")
    print("Saved CSV:", csv_path)
    print("Saved Trajectories:", traj_path)
    print("Saved Output Analyzer .dat files in:", DAT_DIR)


if __name__ == "__main__":
    main()
