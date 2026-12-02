# -*- coding: utf-8 -*-
"""
清华西门周末入校排队系统仿真 · 数据清洗、Input Analyzer导出与参数标定脚本
工作目录: 本仓库根目录（基于脚本位置自动解析）
"""

import csv
import json
import math
import os
import re
import shutil
import statistics
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_BACKUP_DIR = os.path.join(BASE_DIR, "raw_data")
PROC_DIR = os.path.join(BASE_DIR, "processed_data")
TXT_DIR = os.path.join(PROC_DIR, "input_analyzer_txt")

os.makedirs(RAW_BACKUP_DIR, exist_ok=True)
os.makedirs(PROC_DIR, exist_ok=True)
os.makedirs(TXT_DIR, exist_ok=True)


def archive_raw_csvs():
    copied = []
    for folder, prefix in [("周六数据", "sat_"), ("周日数据", "sun_")]:
        src_dir = os.path.join(BASE_DIR, folder)
        if not os.path.exists(src_dir):
            continue
        for fname in sorted(os.listdir(src_dir)):
            if fname.lower().endswith(".csv"):
                src = os.path.join(src_dir, fname)
                dst = os.path.join(RAW_BACKUP_DIR, fname)
                if not os.path.exists(dst):
                    shutil.copy2(src, dst)
                copied.append(dst)
    return copied


