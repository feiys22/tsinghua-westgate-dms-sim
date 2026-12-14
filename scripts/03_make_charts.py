"""依据 04 的同一批结果作图，校准和政策评价分开显示。"""
import csv
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "processed_data"
FIG = ROOT / "report" / "figures"
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / "_tmp_mpl"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

plt.rcParams.update({
    "font.sans-serif": ["Microsoft YaHei", "SimHei", "DejaVu Sans"],
    "axes.unicode_minus": False,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.spines.left": False, "axes.spines.bottom": False,
    "axes.axisbelow": True, "axes.titlelocation": "left",
    "axes.titleweight": "bold", "axes.titlepad": 14,
    "axes.labelcolor": "#334155", "text.color": "#132b42",
    "xtick.color": "#334155", "ytick.color": "#334155",
    "xtick.major.size": 0, "ytick.major.size": 0,
})
NAVY, BLUE, TEAL, RUST, GREY = "#19344d", "#3167b3", "#007970", "#be5429", "#75879c"
NAMES = ["S0 现状", "S1 提醒", "S2 引导", "S3 共享", "S4 组合"]
COLORS = [NAVY, BLUE, "#6f62a6", "#be6d24", TEAL]


def rows(file):
    with (DATA / file).open(encoding="utf-8-sig") as source:
        return list(csv.DictReader(source))


def panel(title, note, ratios=(1, 1)):
    fig, ax = plt.subplots(1, len(ratios), figsize=(14, 5.7), gridspec_kw={"width_ratios": ratios})
    fig.subplots_adjust(left=.055, right=.98, bottom=.20, top=.74, wspace=.24)
    fig.text(.04, .90, title, fontsize=18, weight="bold")
    fig.text(.04, .055, note, fontsize=10, color="#475569")
    for a in ax:
        a.grid(axis="y", color="#e4ebf1")
    return fig, ax


def bars(ax, title, data, names, colors, decimals=2, error=None):
    ax.set_title(title)
    x = np.arange(len(data))
    ax.bar(x, data, color=colors, width=.63, yerr=error, capsize=4,
           error_kw={"ecolor": NAVY, "elinewidth": 1.3})
    ax.set_xticks(x, names)
    high = max(data) * 1.25 or 1
    ax.set_ylim(0, high)
    for i, v in enumerate(data):
        ax.text(i, v + (error[i] if error else 0) + high*.025,
                f"{v:.{decimals}f}", ha="center", weight="bold", fontsize=10)


def save(fig, filename):
    fig.savefig(FIG / filename, dpi=165, facecolor="white")
    plt.close(fig)


