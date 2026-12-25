# -*- coding: utf-8 -*-
"""Generate publication-grade academic figures (300 DPI) and compile the formal Markdown report."""

import csv
import json
import os
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "processed_data"
REPORT = ROOT / "report"
FIG = REPORT / "figures"
TMP = D / "_tmp_global"
TMP.mkdir(exist_ok=True)
FIG.mkdir(exist_ok=True)
os.environ.update(TEMP=str(TMP), TMP=str(TMP), MPLCONFIGDIR=str(TMP))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.colors import LinearSegmentedColormap
import numpy as np
from PIL import Image, ImageOps
from scipy import stats

# Formal academic publication palette (pure black typography, print/grayscale-safe restrained data tones)
C_INK = "#111111"
C_DARK = "#262626"
C_GRAY = "#6E6E6E"
C_LIGHT = "#B8B8B8"
C_PALE = "#EAEAEA"
C_PINE = "#265947"
C_BRICK = "#993322"
C_AMBER = "#9A6B26"

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["SimHei", "Microsoft YaHei", "DejaVu Sans"],
    "mathtext.fontset": "stix",
    "font.size": 9.5,
    "axes.titlesize": 10.0,
    "axes.labelsize": 9.5,
    "xtick.labelsize": 8.8,
    "ytick.labelsize": 8.8,
    "legend.fontsize": 8.5,
    "axes.unicode_minus": False,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.spines.bottom": True,
    "axes.spines.left": True,
    "axes.edgecolor": C_INK,
    "axes.linewidth": 0.85,
    "axes.axisbelow": True,
    "xtick.color": C_INK,
    "ytick.color": C_INK,
    "xtick.major.width": 0.8,
    "ytick.major.width": 0.8,
    "xtick.major.size": 3.5,
    "ytick.major.size": 3.5,
    "text.color": C_INK,
    "axes.labelcolor": C_INK,
    "axes.titlecolor": C_INK,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
})


def read_csv(name):
    with (D / name).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def save_fig(fig, filename):
    out = FIG / filename
    fig.savefig(out, dpi=300, bbox_inches="tight", pad_inches=0.08, facecolor="white")
    plt.close(fig)


def add_hairline_border(src_path, dst_path, crop_box=None, border_px=2, color="#CCCCCC"):
    with Image.open(src_path) as im:
        img = im.crop(crop_box) if crop_box else im.copy()
        img = img.convert("RGB")
        bordered = ImageOps.expand(img, border=border_px, fill=color)
        bordered.save(dst_path)


def make_static_assets():
    # Fig 1 & Fig 7: West Gate baseline and optimized layout maps
    anim_dir = ROOT / "arena_model" / "assets" / "animation"
    add_hairline_border(anim_dir / "S0.png", FIG / "fig01_layout_s0.png", crop_box=(0, 0, 1600, 900))
    add_hairline_border(anim_dir / "Full.png", FIG / "fig07_layout_full.png", crop_box=(0, 0, 1600, 900))
    # Fig 2, 5, 13: Clean hairline-bordered native tool screenshots
    add_hairline_border(FIG / "field_timer_tool.png", FIG / "fig02_timer_tool.png")
    add_hairline_border(FIG / "arena_input_analyzer.png", FIG / "fig05_input_analyzer.png")
    add_hairline_border(D / "output_analyzer_S0_Full.png", FIG / "fig13_output_analyzer.png")


def make_fig03_arrivals_and_batches():
    buckets = read_csv("visitor_arrival_schedule_5min.csv")
    batches = read_csv("batch_size_distribution.csv")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.2, 3.65), gridspec_kw={"width_ratios": [1.55, 1.0]}, layout="constrained")

    # (a) 5-min arrival rates (people/min) vs nominal capacity
    xs = np.arange(len(buckets))
    rates = [float(b["people_per_min"]) for b in buckets]
    colors = [C_LIGHT] + [C_BRICK if r >= 20.0 else C_DARK for r in rates[1:]]
    ax1.bar(xs, rates, color=colors, width=0.72, edgecolor=C_INK, linewidth=0.4)
    ax1.axhline(15.85, color=C_GRAY, ls="--", lw=1.1, label="周日平均到达率 (15.85 人/分)")
    ax1.axhline(27.21, color=C_PINE, ls="-.", lw=1.2, label="中右双道无偏理论能力 (27.21 人/分)")
    for i, r in enumerate(rates):
        if i == 0 or r >= 20.0:
            ax1.text(i, r + 0.65, f"{r:.1f}", ha="center", va="bottom", fontsize=7.8)
    ax1.set_xticks(xs[1::2])
    ax1.set_xticklabels([buckets[i]["time_window"][:5] for i in xs[1::2]], rotation=0)
    ax1.set_xlim(-0.7, 17.7)
    ax1.set_ylim(0, 35.0)
    ax1.set_xlabel("观测时段起点（周日 13:02–14:30）")
    ax1.set_ylabel("到达速率（人/分钟）")
    ax1.set_title("(a) 游客分时段到达速率与名义通行能力对照", loc="left", pad=8)
    ax1.grid(axis="y", color=C_PALE, ls="--", lw=0.6)
    ax1.legend(frameon=False, loc="upper left", ncol=2, fontsize=7.8)

    # (b) Batch size distribution (people share vs batch share)
    sizes = [int(r["batch_size"]) for r in batches]
    counts = [int(r["count"]) for r in batches]
    people = [s * c for s, c in zip(sizes, counts)]
    tot_b = sum(counts)
    tot_p = sum(people)
    b_pct = [c / tot_b * 100 for c in counts]
    p_pct = [p / tot_p * 100 for p in people]
    idx = np.arange(len(sizes))
    w = 0.36
    ax2.bar(idx - w / 2, b_pct, width=w, color=C_DARK, label="占到达批数比例")
    ax2.bar(idx + w / 2, p_pct, width=w, color=C_LIGHT, edgecolor=C_INK, lw=0.5, label="占到达总人数比例")
    ax2.set_xticks(idx)
    ax2.set_xticklabels([str(s) for s in sizes])
    ax2.set_ylim(0, 74)
    ax2.set_xlabel("单批同行人数（人/批）")
    ax2.set_ylabel("占比（%）")
    ax2.set_title("(b) 游客结伴批量分布（831 批，1,386 人）", loc="left", pad=8)
    ax2.grid(axis="y", color=C_PALE, ls="--", lw=0.6)
    ax2.legend(frameon=False, loc="upper right", fontsize=8.0)
    ax2.annotate("结伴(≥2人)占总人数的 62.1%", xy=(1.2, 26), xytext=(2.4, 44),
                 arrowprops=dict(arrowstyle="->", color=C_INK, lw=0.8), fontsize=8.2)

    save_fig(fig, "fig03_arrivals_and_batches.png")


