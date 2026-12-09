# -*- coding: utf-8 -*-
"""
清华西门周末入校排队系统仿真 · 10 场景 × 10 次重复全自动 Arena 实验引擎
功能:
  1. 复用 scripts/02_build_arena_model.py 同一套标定逻辑 (无动画高速模式, 100% 同源随机数流);
  2. 为全部 10 组实验生成 10 次重复均值、95% Student-t 半宽、拥堵频次占比 (Frequency) 与 5 分钟队长轨迹;
  3. 同步导出 Arena 原生 Output Analyzer 所需的 10-Rep .dat 文件至 processed_data/output_analyzer_dat/;
  4. 写入 processed_data/arena_multi_rep_results.csv 与 processed_data/arena_q_trajectories.json。
"""

import csv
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
    t_val = T_CRIT_95.get(n - 1, 2.2622)
    return mu, t_val * math.sqrt(var / n)


def _f(s):
    return 0.0 if s in ("--", "") else float(s)


def parse_out_replications(out_path):
    """解析 Arena .out 文本报告中每次重复 (Replication 1..K) 的 Tally / DStat / Frequency / Output。"""
    with open(out_path, "r", encoding="latin1", errors="ignore") as f:
        text = f.read()

    # 按 "Summary for Replication k of N" 切分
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


def parse_dstat_dat_trajectory(dat_path, sample_times=None):
    """
    解析 Arena Time-Persistent Statistic 导出的 .dat 文件 (\x1a 后为 IEEE-754 float64 对 (t, val))，
    在 sample_times = [0, 5, 10, ..., 90] 处做阶梯插值，返回全部重复的均值轨迹。
    """
    if sample_times is None:
        sample_times = [float(t) for t in range(0, 95, 5)]
    if not os.path.exists(dat_path):
        return [0.0 for _ in sample_times]
    raw = open(dat_path, "rb").read()
    sep = raw.find(b"\x1a")
    if sep < 0:
        return [0.0 for _ in sample_times]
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
    if not reps_series:
        return [0.0 for _ in sample_times]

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


def attach_experiment_probes(builder, m, scen_id):
    """
    在无动画实验副本中挂接 4 个纯只读探测模块 (零随机抽样, 100% 保持原模型随机数流!):
      - Early (13:04-13:07) 与 Late (13:33-14:30) 游客等待 Tally;
      - 在 Update Tidal Queue Snap 中顺手写入 5 分钟间隔队长快照数组 Arr_QSnap(1..19);
      - 将 Output Analyzer .dat 导出路径重定向至 processed_data/output_analyzer_dat/。
    """
    # 1. 递归扫描顶层与全部 Submodel 中的模块，重定向 .dat 路径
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
    # 直接让 DStat_Total_Snake_Q 顺手输出连续队列轨迹 .dat (单次运行即得10次重复均值轨迹, 零多余 Go!)
    if "DStat_Total_Snake_Q" in by_name:
        by_name["DStat_Total_Snake_Q"].SetData("DOutputFile", f"{scen_id}_q_hist.dat")

    # 零新增流程模块: 直接在 Update Visitor KPI 里追加 4 个只读累加变量记录 Early/Late 均值 (严格用 Attr_WaitMin 不含出闸步行!)
    for vnm in ("Var_Early_Sum", "Var_Early_Cnt", "Var_Late_Sum", "Var_Late_Cnt"):
        builder.create_var(m, vnm, init_val=0, clear_opt="System")

    asg_vis_ok = by_name.get("Update Visitor KPI") or by_name["Update Visitor Counters"]
    wait_expr = "Attr_WaitMin" if "Update Visitor KPI" in by_name else "(TNOW - Attr_ArriveTime)"
    extra_asg = [
        ("Var_Early_Sum", f"Var_Early_Sum + ((Attr_ArriveTime >= 4.0) && (Attr_ArriveTime <= 7.0)) * {wait_expr}"),
        ("Var_Early_Cnt", "Var_Early_Cnt + ((Attr_ArriveTime >= 4.0) && (Attr_ArriveTime <= 7.0))"),
        ("Var_Late_Sum",  f"Var_Late_Sum + (Attr_ArriveTime >= 33.0) * {wait_expr}"),
        ("Var_Late_Cnt",  "Var_Late_Cnt + (Attr_ArriveTime >= 33.0)"),
    ]
    for idx, (vnm, expr) in enumerate(extra_asg, start=5):
        asg_vis_ok.SetData(f"Type({idx})", "Variable")
        asg_vis_ok.SetData(f"VName({idx})", vnm)
        asg_vis_ok.SetData(f"Value({idx})", expr)

    # 追加 2 个轻量 Output 统计量，让 Arena 每次重复自动把 Early/Late 均值、拒绝数、潮汐分流数写进 .out!
    out_specs = [
        ("Out_Early_Wait", "Var_Early_Sum / MX(Var_Early_Cnt, 1)", "Out_Early_Wait_Min"),
        ("Out_Late_Wait",  "Var_Late_Sum / MX(Var_Late_Cnt, 1)",  "Out_Late_Wait_Min"),
        ("Out_Vis_Rejected", "Var_Vis_Rejected", "Out_Vis_Rejected_Cnt"),
        ("Out_Vis_UsedTidal", "Var_Vis_UsedTidal", "Out_Vis_UsedTidal_Cnt"),
    ]
    for k, (nm, expr, lbl) in enumerate(out_specs):
        st = m.Modules.Create("AdvancedProcess", "Statistic", 6200 + k * 400, 13200)
        st.SetData("Name", nm)
        st.SetData("Type", "Output")
        st.SetData("DExp", expr)
        st.SetData("DLabel", lbl)