def main():
    FIG.mkdir(parents=True, exist_ok=True)
    results = {row["scenario"]: row for row in rows("arena_multi_rep_results.csv")}
    main_ids = ["S0_Baseline", "S1_Reminder", "S2_Guidance", "S3_Sharing", "S4_Combined"]
    base = results[main_ids[0]]
    n = base["replications"]
    rates = ["S0_Baseline", "Sens_Redirect30", "S4_Combined", "Sens_Redirect30_S4"]
    default = float(base["redirect_share"])
    high = float(results["Sens_Redirect30"]["redirect_share"])
    if any(float(results[k]["redirect_share"]) != default for k in main_ids):
        raise ValueError("Main experiments must use the same rerouting probability")
    if high <= default or float(results[rates[-1]]["redirect_share"]) != high:
        raise ValueError("Check the high-rerouting scenarios")

    def values(key, ids=main_ids):
        return [float(results[k][key]) for k in ids]

    q = json.loads((DATA / "arena_q_trajectories.json").read_text(encoding="utf8"))
    snapshots = rows("validation_queue_trajectory.csv")
    checks = rows("wait_validation_comparison.csv")
    if len(checks) != 14 or [x["role"] for x in checks[:2]] != ["calibration"]*2:
        raise ValueError("Expected the two initial timers and twelve check timers")
    snapshots = [r for r in snapshots if float(r["sim_min"]) <= 90]
    previous = rows("baseline_reference_20261213.csv")
    old_q = {r["time"]:float(r["previous_S0"]) for r in previous if r["metric"]=="queue_people"}
    old_w = {r["time"]:float(r["previous_S0"]) for r in previous if r["metric"]=="wait_min"}
    old_series = [old_q[r["clock_hms"]] for r in snapshots[1:]]
    old_mae = np.mean([abs(v-int(r["observed_queue"])) for v,r in zip(old_series,snapshots[1:])])
    fig, (a,b,c) = panel("01    西门现场对照  |  队长与游客从入队到队首的等待时间",
        f"首点 266 人用于初始化。其余 16 个时点队长平均绝对误差从 {old_mae:.2f} 人降到 {float(base['queue_mae']):.2f} 人。现场每次跟踪 1 人，模拟取该时刻前后各 30 秒入队者的均值。", (1.85,1,1))
    fig.subplots_adjust(wspace=.19,top=.71)
    a.set_title("人行道队长（人）", fontsize=13)
    x = [float(r["sim_min"]) for r in snapshots]
    y = [int(r["observed_queue"]) for r in snapshots]
    with (DATA / "queue_validation_comparison.csv").open("w", encoding="utf-8-sig", newline="") as target:
        writer = csv.writer(target)
        writer.writerow(["clock_hms", "observed_people", "earlier_export", "flat", "no_burst", "calibrated_S0", "S0_minus_observed", "previous_S0", "schedule_S0"])
        for i, r in enumerate(snapshots[1:]):
            actual = int(r["observed_queue"])
            model = q["S0_Baseline"][i]
            writer.writerow([r["clock_hms"], actual, r["earlier_export_queue"],
                             q["Cal_100"][i], q["Cal_NoBurst"][i], model, round(model-actual, 1), old_series[i], q["Schedule_S0"][i]])

    a.plot(x, y, color=NAVY, lw=1.6)
    a.scatter(x[:6], y[:6], edgecolor=NAVY, facecolor="white", s=45, lw=1.6,
              label="长队估数", zorder=4)
    a.scatter(x[6:], y[6:], color=NAVY, s=32, label="短队计数", zorder=4)
    a.plot(x[1:], old_series, "--", color=GREY, lw=1.8, label="上版 S0")
    a.plot(x[1:], q["S0_Baseline"], "o-", color=TEAL, lw=2.3, ms=4, label="新版 S0")
    ticks = range(0, 91, 15)
    a.set_xticks(list(ticks), [f"{13+t//60}:{t%60:02}" for t in ticks], fontsize=9)
    a.set_ylim(0, 310)
    a.legend(frameon=False, loc="upper right", fontsize=9)
    for ax, subset, factor, ceiling, title in [
        (b, checks[:2], 1, 24, "参与校准的两次等待（分钟）"),
        (c, checks[2:4], 60, 350, "消散阶段的两次等待（秒）"),
    ]:
        ax.set_title(title, fontsize=12)
        for i,(label, color, vals) in enumerate([
            ("现场计时", NAVY, [float(r["observed_sec"])/60 for r in subset]),
            ("上版 S0", "#98a7b8", [old_w[r["entry"]] for r in subset]),
            ("新版 S0", TEAL, [float(r["matched_mean_min"]) for r in subset]),
        ]):
            rect = ax.bar(np.arange(2)+.26*(i-1), np.array(vals)*factor, width=.235, label=label, color=color)
            ax.bar_label(rect, fmt="%.1f", padding=4, fontsize=9)
        ax.set_xticks([0,1], [r["entry"] for r in subset], fontsize=10)
        ax.set_ylim(0, ceiling)
        ax.set_xlabel("入队时刻", labelpad=6, fontsize=9)
    b.legend(frameon=False, loc="lower left", bbox_to_anchor=(-.03,1.15), ncol=3, fontsize=10)
    save(fig, "fig1_validation_queue_and_wait.png")

    windows = [r for r in rows("split_validation_comparison.csv") if r["role"] == "check"]
    fig, (a,b) = panel("05    现场核对  |  后段 10 次等待与 6 个闸机计数窗口",
        "左图按入队时刻匹配。右图按实际计数时长统计通过者和劝离者，剔除跨越仿真起点的首窗。计数可能有遗漏，未补填差额。", (1.1, 1))
    late = checks[4:]
    mae = np.mean([abs(float(r["error_sec"])) for r in late])
    a.set_title(f"后段等待（秒）    平均绝对误差 {mae:.1f} 秒", fontsize=13)
    for i,r in enumerate(late):
        a.plot([i,i], [float(r["observed_sec"]),float(r["matched_mean_sec"])], color="#c6d1de", lw=2, zorder=1)
    for field, label, color in [("observed_min", "现场计时", NAVY), ("matched_mean_min", "新版 S0", TEAL)]:
        a.scatter(range(len(late)), [60*float(x[field]) for x in late], label=label, color=color, s=45)
    a.set_xticks(range(len(late)), [x["entry"][:5] for x in late], rotation=40)
    a.set_ylim(0, 80)
    a.legend(frameon=False, ncol=2, loc="upper left")
    b.set_title("通过与劝离总人数（按窗口开始时间）", fontsize=13)
    for i, (field, label, color) in enumerate([
            ("observed_people","现场记录",NAVY), ("simulated_total","新版 S0",TEAL)]):
        vals = [float(x[field]) for x in windows]
        rect = b.bar(np.arange(len(vals)) + .4*(i-.5), vals, width=.37, label=label, color=color)
        b.bar_label(rect, fmt="%.0f", padding=3, fontsize=9)
    b.set_xticks(range(len(windows)), [x["start"][:5] for x in windows])
    b.set_ylim(0, 131)
    b.legend(frameon=False, ncol=2, loc="upper left")
    save(fig, "fig5_observation_checks.png")

    fig, axes = panel("02    五种方案  |  游客排队与师生通行",
        f"各方案回放相同的周日到达记录，游客口劝离者中设 {default:.0%} 转入师生队列。每组 {n} 次重复，误差线为均值的 95% t 置信区间。")
    for a, metric, unit, title in zip(axes, ["vis", "campus"], ["min", "sec"],
                                      ["人行道平均等待（分钟）", "师生平均等待（秒）"]):
        bars(a, title, values(f"{metric}_wait_avg_{unit}"), NAMES, COLORS,
             error=values(f"{metric}_wait_hw95_{unit}"))
    save(fig, "fig2_scenario_kpi_comparison.png")

    fig, (a, b) = panel("03    闸机使用  |  分流人数与忙碌时长",
        "刷证人次按开始占用资源统计，含未获准入校的尝试。利用率表示闸机忙碌时间占比，受单次服务耗时影响。")
    for ax, title, keys in [(a, "中右闸机平均服务人次", ["middle_scans", "right_scans"]),
                            (b, "闸机平均利用率（%）", ["util_mid", "util_right", "util_left", "util_campus_fixed", "util_campus_tidal"])]:
        ax.set_title(title)
        for j, key in enumerate(keys):
            w = .78 / len(keys)
            ax.bar(np.arange(5) + (j - (len(keys)-1)/2)*w, values(key), width=w*.93,
                   label=["中道", "右道", "左宽道", "师生专用", "可共享道"][j], color=COLORS[j])
        ax.set_xticks(np.arange(5), NAMES)
        ax.set_ylim(0, 118 if ax == b else 1000)
        ax.legend(frameon=False, ncol=len(keys), loc="upper left", fontsize=9)
    save(fig, "fig3_gate_utilization_balance.png")

    fig, (a, b) = panel("04    提醒效果与客流压力  |  两类假设分开测试",
        "左图回放周日到达。右图各组均用 5 分钟分段随机到达，压力情景同时放大初始人数和游客批到达率，师生直接到达率不变。")
    reminders = ["S0_Baseline", "Sens_Reminder05", "S1_Reminder", "Sens_Reminder15"]
    stress = ["Schedule_S0", "Schedule_S4", "Stress_1.3x_Baseline", "Stress_1.3x_Combined"]
    bars(a, "提醒后人行道平均等待（分钟）", values("vis_wait_avg_min", reminders),
         ["0%", "缩短 5%", "缩短 10%", "缩短 15%"], [NAVY, GREY, BLUE, TEAL],
         error=values("vis_wait_hw95_min", reminders))
    bars(b, "14:30 仍在人行道排队的人数", values("remaining_sidewalk", stress),
         ["S0 常规", "S4 常规", "S0 ×1.3", "S4 ×1.3"], [NAVY, TEAL, NAVY, TEAL], decimals=1)
    save(fig, "fig4_sensitivity_and_stress.png")

    fig, axes = panel("06    师生预约转道  |  提高转入比例对师生通行的影响",
        f"仅在游客口被拒绝的人中分流。{default:.0%} 为时间戳试算，{high:.0%} 为敏感性情景。每组 {n} 次重复，师生直接到达率保持不变。",
        (1, 1, 1))
    for ax, field, label, decimals in [
        (axes[0], "vis_redirected", "每轮转往师生入口（人）", 1),
        (axes[1], "campus_wait_avg_sec", "师生平均等待（秒）", 2),
        (axes[2], "campus_over30s_pct", "师生等待超过 30 秒（%）", 2),
    ]:
        means = values(field, rates)
        for i, rate in enumerate([default, high]):
            bars_at = np.arange(2) + (i - .5) * .39
            rects = ax.bar(bars_at, means[i::2], width=.35, color=[TEAL, RUST][i],
                           label=f"转入 {rate:.0%}")
            ax.bar_label(rects, fmt=f"%.{decimals}f", padding=4, fontsize=11)
        ax.set_xticks([0, 1], ["S0 现状", "S4 组合"])
        ax.set_title(label, fontsize=13)
        ax.set_ylim(0, max(means) * 1.35)
        ax.legend(frameon=False, loc="upper left", ncol=2, fontsize=10)
    save(fig, "fig6_campus_rerouting.png")


if __name__ == "__main__":
    main()