def make_fig04_service_fits():
    fig, axes = plt.subplots(1, 2, figsize=(10.0, 3.45), layout="constrained")
    grid = np.linspace(0.05, 29.0, 400)
    specs = [
        ("mid", "(a) 中道普通刷证（n = 92，Gamma 拟合）", stats.gamma(4.871, scale=0.940), 4.58, C_DARK),
        ("right", "(b) 右道普通刷证（n = 95，Lognormal 拟合）",
         stats.lognorm(np.sqrt(np.log1p((3.632 / 5.958) ** 2)),
                       scale=5.958 * np.exp(-0.5 * np.log1p((3.632 / 5.958) ** 2))), 6.00, C_BRICK),
    ]
    for ax, (gate, title, dist, mean_s, col) in zip(axes, specs):
        obs = np.loadtxt(D / "input_analyzer_txt" / f"sun_gate_{gate}_normal.txt", encoding="utf-8-sig")
        ax.hist(obs, bins=np.arange(0, 31, 1.5), density=True, color=C_LIGHT, alpha=0.55,
                edgecolor=C_INK, linewidth=0.5, label="现场样本直方图")
        ax.plot(grid, dist.pdf(grid), lw=2.0, color=col, label="拟合概率密度曲线")
        ax.axvline(mean_s, color=col, ls="--", lw=1.1, label=f"样本均值 ({mean_s:.2f} s)")
        ax.set_title(title, loc="left", pad=8)
        ax.set_xlim(0, 29)
        ax.set_ylim(0, 0.28)
        ax.set_xlabel("相邻通过服务耗时（秒）")
        ax.grid(axis="y", color=C_PALE, ls="--", lw=0.6)
        ax.legend(frameon=False, loc="upper right", fontsize=8.2)
    axes[0].set_ylabel("概率密度")
    save_fig(fig, "fig04_service_fits.png")