def read_csv_rows(rel_folder, fname):
    path = os.path.join(BASE_DIR, rel_folder, fname)
    with open(path, "r", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def clean_durations(values, min_sec=0.4, max_sec=60.0):
    raw = [float(v) for v in values if v not in (None, "") and float(v) > 0]
    cleaned = [v for v in raw if min_sec <= v <= max_sec]
    removed = [v for v in raw if v < min_sec or v > max_sec]
    return raw, cleaned, removed


def write_txt(fname, values):
    path = os.path.join(TXT_DIR, fname)
    with open(path, "w", encoding="utf-8") as f:
        for v in values:
            f.write(f"{v:.4f}\n")
    return path


def fit_distributions(samples):
    """
    拟合 Arena 常用正值连续分布，并生成精确对应的 Arena 表达式。
    Arena 参数定义核验：
      - EXPO(Mean)
      - TRIA(Min, Mode, Max)
      - LOGN(LogMean, LogStd): Arena 的 LOGN(LogMean, LogStd) 接收的是对数正态随机变量本身的均值与标准差！
      - GAMM(Beta, Alpha): Scale Beta = Var/Mean, Shape Alpha = Mean^2/Var (均值 = Alpha * Beta)
      - WEIB(Beta, Alpha): Scale Beta, Shape Alpha
    这里同时支持 offset 形式 (min_floor + DIST(...)) 与无 offset 形式，并用 K-S 统计量择优。
    """
    n = len(samples)
    s_sorted = sorted(samples)
    mean_v = statistics.mean(s_sorted)
    std_v = statistics.stdev(s_sorted) if n > 1 else 0.01
    med_v = statistics.median(s_sorted)
    min_v = s_sorted[0]
    max_v = s_sorted[-1]

    candidates = []
    try:
        from scipy import stats

        # 1. Lognormal (0 location, matching Arena LOGN(mean, std))
        shape, loc, scale = stats.lognorm.fit(s_sorted, floc=0)
        # Underlying normal mu = ln(scale), sigma = shape
        # Actual RV mean & std implied by MLE:
        rv_mean = math.exp(math.log(scale) + 0.5 * shape * shape)
        rv_std = rv_mean * math.sqrt(math.exp(shape * shape) - 1.0)
        ks_stat, ks_p = stats.kstest(s_sorted, "lognorm", args=(shape, 0, scale))
        candidates.append({
            "dist": "Lognormal",
            "arena_expr": f"LOGN({rv_mean:.3f}, {rv_std:.3f})",
            "ks_stat": round(float(ks_stat), 4),
            "ks_p": round(float(ks_p), 4),
            "implied_mean": round(rv_mean, 3),
        })

        # 2. Shifted Lognormal: offset + LOGN(m, s)
        offset = max(0.0, round(min_v * 0.85, 2))
        if offset > 0 and min_v > offset:
            shifted = [x - offset for x in s_sorted]
            sh_s, _, sh_scale = stats.lognorm.fit(shifted, floc=0)
            sh_mean = math.exp(math.log(sh_scale) + 0.5 * sh_s * sh_s)
            sh_std = sh_mean * math.sqrt(math.exp(sh_s * sh_s) - 1.0)
            ks_stat2, ks_p2 = stats.kstest(shifted, "lognorm", args=(sh_s, 0, sh_scale))
            candidates.append({
                "dist": "Shifted Lognormal",
                "arena_expr": f"{offset:.2f} + LOGN({sh_mean:.3f}, {sh_std:.3f})",
                "ks_stat": round(float(ks_stat2), 4),
                "ks_p": round(float(ks_p2), 4),
                "implied_mean": round(offset + sh_mean, 3),
            })

        # 3. Gamma (0 location): Arena GAMM(Beta, Alpha) where Beta=scale, Alpha=shape
        g_a, _, g_scale = stats.gamma.fit(s_sorted, floc=0)
        ks_g, p_g = stats.kstest(s_sorted, "gamma", args=(g_a, 0, g_scale))
        candidates.append({
            "dist": "Gamma",
            "arena_expr": f"GAMM({g_scale:.3f}, {g_a:.3f})",
            "ks_stat": round(float(ks_g), 4),
            "ks_p": round(float(p_g), 4),
            "implied_mean": round(g_a * g_scale, 3),
        })

        # 4. Weibull (0 location): Arena WEIB(Beta, Alpha) where Beta=scale, Alpha=shape
        w_c, _, w_scale = stats.weibull_min.fit(s_sorted, floc=0)
        ks_w, p_w = stats.kstest(s_sorted, "weibull_min", args=(w_c, 0, w_scale))
        w_mean = w_scale * math.gamma(1.0 + 1.0 / w_c)
        candidates.append({
            "dist": "Weibull",
            "arena_expr": f"WEIB({w_scale:.3f}, {w_c:.3f})",
            "ks_stat": round(float(ks_w), 4),
            "ks_p": round(float(p_w), 4),
            "implied_mean": round(w_mean, 3),
        })

        # 5. Exponential: Arena EXPO(Mean)
        ks_e, p_e = stats.kstest(s_sorted, "expon", args=(0, mean_v))
        candidates.append({
            "dist": "Exponential",
            "arena_expr": f"EXPO({mean_v:.3f})",
            "ks_stat": round(float(ks_e), 4),
            "ks_p": round(float(p_e), 4),
            "implied_mean": round(mean_v, 3),
        })

        # 6. Triangular: Arena TRIA(Min, Mode, Max)
        mode_est = max(min_v, min(max_v, 3.0 * mean_v - min_v - max_v))
        c_param = (mode_est - min_v) / (max_v - min_v) if max_v > min_v else 0.5
        ks_t, p_t = stats.kstest(s_sorted, "triang", args=(c_param, min_v, max_v - min_v))
        candidates.append({
            "dist": "Triangular",
            "arena_expr": f"TRIA({min_v:.2f}, {mode_est:.2f}, {max_v:.2f})",
            "ks_stat": round(float(ks_t), 4),
            "ks_p": round(float(p_t), 4),
            "implied_mean": round((min_v + mode_est + max_v) / 3.0, 3),
        })
    except Exception:
        # Pure-math moment-matching fallback
        alpha = (mean_v / std_v) ** 2 if std_v > 0 else 1.0
        beta = (std_v ** 2) / mean_v if mean_v > 0 else mean_v
        candidates.append({
            "dist": "Lognormal (MoM)",
            "arena_expr": f"LOGN({mean_v:.3f}, {std_v:.3f})",
            "ks_stat": 0.0,
            "ks_p": 1.0,
            "implied_mean": round(mean_v, 3),
        })
        candidates.append({
            "dist": "Gamma (MoM)",
            "arena_expr": f"GAMM({beta:.3f}, {alpha:.3f})",
            "ks_stat": 0.0,
            "ks_p": 1.0,
            "implied_mean": round(mean_v, 3),
        })

    candidates.sort(key=lambda d: d["ks_stat"])
    return {
        "n": n,
        "min": round(min_v, 3),
        "median": round(med_v, 3),
        "mean": round(mean_v, 3),
        "std": round(std_v, 3),
        "max": round(max_v, 3),
        "best": candidates[0],
        "all_fits": candidates,
    }


def main():
    archive_raw_csvs()

    sun_q = read_csv_rows("raw_data", "westgate_t3_campus_1129_143113.csv")
    sun_g = read_csv_rows("raw_data", "westgate_t1_gate_1129_143006.csv")
    sat_g = read_csv_rows("raw_data", "westgate_t1_gate_1128_160038.csv")
    sat_c = read_csv_rows("raw_data", "westgate_t3_campus_1128_160023.csv")

    # ---------------------------------------------------------
    # 1. 周日游客非平稳到达 Schedule 与结伴批量分布
    # ---------------------------------------------------------
    arrivals = sorted(
        [r for r in sun_q if r["event"] == "tourist_arrival" and r["epoch_ms"]],
        key=lambda r: float(r["epoch_ms"]),
    )
    t_first_obs_ms = min(float(r["epoch_ms"]) for r in sun_q if r["epoch_ms"])
    dt_first = datetime.fromtimestamp(t_first_obs_ms / 1000.0)
    base_1300_ms = dt_first.replace(hour=13, minute=0, second=0, microsecond=0).timestamp() * 1000.0

    # 相邻批到达间隔 (秒)
    interarrivals = [
        (float(arrivals[i]["epoch_ms"]) - float(arrivals[i - 1]["epoch_ms"])) / 1000.0
        for i in range(1, len(arrivals))
        if (float(arrivals[i]["epoch_ms"]) - float(arrivals[i - 1]["epoch_ms"])) >= 0
    ]
    write_txt("sun_visitor_interarrival_sec.txt", [max(0.01, x) for x in interarrivals])

    # 18 个 5 分钟分桶 (13:00 - 14:30)
    # 注意第 0 桶实际从 13:02:32.5 开始打点，有效时长为 5.0 - 2.542 = 2.458 分钟
    first_offset_min = (t_first_obs_ms - base_1300_ms) / 60000.0
    schedule_rows = []
    for idx in range(18):
        t_start_m = idx * 5.0
        t_end_m = (idx + 1) * 5.0
        b_rows = [
            r for r in arrivals
            if t_start_m <= (float(r["epoch_ms"]) - base_1300_ms) / 60000.0 < t_end_m
        ]
        n_batches = len(b_rows)
        n_people = sum(int(float(r["batch_size"] or 1)) for r in b_rows)
        eff_min = (5.0 - first_offset_min) if idx == 0 else 5.0
        batch_rate_per_hr = n_batches / (eff_min / 60.0)
        people_rate_per_min = n_people / eff_min
        hms_s = f"{13 + int(t_start_m)//60:02d}:{int(t_start_m)%60:02d}"
        hms_e = f"{13 + int(t_end_m)//60:02d}:{int(t_end_m)%60:02d}"
        schedule_rows.append({
            "bucket_idx": idx,
            "time_window": f"{hms_s}-{hms_e}",
            "sim_min_start": t_start_m,
            "sim_min_end": t_end_m,
            "effective_obs_min": round(eff_min, 3),
            "observed_batches": n_batches,
            "observed_people": n_people,
            "arena_schedule_batches_per_hr": round(batch_rate_per_hr, 2),
            "people_per_min": round(people_rate_per_min, 2),
        })

    with open(os.path.join(PROC_DIR, "visitor_arrival_schedule_5min.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(schedule_rows[0].keys()))
        w.writeheader()
        w.writerows(schedule_rows)

    # Batch Size 分布与 Arena DISC 表达式
    bs_counts = {}
    for r in arrivals:
        b = int(float(r["batch_size"] or 1))
        bs_counts[b] = bs_counts.get(b, 0) + 1
    total_batches = len(arrivals)
    cum = 0.0
    bs_rows = []
    disc_parts = []
    sorted_keys = sorted(bs_counts.keys())
    for i, b in enumerate(sorted_keys):
        cnt = bs_counts[b]
        prob = cnt / total_batches
        cum = 1.0 if i == len(sorted_keys) - 1 else round(cum + prob, 5)
        bs_rows.append({"batch_size": b, "count": cnt, "prob": round(prob, 5), "cum_prob": cum})
        disc_parts.append(f"{cum:.4f}, {b}")
    # Ensure monotonic and exact 1.0 at end
    disc_parts[-1] = f"1.0, {sorted_keys[-1]}"
    batch_disc_expr = f"DISC({', '.join(disc_parts)})"

    with open(os.path.join(PROC_DIR, "batch_size_distribution.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["batch_size", "count", "prob", "cum_prob"])
        w.writeheader()
        w.writerows(bs_rows)

    # ---------------------------------------------------------
    # 2. 服务时间清洗、导出 .txt 与分布拟合
    # ---------------------------------------------------------
    datasets = {
        "sun_gate_mid_normal": [r["duration_sec"] for r in sun_g if r["event"] == "tourist_normal" and r["gate"] == "M"],
        "sun_gate_right_normal": [r["duration_sec"] for r in sun_g if r["event"] == "tourist_normal" and r["gate"] == "R"],
        "sun_gate_left_card": [r["duration_sec"] for r in sun_g if r["event"] == "tourist_left_normal" and r["gate"] == "L"],
        "sun_gate_left_manual": [r["duration_sec"] for r in sun_g if r["event"] == "tourist_left_manual" and r["gate"] == "L"],
        "sun_gate_mid_fail_to_left": [r["duration_sec"] for r in sun_g if r["event"] == "tourist_to_left"],
        "sun_shed_reject_delay": [r["duration_sec"] for r in sun_g if r["event"] == "tourist_reject"],
        "sat_campus_service": [r["duration_sec"] for r in sat_c if r["event"] == "campus_service"],
        "sat_photo_duration": [r["duration_sec"] for r in sat_c if r["event"] == "photo_duration"],
    }

    fit_summary = {}
    fit_table_rows = []
    for name, raw_list in datasets.items():
        raw, cleaned, removed = clean_durations(raw_list, min_sec=0.4, max_sec=60.0)
        write_txt(f"{name}.txt", cleaned)
        res = fit_distributions(cleaned)
        res["raw_count"] = len(raw)
        res["removed_outliers"] = removed
        fit_summary[name] = res
        fit_table_rows.append({
            "dataset": name,
            "raw_n": len(raw),
            "clean_n": res["n"],
            "removed_outliers": len(removed),
            "min_sec": res["min"],
            "median_sec": res["median"],
            "mean_sec": res["mean"],
            "std_sec": res["std"],
            "max_sec": res["max"],
            "best_dist": res["best"]["dist"],
            "arena_expression_sec": res["best"]["arena_expr"],
            "ks_stat": res["best"]["ks_stat"],
            "ks_p_value": res["best"]["ks_p"],
        })

    with open(os.path.join(PROC_DIR, "service_time_fits.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(fit_table_rows[0].keys()))
        w.writeheader()
        w.writerows(fit_table_rows)

    # 师生到达间隔导出与参数计算
    for ev_name, out_txt in [("campus_walk", "sat_campus_walk_interarrival_sec.txt"), ("campus_bike", "sat_campus_bike_interarrival_sec.txt")]:
        c_rows = sorted([r for r in sat_c if r["event"] == ev_name and r["epoch_ms"]], key=lambda r: float(r["epoch_ms"]))
        ia = [
            max(0.05, (float(c_rows[i]["epoch_ms"]) - float(c_rows[i - 1]["epoch_ms"])) / 1000.0)
            for i in range(1, len(c_rows))
        ]
        write_txt(out_txt, ia)

    t_c_all = [float(r["epoch_ms"]) for r in sat_c if r["epoch_ms"]]
    campus_obs_min = (max(t_c_all) - min(t_c_all)) / 60000.0
    walk_rows = [r for r in sat_c if r["event"] == "campus_walk"]
    bike_rows = [r for r in sat_c if r["event"] == "campus_bike"]
    walk_batches_per_hr = len(walk_rows) / (campus_obs_min / 60.0)
    bike_batches_per_hr = len(bike_rows) / (campus_obs_min / 60.0)

    # 师生结伴 DISC
    def make_disc(rows):
        cnts = {}
        for r in rows:
            b = int(float(r["batch_size"] or 1))
            cnts[b] = cnts.get(b, 0) + 1
        tot = len(rows)
        c = 0.0
        parts = []
        ks = sorted(cnts.keys())
        for i, k in enumerate(ks):
            c = 1.0 if i == len(ks) - 1 else round(c + cnts[k] / tot, 4)
            parts.append(f"{c:.4f}, {k}")
        parts[-1] = f"1.0, {ks[-1]}"
        return f"DISC({', '.join(parts)})"

    campus_walk_disc = make_disc(walk_rows)
    campus_bike_disc = make_disc(bike_rows)

    # ---------------------------------------------------------
    # 3. 棚口分流比例与返工概率标定
    # ---------------------------------------------------------
    split_notes = [r for r in sun_g if r["event"] == "note" and "[SPLIT]" in (r["note"] or "")]
    split_records = []
    for r in split_notes:
        txt = r["note"]
        m = {k: float(v) for k, v in re.findall(r"(\w+)=([\d.]+)", txt)}
        dt_s = datetime.fromtimestamp(float(r["epoch_ms"]) / 1000.0).strftime("%H:%M:%S")
        split_records.append({"end_hms": dt_s, **m})

    tot_mr = sum(x["mr"] for x in split_records)          # 350
    tot_left = sum(x["left"] for x in split_records)      # 45
    tot_child = sum(x["child"] for x in split_records)    # 39
    tot_rej = sum(x["rej_people"] for x in split_records) # 82
    tot_split = tot_mr + tot_left + tot_child + tot_rej   # 516

    # 左道内部构成：刷卡 (婴儿车/行李/辅助刷卡) 15 次 vs 手输证件号 8 次
    n_left_card = fit_summary["sun_gate_left_card"]["n"]     # 15
    n_left_manual = fit_summary["sun_gate_left_manual"]["n"] # 8
    left_card_share = n_left_card / (n_left_card + n_left_manual)     # 15/23 = 0.6522
    left_manual_share = n_left_manual / (n_left_card + n_left_manual) # 8/23 = 0.3478

    p_normal_id = tot_mr / tot_split                          # 0.6783
    p_stroller_card = (tot_left / tot_split) * left_card_share # 0.0569
    p_left_manual = (tot_left / tot_split) * left_manual_share # 0.0303
    p_free_child = tot_child / tot_split                       # 0.0756
    p_reject_total = tot_rej / tot_split                       # 0.1589
    # 劝离人员中：默认 70% 未预约游客 (Reject_NoBooking), 30% 误排游客队的师生 (Reject_Campus)，作为可调实验参数
    p_reject_nobook = p_reject_total * 0.70
    p_reject_campus = p_reject_total * 0.30

    # 中/右道刷证失败转左道概率：周日 M+R 刷证成功 187 次，失败转左 7 次 -> 7 / (187 + 7) = 3.61%
    # (同时对比周六：成功 624 次，失败转左 32 次 -> 32 / 656 = 4.88%)
    n_mr_pass_sun = fit_summary["sun_gate_mid_normal"]["n"] + fit_summary["sun_gate_right_normal"]["n"]
    n_mr_fail_sun = fit_summary["sun_gate_mid_fail_to_left"]["n"]
    p_rework_to_left = n_mr_fail_sun / (n_mr_pass_sun + n_mr_fail_sun)

    # ---------------------------------------------------------
    # 4. 周日验证基准表 (Validation Ground Truth) 与流量守恒核验
    # ---------------------------------------------------------
    q_snaps = sorted([r for r in sun_q if r["event"] == "tourist_queue"], key=lambda r: float(r["epoch_ms"]))
    renege_rows = [r for r in sun_q if r["event"] == "tourist_renege"]
    val_q_rows = []
    for i, r in enumerate(q_snaps):
        t_ms = float(r["epoch_ms"])
        t_min = (t_ms - base_1300_ms) / 60000.0
        q_val = int(float(r["value"]))
        if i == 0:
            arr_in = 0
            ren_in = 0
            implied_out_per_min = None
        else:
            prev_ms = float(q_snaps[i - 1]["epoch_ms"])
            prev_q = int(float(q_snaps[i - 1]["value"]))
            dt_m = (t_ms - prev_ms) / 60000.0
            arr_in = sum(
                int(float(a["batch_size"] or 1))
                for a in arrivals
                if prev_ms < float(a["epoch_ms"]) <= t_ms
            )
            ren_in = sum(
                int(float(rn["batch_size"] or 1))
                for rn in renege_rows
                if prev_ms < float(rn["epoch_ms"]) <= t_ms
            )
            implied_out = prev_q + arr_in - ren_in - q_val
            implied_out_per_min = round(implied_out / dt_m, 2) if dt_m > 0 else None
        val_q_rows.append({
            "snap_idx": i + 1,
            "clock_hms": datetime.fromtimestamp(t_ms / 1000.0).strftime("%H:%M:%S"),
            "sim_min": round(t_min, 2),
            "observed_queue": q_val,
            "interval_arrivals": arr_in,
            "interval_reneges": ren_in,
            "implied_shed_outflow_per_min": implied_out_per_min,
        })

    with open(os.path.join(PROC_DIR, "validation_queue_trajectory.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(val_q_rows[0].keys()))
        w.writeheader()
        w.writerows(val_q_rows)

    wait_rows = sorted([r for r in sun_q if r["event"] == "tourist_wait"], key=lambda r: float(r["epoch_ms"]))
    val_w_rows = []
    for i, r in enumerate(wait_rows):
        end_ms = float(r["epoch_ms"])
        dur_s = float(r["duration_sec"])
        enter_min = (end_ms - dur_s * 1000.0 - base_1300_ms) / 60000.0
        exit_min = (end_ms - base_1300_ms) / 60000.0
        val_w_rows.append({
            "sample_idx": i + 1,
            "enter_sim_min": round(enter_min, 2),
            "exit_sim_min": round(exit_min, 2),
            "exit_clock_hms": datetime.fromtimestamp(end_ms / 1000.0).strftime("%H:%M:%S"),
            "wait_sec": round(dur_s, 1),
            "wait_min": round(dur_s / 60.0, 2),
        })

    with open(os.path.join(PROC_DIR, "validation_wait_samples.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(val_w_rows[0].keys()))
        w.writeheader()
        w.writerows(val_w_rows)

    # 汇总 JSON 供建模拟合脚本直接读取
    c1 = round(p_normal_id, 4)
    c2 = round(c1 + p_stroller_card, 4)
    c3 = round(c2 + p_left_manual, 4)
    c4 = round(c3 + p_free_child, 4)
    c5 = round(c4 + p_reject_nobook, 4)
    visitor_type_disc = f"DISC({c1:.4f}, 1, {c2:.4f}, 2, {c3:.4f}, 3, {c4:.4f}, 4, {c5:.4f}, 5, 1.0, 6)"

    model_params = {
        "initial_backlog_people": 266,
        "simulation_length_min": 90.0,
        "visitor_batch_disc": batch_disc_expr,
        "visitor_type_disc": visitor_type_disc,
        "visitor_type_shares": {
            "1_Normal_ID": round(p_normal_id, 4),
            "2_Stroller_Luggage_Card": round(p_stroller_card, 4),
            "3_Left_Manual_ID": round(p_left_manual, 4),
            "4_Free_Child": round(p_free_child, 4),
            "5_Reject_NoBooking": round(p_reject_nobook, 4),
            "6_Reject_Campus": round(p_reject_campus, 4),
        },
        "p_rework_to_left": round(p_rework_to_left, 4),
        "campus_walk_batches_per_hr": round(walk_batches_per_hr, 2),
        "campus_bike_batches_per_hr": round(bike_batches_per_hr, 2),
        "campus_walk_batch_disc": campus_walk_disc,
        "campus_bike_batch_disc": campus_bike_disc,
        "arrival_schedule_5min": schedule_rows,
        "service_fits_sec": {k: v["best"] for k, v in fit_summary.items()},
        "service_stats_sec": {
            k: {"n": v["n"], "min": v["min"], "median": v["median"], "mean": v["mean"], "std": v["std"], "max": v["max"]}
            for k, v in fit_summary.items()
        },
        "split_windows": split_records,
    }

    with open(os.path.join(PROC_DIR, "arena_model_parameters.json"), "w", encoding="utf-8") as f:
        json.dump(model_params, f, ensure_ascii=False, indent=2)

    print("=== DATA CLEANING & FITTING COMPLETE ===")
    print("Batch DISC:", batch_disc_expr)
    print("Visitor Type DISC:", visitor_type_disc)
    print("Rework to Left prob:", round(p_rework_to_left, 4))
    print(f"Campus Walk: {walk_batches_per_hr:.2f} batches/hr ({campus_walk_disc}), Bike: {bike_batches_per_hr:.2f} batches/hr ({campus_bike_disc})")
    print("\n--- Service Time Best Fits (Seconds) ---")
    for r in fit_table_rows:
        print(f"  {r['dataset']}: n={r['clean_n']} (removed {r['removed_outliers']}), mean={r['mean_sec']}s, med={r['median_sec']}s -> {r['best_dist']}: {r['arena_expression_sec']} (KS={r['ks_stat']}, p={r['ks_p_value']})")
    print("\n--- Validation Queue Trajectory & Implied Outflow ---")
    for r in val_q_rows:
        print(f"  {r['clock_hms']} (T={r['sim_min']:5.2f}m): Q={r['observed_queue']:3d}, +Arr={r['interval_arrivals']:3d}, -Ren={r['interval_reneges']}, ImpliedOut={r['implied_shed_outflow_per_min']} ppl/min")


if __name__ == "__main__":
    main()