def run_one_scenario(app, builder, scen_id, overrides, demand_scale=1.0, n_reps=10):
    tmp_doe = os.path.join(TMP_DIR, f"{scen_id}.doe")
    out_path = os.path.join(TMP_DIR, f"{scen_id}.out")
    for ext in (".doe", ".out", ".p", ".opw", ".err", ".db"):
        p = os.path.join(TMP_DIR, f"{scen_id}{ext}")
        if os.path.exists(p):
            try:
                os.remove(p)
            except Exception:
                pass

    m = builder.build_master_model(
        app, tmp_doe, ctrl_overrides=overrides, demand_scale=demand_scale,
        n_reps=n_reps, add_animation=False, scenario_badge=scen_id, layout_mode="B"
    )
    attach_experiment_probes(builder, m, scen_id)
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
        err_txt = open(err_p, "r", encoding="latin1", errors="ignore").read()[:1000] if os.path.exists(err_p) else ""
        m.End()
        m.Close()
        raise RuntimeError(f"{scen_id} failed State={m.State}: {err_txt}")

    m.End()
    m.Close()

    # 先解析完整的 10-Rep .out 报告、10-Rep 连续轨迹 .dat，并拷贝 Output Analyzer .dat!
    reps = parse_out_replications(out_path)
    if len(reps) != n_reps:
        raise RuntimeError(f"{scen_id}: expected {n_reps} reps in .out, parsed {len(reps)}")

    for suf in ("_vis_wait.dat", "_campus_wait.dat"):
        src_dat = os.path.join(TMP_DIR, f"{scen_id}{suf}")
        if os.path.exists(src_dat):
            shutil.copy2(src_dat, os.path.join(DAT_DIR, f"{scen_id}{suf}"))

    q_snap = parse_dstat_dat_trajectory(os.path.join(TMP_DIR, f"{scen_id}_q_hist.dat"))

    def get_t(key, field="avg"):
        return [r["tally"].get(key, {}).get(field, 0.0) for r in reps]

    def get_d(key, field="avg"):
        return [r["dstat"].get(key, {}).get(field, 0.0) for r in reps]

    def get_o(key):
        return [r["output"].get(key, 0.0) for r in reps]

    def get_f(cat):
        return [r["freq"].get("Sidewalk_Congestion_Level", {}).get(cat, 0.0) for r in reps]

    vis_avg, vis_hw = mean_hw95(get_t("Tally_Vis_TotalWait", "avg"))
    vis_max, _ = mean_hw95(get_t("Tally_Vis_TotalWait", "max"))
    early_avg, _ = mean_hw95(get_o("Out_Early_Wait_Min"))
    late_avg, _ = mean_hw95(get_o("Out_Late_Wait_Min"))
    st_avg, st_hw = mean_hw95(get_t("Tally_Stroller_Wait", "avg"))
    left_w, _ = mean_hw95(get_t("Left Wide Gate.Queue.WaitingTime", "avg"))
    q_avg, q_hw = mean_hw95(get_d("Total_Snake_Queue", "avg"))
    q_max, _ = mean_hw95(get_d("Total_Snake_Queue", "max"))
    tidal_act, _ = mean_hw95([x * 100.0 for x in get_d("Tidal_Gate_Active", "avg")])
    camp_avg, camp_hw = mean_hw95(get_t("Tally_Campus_WaitSec", "avg"))
    camp_o30, _ = mean_hw95([x * 100.0 for x in get_t("Tally_Campus_Over30s", "avg")])

    u_mid, _ = mean_hw95([x * 100.0 for x in get_d("Res_Gate_Mid.Utilization", "avg")])
    u_right, _ = mean_hw95([x * 100.0 for x in get_d("Res_Gate_Right.Utilization", "avg")])
    u_left, _ = mean_hw95([x * 100.0 for x in get_d("Res_Gate_Left.Utilization", "avg")])
    u_cfix, _ = mean_hw95([x * 100.0 for x in get_d("Res_Campus_Fixed.Utilization", "avg")])
    u_ctid, _ = mean_hw95([x * 100.0 for x in get_d("Res_Campus_Tidal.Utilization", "avg")])

    vis_pass, _ = mean_hw95(get_t("Tally_Vis_TotalWait", "obs"))
    vis_rej, _ = mean_hw95(get_o("Out_Vis_Rejected_Cnt"))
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
        "vis_wait_avg_min": round(vis_avg, 3),
        "vis_wait_hw95_min": round(vis_hw, 3),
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
        "campus_wait_avg_sec": round(camp_avg, 3),
        "campus_wait_hw95_sec": round(camp_hw, 3),
        "campus_over30s_pct": round(camp_o30, 2),
        "util_mid": round(u_mid, 2),
        "util_right": round(u_right, 2),
        "util_left": round(u_left, 2),
        "util_campus_fixed": round(u_cfix, 2),
        "util_campus_tidal": round(u_ctid, 2),
        "vis_passed": round(vis_pass, 1),
        "vis_rejected": round(vis_rej, 1),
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
    for i in range(app.Models.Count, 0, -1):
        mm = app.Models.Item(i)
        if mm.Name != "Model1":
            if mm.State != 0:
                mm.End()
            mm.QuietMode = True
            mm.Close()

    experiments = [
        ("S0_Baseline",           {"Ctrl_PreScreen": 0, "Ctrl_BorrowMode": 0}, 1.0),
        ("S1_PreScreen",          {"Ctrl_PreScreen": 1, "Ctrl_BorrowMode": 0}, 1.0),
        ("S2_StaticBorrow_1Gate", {"Ctrl_PreScreen": 0, "Ctrl_BorrowMode": 1}, 1.0),
        ("S3_DynamicTidal_N40",   {"Ctrl_PreScreen": 0, "Ctrl_BorrowMode": 2, "Ctrl_TidalOpen": 40, "Ctrl_TidalClose": 15}, 1.0),
        ("S4_Combined_Optimal",   {"Ctrl_PreScreen": 1, "Ctrl_BorrowMode": 2, "Ctrl_TidalOpen": 40, "Ctrl_TidalClose": 15}, 1.0),
        ("Sens_Tidal_N20",        {"Ctrl_PreScreen": 0, "Ctrl_BorrowMode": 2, "Ctrl_TidalOpen": 20, "Ctrl_TidalClose": 10}, 1.0),
        ("Sens_Tidal_N60",        {"Ctrl_PreScreen": 0, "Ctrl_BorrowMode": 2, "Ctrl_TidalOpen": 60, "Ctrl_TidalClose": 20}, 1.0),
        ("Sens_MidBias_0.50",     {"Ctrl_PreScreen": 0, "Ctrl_BorrowMode": 0, "Ctrl_MidPrefBias": 0.50}, 1.0),
        ("Stress_1.3x_Baseline",  {"Ctrl_PreScreen": 0, "Ctrl_BorrowMode": 0}, 1.3),
        ("Stress_1.3x_Combined",  {"Ctrl_PreScreen": 1, "Ctrl_BorrowMode": 2, "Ctrl_TidalOpen": 40, "Ctrl_TidalClose": 15}, 1.3),
    ]

    rows = []
    trajs = {}
    for idx, (scen_id, overrides, scale) in enumerate(experiments, start=1):
        print(f"[{idx:2d}/{len(experiments)}] Running 10 reps: {scen_id} (scale={scale}) ...")
        row, q_snap = run_one_scenario(app, builder, scen_id, overrides, demand_scale=scale, n_reps=10)
        rows.append(row)
        trajs[scen_id] = q_snap
        print(
            f"   -> VisWait={row['vis_wait_avg_min']:.2f}±{row['vis_wait_hw95_min']:.2f}m "
            f"(Early={row['vis_early_wait_min']:.2f}m, Late={row['vis_late_wait_min']:.2f}m) | "
            f"Stroller={row['stroller_wait_avg_min']:.2f}m | Camp={row['campus_wait_avg_sec']:.1f}s "
            f"(>30s:{row['campus_over30s_pct']:.1f}%) | Q={row['snake_q_avg']:.1f} (Max {row['snake_q_max']:.0f}) | "
            f"Tidal={row['tidal_active_pct']:.1f}% | >100:{row['freq_heavy_101_200_pct']+row['freq_overflow_gt200_pct']:.1f}%"
        )

    csv_path = os.path.join(PROC_DIR, "arena_multi_rep_results.csv")
    with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    traj_path = os.path.join(PROC_DIR, "arena_q_trajectories.json")
    with open(traj_path, "w", encoding="utf-8") as f:
        json.dump(trajs, f, ensure_ascii=False, indent=2)

    shutil.rmtree(TMP_DIR, ignore_errors=True)
    print(f"\nAll {len(experiments)} scenarios x 10 reps completed in {time.time() - t0:.1f}s!")
    print("Saved CSV:", csv_path)
    print("Saved Trajectories:", traj_path)
    print("Saved Output Analyzer .dat files in:", DAT_DIR)


if __name__ == "__main__":
    main()