def make_fig06_model_architecture():
    """Clean orthogonal-routed black/grayscale engineering architecture diagram of the Arena 16.20 model."""
    fig, ax = plt.subplots(figsize=(10.6, 5.8))
    ax.set_xlim(0, 106)
    ax.set_ylim(0, 62)
    ax.axis("off")

    def box(x, y, w, h, title, sub="", fill="#FFFFFF", lw=1.0, ls="-", title_size=8.4):
        rect = mpatches.FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0.25,rounding_size=0.6",
            facecolor=fill, edgecolor=C_INK, linewidth=lw, linestyle=ls, zorder=3
        )
        ax.add_patch(rect)
        if sub:
            ax.text(x + w / 2, y + h * 0.67, title, ha="center", va="center",
                    fontsize=title_size, fontweight="bold", color=C_INK, zorder=4)
            ax.text(x + w / 2, y + h * 0.28, sub, ha="center", va="center",
                    fontsize=7.1, color="#333333", linespacing=1.28, zorder=4)
        else:
            ax.text(x + w / 2, y + h / 2, title, ha="center", va="center",
                    fontsize=title_size, fontweight="bold", color=C_INK, zorder=4)

    def poly_arrow(pts, col=C_INK, ls="-", lw=0.95):
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        if len(pts) > 2:
            ax.plot(xs[:-1], ys[:-1], color=col, ls=ls, lw=lw, zorder=2)
        ax.annotate(
            "", xy=pts[-1], xytext=pts[-2],
            arrowprops=dict(arrowstyle="-|>,head_width=0.22,head_length=0.35",
                            color=col, lw=lw, linestyle=ls, shrinkA=0, shrinkB=0),
            zorder=2,
        )

    # Row 1 (y = 48..57.5): Visitor entry -> Sub1 FIFO -> Hold -> Decide
    box(1.5, 48.0, 20.5, 9.5, "游客到达与存量注入", "初始 266 人 + 831 批回放\n属性赋值（随机流 1）", fill="#F7F7F7")
    box(26.5, 48.0, 21.5, 9.5, "Sub1: 无截断 FIFO 队列", "前段 45 活动实体\n上游 3,500 位数组缓冲", fill="#EFEFEF", lw=1.2)
    box(52.5, 48.0, 21.0, 9.5, "主队队首释放 (Hold)", "扫描中/右/共享通道余位\n记录纯主队等待 Tally", fill="#F7F7F7")
    box(78.0, 48.0, 26.0, 9.5, "队首分流决策 (Decide)", "免刷儿童 7.56% | 宽道 8.72%\n普通/异常按偏置 p 与护栏选道", fill="#F7F7F7")

    poly_arrow([(22.3, 52.8), (26.2, 52.8)])
    poly_arrow([(48.3, 52.8), (52.2, 52.8)])
    poly_arrow([(73.8, 52.8), (77.7, 52.8)])

    # Row 2 (y = 29..38.5): Left Wide, Mid, Right, Review/Disposition
    box(1.5, 29.0, 21.0, 9.5, "左宽道 (Res_Gate_Left)", "推车刷卡 WEIB | 人工 LOGN\n失败复核通道（随机流 4）", fill="#FFFFFF")
    box(26.5, 29.0, 21.0, 9.5, "中道 (Res_Gate_Mid)", "GAMM(0.94, 4.87)（流 2）\n含备证提速与交涉分摊", fill="#FFFFFF")
    box(51.5, 29.0, 21.0, 9.5, "右道 (Res_Gate_Right)", "LOGN(5.96, 3.63)（流 3）\n含备证提速与交涉分摊", fill="#FFFFFF")
    box(78.0, 29.0, 26.0, 9.5, "核验结果与异常处置", "失败 3.61% 转左道复核\n无预约离场 | S0: 10% 误排转师生道", fill="#F7F7F7")

    # Clean orthogonal bus between Row 1 and Row 2 (corridor y = 41.5..45.5)
    # Decide -> bus at y=43.8 -> drops to Left Wide (x=12), Mid (x=37), Right (x=62)
    ax.plot([91.0, 91.0], [47.7, 43.8], color=C_INK, lw=0.95, zorder=2)
    ax.plot([12.0, 91.0], [43.8, 43.8], color=C_INK, lw=0.95, zorder=2)
    poly_arrow([(12.0, 43.8), (12.0, 38.8)])
    poly_arrow([(37.0, 43.8), (37.0, 38.8)])
    poly_arrow([(62.0, 43.8), (62.0, 38.8)])
    ax.text(24.5, 45.2, "宽道需求", ha="center", va="center", fontsize=7.2, color=C_INK)
    ax.text(49.5, 45.2, "常规与异常选道（随机流 8）", ha="center", va="center", fontsize=7.2, color=C_INK)

    # Mid & Right -> Review via clean corridor below Row 2 (y = 25.5) and direct arrow from Right
    poly_arrow([(72.8, 33.8), (77.7, 33.8)])
    poly_arrow([(37.0, 28.7), (37.0, 25.8), (85.0, 25.8), (85.0, 28.7)])
    ax.text(62.0, 26.9, "中道核验结果", ha="center", va="center", fontsize=7.1, color=C_GRAY)

    # Retry loop from Review -> Left Wide in corridor y = 22.8
    poly_arrow([(91.0, 28.7), (91.0, 22.8), (12.0, 22.8), (12.0, 28.7)], col=C_BRICK, ls="--")
    ax.text(51.5, 21.5, "刷证失败复核（7/194，步行 2.5 s 转左宽道）", ha="center", va="center", fontsize=7.2, color=C_BRICK)

    # Row 3 (y = 7..16.5): Campus Arrival -> Campus Fixed & Shared -> Sub3 Controller | Sub2 Exit & KPI
    box(1.5, 7.0, 22.5, 9.5, "师生到达与空闲优先选道", "步行 205.3 + 骑车 170.6 批/时\n空闲优先 → 少队 → 固定道", fill="#F7F7F7")
    box(27.5, 7.0, 24.5, 9.5, "师生固定道 & 共享二号道", "优先级 Attr_Prio: 师生 1 < 游客 2\n非抢占优先 | 在途+等候 < 3", fill="#EFEFEF", lw=1.2)
    box(55.5, 7.0, 21.0, 9.5, "Sub3: 共享迟滞控制器", "每 30 s 扫描主队长度 Q\n达开线开启，降至关线关闭", fill="#EFEFEF", lw=1.1, ls="--")
    box(80.5, 7.0, 23.5, 9.5, "Sub2: 四轨出闸与 KPI 统计", "扣除出闸步行 → 纯排队等待\n导出 .dat 供 Output Analyzer", fill="#EFEFEF", lw=1.2)

    poly_arrow([(24.3, 11.8), (27.2, 11.8)])
    poly_arrow([(55.2, 11.8), (52.3, 11.8)], col=C_PINE, ls="--")
    ax.text(53.8, 13.7, "开关", ha="center", va="center", fontsize=6.9, color=C_PINE)

    # Sub3 reads Q from Sub1/Hold via clean vertical corridor at x = 75.2
    poly_arrow([(73.8, 50.2), (75.2, 50.2), (75.2, 18.6), (66.0, 18.6), (66.0, 16.8)], col=C_GRAY, ls=":")
    ax.text(75.2, 41.2, "读取 Q", ha="center", va="center", fontsize=7.0, color=C_GRAY,
            bbox=dict(boxstyle="square,pad=0.12", fc="white", ec="none"))

    # Shared spillover from Decide -> right margin corridor (x=105) -> bottom-mid corridor (y=20.2) -> Shared Gate
    poly_arrow([(104.3, 52.8), (105.2, 52.8), (105.2, 20.2), (39.8, 20.2), (39.8, 16.8)], col=C_PINE, ls="-.")
    ax.text(86.2, 18.7, "共享分流：TRIA(10,15,22) s", ha="center", va="top", fontsize=7.0, color=C_PINE,
            bbox=dict(boxstyle="square,pad=0.08", fc="white", ec="none"))

    # Clean bottom exit bus (y = 3.0) from Left Wide, Campus/Shared, and Review -> Sub2 KPI
    ax.plot([3.5, 3.5], [28.7, 3.0], color=C_INK, lw=0.85, zorder=2)
    ax.plot([39.8, 39.8], [6.7, 3.0], color=C_INK, lw=0.85, zorder=2)
    ax.plot([98.0, 98.0], [28.7, 16.8], color=C_INK, lw=0.85, zorder=2)
    poly_arrow([(98.0, 19.5), (98.0, 16.8)])
    poly_arrow([(3.5, 3.0), (92.0, 3.0), (92.0, 6.7)])
    ax.text(49.0, 1.5, "四轨出闸入校汇流（固定师生道 / 共享道 / 左宽道 / 中右道及免刷儿童）",
            ha="center", va="center", fontsize=7.2, color=C_INK)

    ax.text(1.5, 60.0, "注：北侧拍照区采用独立随机流（流 9）并行运行，不占用上述五条入校通道资源。",
            fontsize=7.8, color=C_GRAY, va="center")

    save_fig(fig, "fig06_model_architecture.png")


def make_fig08_calibration_and_queue():
    cal = read_csv("policy_calibration.csv")
    rout = [r for r in read_csv("s0_routing_results.csv") if r["mid_only"] != ""]
    field = read_csv("policy_field_checks.csv")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.2, 3.75), gridspec_kw={"width_ratios": [1.0, 1.45]}, layout="constrained")

    # (a) Calibration curve + Mid utilization saturation cliff
    ps = [float(r["mid_only"]) * 100 for r in cal]
    scores = [float(r["score"]) for r in cal]
    util_mid = [float(r["util_mid"]) for r in rout]

    l1, = ax1.plot(ps, scores, color=C_DARK, marker="o", ms=4.5, lw=1.8, label="归一化综合误差（左轴）")
    ax1.axvline(70, color=C_BRICK, ls="--", lw=1.0)
    ax1.scatter([70], [min(scores)], color=C_BRICK, s=55, zorder=6)
    ax1.annotate("最优校准点\np = 70% (0.352)", xy=(70, min(scores)), xytext=(32, 0.25),
                 arrowprops=dict(arrowstyle="->", color=C_BRICK, lw=0.9), fontsize=8.2, color=C_BRICK)
    ax1.set_xlabel("坚持中道概率 p（%）")
    ax1.set_ylabel("归一化综合误差")
    ax1.set_ylim(0.15, 1.45)
    ax1.set_xlim(-3, 103)
    ax1.grid(axis="y", color=C_PALE, ls="--", lw=0.6)
    ax1.set_title("(a) 选道偏置校准与中道饱和跃升", loc="left", pad=8)

    ax1b = ax1.twinx()
    ax1b.spines["right"].set_visible(True)
    ax1b.spines["right"].set_color(C_GRAY)
    ax1b.spines["top"].set_visible(False)
    l2, = ax1b.plot(ps, util_mid, color=C_PINE, ls="-.", marker="s", ms=3.8, lw=1.4, label="中道模拟利用率（右轴）")
    ax1b.set_ylabel("中道利用率（%）", color=C_PINE)
    ax1b.tick_params(axis="y", colors=C_PINE)
    ax1b.set_ylim(60, 108)
    ax1b.annotate("p=80% 时 ρ=99.0%", xy=(80, 99.15), xytext=(20, 96.0),
                  arrowprops=dict(arrowstyle="->", color=C_PINE, lw=0.8), fontsize=7.8, color=C_PINE)
    ax1.legend([l1, l2], [l1.get_label(), l2.get_label()], frameon=False, loc="upper left", fontsize=7.8)

    # (b) Sunday queue trajectory: Field vs S0, Dynamic, Full
    ax2.axvspan(22.7, 33.0, color="#F3EAE8", alpha=0.85, label="早段急降异常区")
    styles = [
        ("S0", "现状 S0（30 轮均值）", C_DARK, "-", 1.9),
        ("Dynamic", "动态组合 Dynamic", C_AMBER, "--", 1.5),
        ("Full", "全时组合 Full", C_PINE, "-", 1.9),
    ]
    for sid, label, col, ls, lw in styles:
        tr = read_csv(f"policy_trace_{sid}.csv")
        x = np.array([int(r["minute"]) for r in tr])
        y = np.array([float(r["queue"]) for r in tr])
        err = np.array([float(r["hw95"]) for r in tr])
        ax2.plot(x, y, lw=lw, ls=ls, color=col, label=label)
        if sid in ("S0", "Full"):
            ax2.fill_between(x, np.maximum(y - err, 0), y + err, color=col, alpha=0.14)
    q_obs = [r for r in field if r["metric"] == "queue"]
    times = [(int(r["time"][:2]) - 13) * 60 + int(r["time"][3:5]) + int(r["time"][6:]) / 60 for r in q_obs]
    ax2.scatter(times, [int(r["observed"]) for r in q_obs], s=28, color=C_BRICK,
                edgecolors="white", linewidths=0.4, zorder=6, label="周日现场快照（16 点）")
    ax2.annotate("Full 13:12 清零", xy=(12, 2), xytext=(13.5, 42),
                 arrowprops=dict(arrowstyle="->", color=C_PINE, lw=0.8), fontsize=7.9, color=C_PINE)
    ax2.annotate("后段 10 点\nMAE = 4.70 人", xy=(55, 8), xytext=(53, 88),
                 arrowprops=dict(arrowstyle="->", color=C_DARK, lw=0.8), fontsize=8.0, color=C_DARK)
    ax2.set_xticks(range(5, 91, 10))
    ax2.set_xticklabels([f"{13 + m // 60}:{m % 60:02d}" for m in range(5, 91, 10)])
    ax2.set_xlim(2, 91)
    ax2.set_ylim(0, 290)
    ax2.set_xlabel("观测时刻（周日）")
    ax2.set_ylabel("人行道主队人数（人）")
    ax2.set_title("(b) 周日主队人数演化：现场快照与方案轨迹对照", loc="left", pad=8)
    ax2.grid(axis="y", color=C_PALE, ls="--", lw=0.6)
    ax2.legend(frameon=False, loc="upper right", fontsize=7.6, ncol=1)

    save_fig(fig, "fig08_calibration_and_queue.png")


def make_fig09_throughput_and_sat():
    field = read_csv("policy_field_checks.csv")
    sat = read_csv("policy_saturday_checks.csv")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.2, 3.55), layout="constrained")

    # (a) Sunday 6 processing windows
    flow = [r for r in field if r["metric"] == "processed"]
    xs = np.arange(len(flow))
    obs = [float(r["observed"]) for r in flow]
    sim = [float(r["simulated"]) for r in flow]
    w = 0.35
    ax1.bar(xs - w / 2, obs, width=w, color=C_DARK, label="现场窗口实测")
    ax1.bar(xs + w / 2, sim, width=w, color=C_LIGHT, edgecolor=C_INK, lw=0.5, label="S0 模拟均值（30 轮）")
    for x, o, s in zip(xs, obs, sim):
        ax1.text(x - w / 2, o + 2, f"{o:.0f}", ha="center", va="bottom", fontsize=7.8)
        ax1.text(x + w / 2, s + 2, f"{s:.1f}", ha="center", va="bottom", fontsize=7.8)
    ax1.set_xticks(xs)
    ax1.set_xticklabels([r["time"][:5] for r in flow])
    ax1.set_ylim(0, 122)
    ax1.set_xlabel("约 5 分钟抽测窗口起点（周日）")
    ax1.set_ylabel("核验完成与劝离合计（人）")
    ax1.set_title("(a) 周日 6 个完整窗口处理量对照", loc="left", pad=8)
    ax1.grid(axis="y", color=C_PALE, ls="--", lw=0.6)
    ax1.legend(frameon=False, loc="upper right", fontsize=8.0)

    # (b) Saturday out-of-sample cross-day check
    s0 = [r for r in sat if float(r["mid_only"]) == 0.0]
    s7 = [r for r in sat if float(r["mid_only"]) == 0.7]
    ix = np.arange(len(s7))
    ax2.plot(ix, [float(r["simulated"]) for r in s0], color=C_GRAY, ls="--", marker="^", ms=3.8, lw=1.4,
             label="无偏置 p = 0（MAE = 5.46 人）")
    ax2.plot(ix, [float(r["simulated"]) for r in s7], color=C_PINE, ls="-", marker="s", ms=3.8, lw=1.8,
             label="冻结周日参数 p = 0.70（MAE = 4.44 人）")
    ax2.scatter(ix, [float(r["observed"]) for r in s7], color=C_BRICK, s=30, zorder=6, label="周六现场快照（17 点）")
    ax2.set_xticks(ix[::3])
    ax2.set_xticklabels([s7[i]["time"][:5] for i in ix[::3]])
    ax2.set_ylim(-1, 56)
    ax2.set_xlabel("观测时刻（周六 14:33–15:57）")
    ax2.set_ylabel("主队人数（人）")
    ax2.set_title("(b) 周六独立客流跨日泛化检验", loc="left", pad=8)
    ax2.grid(axis="y", color=C_PALE, ls="--", lw=0.6)
    ax2.legend(frameon=False, loc="upper left", fontsize=7.8)

    save_fig(fig, "fig09_throughput_and_sat.png")


def make_fig10_policies_and_util(data, choice):
    order = ["S0", "S1", "S2", "S3", choice["dynamic"], "Both", "Dynamic", "Full"]
    labels = ["S0 现状", "S1 备证提醒", "S2 均衡引导", "S3 全时共享", "S4 动态共享", "Both 提醒+引导", "Dynamic 动态组合", "Full 全时组合"]

    fig = plt.figure(figsize=(10.2, 6.4), layout="constrained")
    gs = fig.add_gridspec(2, 2, height_ratios=[1.15, 0.95])
    ax1 = fig.add_subplot(gs[0, 0])
    ax2 = fig.add_subplot(gs[0, 1])
    ax3 = fig.add_subplot(gs[1, :])

    # (a) Visitor wait
    for i, s in enumerate(order):
        v, hw = data[s]["visitor"], data[s]["visitor_hw"]
        col = C_PINE if s == "Full" else (C_AMBER if s == "Dynamic" else (C_DARK if s == "S0" else C_LIGHT))
        ax1.barh(i, v, height=0.60, color=col, edgecolor=C_INK, lw=0.5)
        ax1.errorbar(v, i, xerr=hw, color=C_INK, capsize=2.5, lw=1.1)
        ax1.text(v + hw + 0.06, i, f"{v:.2f}", va="center", fontsize=8.4)
    ax1.set_yticks(range(len(order)))
    ax1.set_yticklabels(labels)
    ax1.invert_yaxis()
    ax1.set_xlim(0, 3.65)
    ax1.set_xlabel("游客主队平均等待时间（分钟）")
    ax1.set_title("(a) 各方案游客等待绩效（含 95% 置信区间）", loc="left", pad=8)
    ax1.grid(axis="x", color=C_PALE, ls="--", lw=0.6)

    # (b) Campus wait
    for i, s in enumerate(order):
        v, hw = data[s]["campus"], data[s]["campus_hw"]
        col = C_BRICK if s == "Full" else (C_AMBER if s == "Dynamic" else (C_DARK if s == "S0" else C_LIGHT))
        ax2.barh(i, v, height=0.60, color=col, edgecolor=C_INK, lw=0.5)
        ax2.errorbar(v, i, xerr=hw, color=C_INK, capsize=2.5, lw=1.1)
        ax2.text(v + hw + 0.09, i, f"{v:.2f}", va="center", fontsize=8.4)
    ax2.axvline(10.0, color=C_BRICK, ls="--", lw=1.0)
    ax2.text(9.75, 0.25, "师生理想上限\n(10.0 s)", ha="right", va="top", fontsize=7.8, color=C_BRICK)
    ax2.set_yticks(range(len(order)))
    ax2.set_yticklabels([""] * len(order))
    ax2.invert_yaxis()
    ax2.set_xlim(0, 11.0)
    ax2.set_xlabel("师生平均排队等待时间（秒）")
    ax2.set_title("(b) 各方案师生通行代价与理想阈值对照", loc="left", pad=8)
    ax2.grid(axis="x", color=C_PALE, ls="--", lw=0.6)

    # (c) Gate utilization structural rebalancing across key policies
    key_sids = ["S0", "S2", "S3", "Both", "Dynamic", "Full"]
    key_labs = ["S0 现状", "S2 均衡引导", "S3 全时共享", "Both 提醒+引导", "Dynamic 动态组合", "Full 全时组合"]
    x = np.arange(len(key_sids))
    w = 0.25
    mid_u = [data[s]["middle"] for s in key_sids]
    rgt_u = [data[s]["right"] for s in key_sids]
    c2_u = [data[s]["campus2"] for s in key_sids]
    b1 = ax3.bar(x - w, mid_u, width=w, color=C_DARK, label="游客中道利用率")
    b2 = ax3.bar(x, rgt_u, width=w, color=C_LIGHT, edgecolor=C_INK, lw=0.5, label="游客右道利用率")
    b3 = ax3.bar(x + w, c2_u, width=w, color=C_PINE, label="师生二号道（共享道）利用率")
    for bars in (b1, b2, b3):
        for rect in bars:
            h = rect.get_height()
            ax3.text(rect.get_x() + rect.get_width() / 2, h + 1.5, f"{h:.1f}%",
                     ha="center", va="bottom", fontsize=7.6)
    ax3.set_xticks(x)
    ax3.set_xticklabels(key_labs)
    ax3.set_ylim(0, 108)
    ax3.set_ylabel("通道资源利用率（%）")
    ax3.set_title("(c) 关键方案通道利用率重构机理：由单道过载（90.6% / 40.4%）转向三道均衡（50.8% / 54.2% / 52.0%）", loc="left", pad=8)
    ax3.grid(axis="y", color=C_PALE, ls="--", lw=0.6)
    ax3.legend(frameon=False, loc="upper right", ncol=3, fontsize=8.2)

    save_fig(fig, "fig10_policies_and_util.png")


def make_fig11_threshold_matrix(data):
    fig, axes = plt.subplots(1, 2, figsize=(10.0, 3.8), layout="constrained")
    opens = (10, 20, 40, 60, 80)
    closes = (0, 5, 10, 15)
    configs = [
        ("visitor", "(a) 游客主队平均等待（分钟）", LinearSegmentedColormap.from_list("p", ["#F4F8F6", C_PINE])),
        ("campus", "(b) 师生平均排队等待（秒）", LinearSegmentedColormap.from_list("b", ["#FAF4F2", C_BRICK])),
    ]
    for ax, (k, title, cmap) in zip(axes, configs):
        mat = np.full((5, 4), np.nan)
        for ix, x in enumerate(opens):
            for iy, y in enumerate(closes):
                if y < x:
                    mat[ix, iy] = data[f"T{x}_{y}"][k]
        ax.imshow(mat, cmap=cmap, aspect="auto")
        vmin, vmax = np.nanmin(mat), np.nanmax(mat)
        for (i, j), v in np.ndenumerate(mat):
            if np.isnan(v):
                ax.text(j, i, "—", ha="center", va="center", color=C_GRAY, fontsize=9)
            else:
                txt = f"{v:.3f}"
                if (opens[i], closes[j]) == (10, 5):
                    txt += "*"
                col = "white" if v > vmin + 0.55 * (vmax - vmin) else C_INK
                ax.text(j, i, txt, ha="center", va="center", color=col,
                        fontweight="bold" if (opens[i], closes[j]) == (10, 5) else "normal", fontsize=8.8)
        ax.set_xticks(range(4))
        ax.set_xticklabels(closes)
        ax.set_yticks(range(5))
        ax.set_yticklabels(opens)
        ax.set_xlabel("关闭共享阈值（人）")
        ax.set_ylabel("开启共享阈值（人）")
        ax.set_title(title, loc="left", pad=8)
    save_fig(fig, "fig11_threshold_matrix.png")


def make_fig12_person_hours(data):
    fig, ax = plt.subplots(figsize=(8.6, 2.95), layout="constrained")
    sids = ["S0", "Both", "Dynamic", "Full"]
    labs = ["S0 现状", "Both 提醒+引导", "Dynamic 动态组合", "Full 全时组合"]
    for i, s in enumerate(sids):
        tot = data[s]["total_hours"]
        front = data[s]["front_hours"]
        main_h = tot - front
        ax.barh(i, main_h, height=0.52, color=C_DARK, label="人行道主队排队" if i == 0 else None)
        ax.barh(i, front, left=main_h, height=0.52, color=C_LIGHT, edgecolor=C_INK, lw=0.5,
                label="核验区（步行、候检与复核）" if i == 0 else None)
        ax.text(tot + 1.2, i, f"{tot:.2f}（主队 {main_h:.2f} + 核验区 {front:.2f}）",
                va="center", fontsize=8.4)
    ax.set_yticks(range(len(sids)))
    ax.set_yticklabels(labs)
    ax.invert_yaxis()
    ax.set_xlim(0, 118)
    ax.set_xlabel("观测期内游客累计系统停留量（人·小时）")
    ax.grid(axis="x", color=C_PALE, ls="--", lw=0.6)
    ax.legend(frameon=False, loc="lower right", fontsize=8.3)
    save_fig(fig, "fig12_person_hours.png")


def make_fig14_stress_boundaries(data):
    stress_path = D / "policy_stress.csv"
    if not stress_path.exists():
        print("Note: policy_stress.csv not found yet; skipping fig14.")
        return
    rows = read_csv("policy_stress.csv")
    by_id = {r["scenario"]: r for r in rows}

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.2, 3.85), layout="constrained")

    # (a) Campus traffic surge (1.0x -> 2.2x): campus wait & >30s guardrails
    scales = [1.0, 1.5, 1.8, 2.0, 2.2]
    series_cfg = [
        ("Both", "Both（不共享基准）", C_DARK, "-", "o"),
        ("Dynamic", "Dynamic（10/5 动态共享）", C_AMBER, "--", "s"),
        ("Full", "Full（全时共享）", C_BRICK, "-", "^"),
    ]
    for key, label, col, ls, mk in series_cfg:
        ys = []
        errs = []
        for sc in scales:
            if sc == 1.0:
                ys.append(data[key]["campus"])
                errs.append(data[key]["campus_hw"])
            else:
                r = by_id[f"Cam{int(round(sc * 100))}_{key}"]
                ys.append(float(r["campus"]))
                errs.append(float(r["campus_hw"]))
        ax1.errorbar(scales, ys, yerr=errs, color=col, ls=ls, marker=mk, ms=4.8, lw=1.7, capsize=2.5, label=label)

    ax1.axhline(10.0, color=C_PINE, ls=":", lw=1.1, label="理想上限 (10 s)")
    ax1.axhline(15.0, color=C_BRICK, ls="-.", lw=1.1, label="可接受上限 (15 s)")
    ax1.axvspan(1.5, 1.8, color="#F4EFE6", alpha=0.75)
    ax1.text(1.65, 42.0, "动态切换\n过渡区", ha="center", va="top", fontsize=7.8, color=C_AMBER)
    ax1.set_xticks(scales)
    ax1.set_xticklabels([f"{s:.1f}×" for s in scales])
    ax1.set_ylim(0, 47)
    ax1.set_xlabel("师生直接到达负荷倍数（基准 1.0× = 439 人/小时）")
    ax1.set_ylabel("师生平均排队等待（秒）")
    ax1.set_title("(a) 师生客流激增下的通道共享安全边界", loc="left", pad=8)
    ax1.grid(axis="y", color=C_PALE, ls="--", lw=0.6)
    ax1.legend(frameon=False, loc="upper left", fontsize=7.6)

    # (b) Visitor demand surge (1.0x -> 1.3x NHPP Schedule)
    vscales = [1.0, 1.2, 1.3]
    x = np.arange(len(vscales))
    w = 0.19
    vcfg = [
        ("S0", "S0 现状", C_DARK),
        ("Both", "Both 提醒+引导", C_LIGHT),
        ("Dynamic", "Dynamic 动态组合", C_AMBER),
        ("Full", "Full 全时组合", C_PINE),
    ]
    for j, (key, label, col) in enumerate(vcfg):
        vals = [float(by_id[f"Vis{int(round(sc * 100))}_{key}"]["visitor"]) for sc in vscales]
        hws = [float(by_id[f"Vis{int(round(sc * 100))}_{key}"]["visitor_hw"]) for sc in vscales]
        pos = x + (j - 1.5) * w
        ax2.bar(pos, vals, width=w, color=col, edgecolor=C_INK, lw=0.45, label=label)
        ax2.errorbar(pos, vals, yerr=hws, fmt="none", ecolor=C_INK, capsize=2.0, lw=0.9)
        for px, pv, ph in zip(pos, vals, hws):
            ax2.text(px, pv + ph + 0.22, f"{pv:.2f}", ha="center", va="bottom", fontsize=7.2)

    ax2.set_xticks(x)
    ax2.set_xticklabels(["1.0×（随机日程）", "1.2×（+20% 峰值）", "1.3×（+30% 极端）"])
    ax2.set_ylim(0, 14.5)
    ax2.set_xlabel("游客到达与初始存量负荷倍数")
    ax2.set_ylabel("游客主队平均等待（分钟）")
    ax2.set_title("(b) 游客需求冲击下的策略鲁棒性对比", loc="left", pad=8)
    ax2.grid(axis="y", color=C_PALE, ls="--", lw=0.6)
    ax2.legend(frameon=False, loc="upper left", fontsize=7.8)

    save_fig(fig, "fig14_stress_boundaries.png")


def numrow(row):
    return {k: (float(v) if k != "scenario" else v) for k, v in row.items()}


def compose(data, choice, pairs):
    t = choice["dynamic"]
    order = ["S0", "S1", "S2", "S3", t, "Both", "Dynamic", "Full"]
    labels = ["S0 现状", "S1 备证提醒", "S2 均衡引导", "S3 全时共享", "S4 动态共享 (10/5)", "Both 提醒+引导", "Dynamic 动态组合", "Full 全时组合"]
    lines = []
    for lab, key in zip(labels, order):
        r = data[key]
        lines.append(
            f"| {lab} | {r['visitor']:.2f} ± {r['visitor_hw']:.2f} | {r['early']:.2f} | "
            f"{r['campus']:.2f} ± {r['campus_hw']:.2f} | {r['over30']:.2f}% | {r['remaining']:.1f} | {r['total_hours']:.2f} |"
        )
    full = data["Full"]
    sat = read_csv("policy_saturday.csv")
    sat_peak = next(r for r in read_csv("policy_saturday_checks.csv")
                    if r["time"] == "15:10:57" and float(r["mid_only"]) == 0.7)
    dyn_solo = data[t]
    dyn_comb = data["Dynamic"]
    sep = data["Separate"]
    book = next(r for r in pairs if r["a"] == "Separate" and r["metric"] == "visitor")
    low, high, mu = [float(book[k]) * 60 for k in ("lower", "upper", "mean_diff")]

    fields = dict(
        sat_zero=f"{float(sat[0]['queue_all_mae']):.2f}",
        sat_mid=f"{float(sat[1]['queue_all_mae']):.2f}",
        sat_peak=f"{float(sat_peak['simulated']):.1f}",
        policy_rows="\n".join(lines),
        t_vis=f"{dyn_solo['visitor']:.3f}",
        t_active=f"{dyn_solo['active']:.1f}%",
        t_open=f"{dyn_solo['openings']:.2f}",
        t40_vis=f"{data['T40_15']['visitor']:.3f}",
        t40_open=f"{data['T40_15']['openings']:.2f}",
        d_active=f"{dyn_comb['active']:.2f}%",
        d_open=f"{dyn_comb['openings']:.2f}",
        diff_vis=f"{(dyn_comb['visitor'] - full['visitor']) * 60:.2f}",
        diff_cam=f"{full['campus'] - dyn_comb['campus']:.2f}",
        sep_vis=f"{sep['visitor']:.3f}",
        sep_cam=f"{sep['campus']:.2f}",
        sep_denied=f"{sep['denied']:.2f}",
        sep_redirect=f"{sep['rerouted']:.2f}",
        book_diff=f"{mu:.2f}",
        book_ci=f"[{low:.2f}, {high:.2f}]",
    )
    for sid in ("Gain5", "Gain15", "Gain20", "Bias60", "Bias80"):
        fields[sid.lower()] = f"{data[sid]['visitor']:.2f}"

    # Inject stress-test fields if policy_stress.csv exists
    stress_path = D / "policy_stress.csv"
    if stress_path.exists():
        sby = {r["scenario"]: r for r in read_csv("policy_stress.csv")}
        # Combined dynamic threshold comparison rows
        comb_rows = []
        for lab, vis, vhw, cam, chw, o30, rem, act, opn, ideal_r in [
            ("Full 全时组合 (0/0)", full["visitor"], full["visitor_hw"], full["campus"], full["campus_hw"],
             full["over30"], full["remaining"], full["active"], full["openings"], int(full["ideal_runs"])),
            ("Dynamic 动态组合 (10/5)", dyn_comb["visitor"], dyn_comb["visitor_hw"], dyn_comb["campus"], dyn_comb["campus_hw"],
             dyn_comb["over30"], dyn_comb["remaining"], dyn_comb["active"], dyn_comb["openings"], int(dyn_comb["ideal_runs"])),
            ("组合动态阈值 (20/5)", float(sby["Comb_T20_5"]["visitor"]), float(sby["Comb_T20_5"]["visitor_hw"]),
             float(sby["Comb_T20_5"]["campus"]), float(sby["Comb_T20_5"]["campus_hw"]), float(sby["Comb_T20_5"]["over30"]),
             float(sby["Comb_T20_5"]["remaining"]), float(sby["Comb_T20_5"]["active"]), float(sby["Comb_T20_5"]["openings"]),
             int(sby["Comb_T20_5"]["ideal_runs"])),
            ("组合动态阈值 (40/15)", float(sby["Comb_T40_15"]["visitor"]), float(sby["Comb_T40_15"]["visitor_hw"]),
             float(sby["Comb_T40_15"]["campus"]), float(sby["Comb_T40_15"]["campus_hw"]), float(sby["Comb_T40_15"]["over30"]),
             float(sby["Comb_T40_15"]["remaining"]), float(sby["Comb_T40_15"]["active"]), float(sby["Comb_T40_15"]["openings"]),
             int(sby["Comb_T40_15"]["ideal_runs"])),
        ]:
            comb_rows.append(
                f"| {lab} | {vis:.2f} ± {vhw:.2f} | {cam:.2f} ± {chw:.2f} | {o30:.2f}% | {rem:.1f} | {act:.1f}% | {opn:.2f} |"
            )
        fields["comb_thresh_rows"] = "\n".join(comb_rows)

        # Campus surge table rows
        cam_rows = []
        for sc in (1.0, 1.5, 1.8, 2.0, 2.2):
            tag = f"Cam{int(round(sc * 100))}"
            vals = []
            for key in ("Both", "Dynamic", "Full"):
                if sc == 1.0:
                    c, o, v = data[key]["campus"], data[key]["over30"], data[key]["visitor"]
                else:
                    r = sby[f"{tag}_{key}"]
                    c, o, v = float(r["campus"]), float(r["over30"]), float(r["visitor"])
                vals.append(f"{c:.2f} s ({o:.2f}%)")
            cam_rows.append(f"| {sc:.1f}× ({round(438.7 * sc)} 人/时) | {vals[0]} | {vals[1]} | {vals[2]} |")
        fields["campus_surge_rows"] = "\n".join(cam_rows)

        # Visitor surge table rows
        vis_rows = []
        for sc, note in ((1.0, "1.0× 随机日程"), (1.2, "1.2× (+20%)"), (1.3, "1.3× (+30%)")):
            tag = f"Vis{int(round(sc * 100))}"
            s0r, br, dr, fr = (sby[f"{tag}_{k}"] for k in ("S0", "Both", "Dynamic", "Full"))
            vis_rows.append(
                f"| {note} | {float(s0r['visitor']):.2f} | {float(br['visitor']):.2f} | "
                f"{float(dr['visitor']):.2f} | {float(fr['visitor']):.2f} | "
                f"{float(fr['campus']):.2f} s ({float(fr['over30']):.2f}%) |"
            )
        fields["visitor_surge_rows"] = "\n".join(vis_rows)

        # Individual named stress highlights for inline prose
        for sid in ("Comb_T20_5", "Comb_T40_15",
                    "Cam150_Both", "Cam150_Dynamic", "Cam150_Full",
                    "Cam180_Both", "Cam180_Dynamic", "Cam180_Full",
                    "Cam200_Both", "Cam200_Dynamic", "Cam200_Full",
                    "Cam220_Both", "Cam220_Dynamic", "Cam220_Full",
                    "Vis100_S0", "Vis100_Full", "Vis120_S0", "Vis120_Both", "Vis120_Full",
                    "Vis130_S0", "Vis130_Both", "Vis130_Dynamic", "Vis130_Full"):
            r = sby[sid]
            k = sid.lower()
            fields[f"{k}_vis"] = f"{float(r['visitor']):.2f}"
            fields[f"{k}_cam"] = f"{float(r['campus']):.2f}"
            fields[f"{k}_o30"] = f"{float(r['over30']):.2f}%"
            fields[f"{k}_rem"] = f"{float(r['remaining']):.1f}"
            fields[f"{k}_act"] = f"{float(r['active']):.1f}%"
            fields[f"{k}_opn"] = f"{float(r['openings']):.2f}"

    tmpl = Path(__file__).with_name("policy_report.md.in").read_text(encoding="utf-8")
    def _sub(m):
        key = m.group(1)
        if key not in fields:
            raise KeyError(f"Missing template field: {key}")
        return str(fields[key])
    return re.sub(r"\{\{(\w+)\}\}", _sub, tmpl)


def main():
    data = {r["scenario"]: numrow(r) for r in read_csv("policy_results.csv")}
    choice = json.loads((D / "policy_choice.json").read_text(encoding="utf-8"))
    for sid, vis, cam, red in (("S0", 2.962833, 2.166821, 25.6), ("Full", 0.695802, 3.301609, 0)):
        r = data[sid]
        if (r["visitor"], r["campus"], r["rerouted"]) != (vis, cam, red):
            raise ValueError("Core policy results changed unexpectedly; inspect before publishing.")
    if choice["optimized"] != "Full" or len(data) != 31 or data["Dynamic"]["rerouted"] != 0:
        raise ValueError("Check policy_choice.json and scenario coverage.")

    make_static_assets()
    make_fig03_arrivals_and_batches()
    make_fig04_service_fits()
    make_fig06_model_architecture()
    make_fig08_calibration_and_queue()
    make_fig09_throughput_and_sat()
    make_fig10_policies_and_util(data, choice)
    make_fig11_threshold_matrix(data)
    make_fig12_person_hours(data)
    make_fig14_stress_boundaries(data)

    text = compose(data, choice, read_csv("policy_paired.csv"))
    out_md = REPORT / "清华大学西门周末排队系统仿真与优化研究报告.md"
    out_md.write_text(text.rstrip() + "\n", encoding="utf-8")
    print("Generated all academic figures and compiled Markdown:", out_md)


if __name__ == "__main__":
    main()
