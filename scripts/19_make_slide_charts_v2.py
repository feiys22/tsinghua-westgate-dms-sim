# -*- coding: utf-8 -*-
"""Generate cohesive, soft-styled 300 DPI English charts for the West Gate defense deck."""

import csv
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "processed_data"
OUT = ROOT / "slides" / "assets"
TMP = D / "_tmp_global"
OUT.mkdir(parents=True, exist_ok=True)
TMP.mkdir(parents=True, exist_ok=True)
os.environ.update(TEMP=str(TMP), TMP=str(TMP), MPLCONFIGDIR=str(TMP))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.colors import LinearSegmentedColormap
import numpy as np

# Tsinghua Soft Editorial Palette (harmonized with Arena Animate scenes)
C_PURPLE = "#4B2168"      # Primary Tsinghua soft purple
C_PURPLE_MID = "#7A5496"  # Soft lavender-purple
C_PURPLE_LT = "#BFA7D1"   # Light mist purple
C_TEAL = "#1B7A6E"        # Visitor lane sage-teal
C_TEAL_LT = "#7EBBAE"     # Soft teal
C_RUST = "#C46534"        # Campus lane warm terracotta
C_RUST_LT = "#E8A682"     # Soft peach-terracotta
C_CHARCOAL = "#2E2635"    # Soft warm charcoal
C_MUTED = "#6D6378"       # Warm muted gray
C_GRID = "#ECE7F0"        # Hairline warm grid
C_SPINE = "#D6CEDD"       # Soft axis spine
C_BG = "#FFFFFF"

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Segoe UI", "DejaVu Sans", "Arial"],
    "font.size": 10.5,
    "axes.titlesize": 11.8,
    "axes.titleweight": "bold",
    "axes.labelsize": 10.2,
    "xtick.labelsize": 9.3,
    "ytick.labelsize": 9.3,
    "legend.fontsize": 9.0,
    "axes.unicode_minus": False,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.edgecolor": C_SPINE,
    "axes.linewidth": 1.0,
    "axes.axisbelow": True,
    "xtick.color": C_MUTED,
    "ytick.color": C_MUTED,
    "xtick.major.width": 0.8,
    "ytick.major.width": 0.8,
    "xtick.major.size": 3.5,
    "ytick.major.size": 3.5,
    "text.color": C_CHARCOAL,
    "axes.labelcolor": C_CHARCOAL,
    "axes.titlecolor": C_PURPLE,
    "figure.facecolor": C_BG,
    "axes.facecolor": C_BG,
})


def read_csv(name):
    with (D / name).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def save(fig, name):
    fig.savefig(OUT / name, dpi=300, bbox_inches="tight", pad_inches=0.08, facecolor=C_BG)
    plt.close(fig)


def make_arrivals_5min():
    """Slide 3: Compact 5-minute Sunday arrival waves (visitors per 5 min)."""
    buckets = read_csv("visitor_arrival_schedule_5min.csv")
    # Use the 17 full 5-min windows (13:05–14:30), noting +18 in 13:02–13:05
    full = buckets[1:]
    xs = np.arange(len(full))
    vals = [int(float(b["observed_people"])) for b in full]
    labels = [b["time_window"][:5] for b in full]

    fig, ax = plt.subplots(figsize=(6.8, 2.75), layout="constrained")
    colors = [C_PURPLE if v >= 105 else C_PURPLE_LT for v in vals]
    bars = ax.bar(xs, vals, width=0.68, color=colors, edgecolor="none", zorder=3)
    ax.axhline(15.85 * 5, color=C_RUST, ls="--", lw=1.1, alpha=0.75, zorder=2,
               label="Avg arrival: 79 / 5 min (15.85 / min)")
    ax.axhline(27.21 * 5, color=C_TEAL, ls="-.", lw=1.2, alpha=0.85, zorder=2,
               label="Mid+Right nominal capacity: 136 / 5 min")

    for i, v in enumerate(vals):
        fw = "bold" if v >= 105 else "normal"
        col = C_PURPLE if v >= 105 else C_MUTED
        dy = 3.0 if abs(v - 79) > 8 else (6.5 if v < 79 else 3.5)
        ax.text(i, v + dy, str(v), ha="center", va="bottom", fontsize=8.3,
                fontweight=fw, color=col,
                bbox=dict(boxstyle="square,pad=0.05", fc="white", ec="none", alpha=0.75))

    ax.set_xticks(xs[::2])
    ax.set_xticklabels([labels[i] for i in xs[::2]])
    ax.set_xlim(-0.7, len(full) - 0.3)
    ax.set_ylim(0, 178)
    ax.set_ylabel("Visitors / 5 min")
    ax.set_xlabel("Sunday clock time (13:05–14:30; +18 arrivals in 13:02–13:05)")
    ax.grid(axis="y", color=C_GRID, ls="--", lw=0.8)
    ax.legend(frameon=False, loc="upper left", ncol=2, fontsize=8.3)
    save(fig, "v2_arrivals_5min.png")


def make_baseline_validation():
    """Slide 5: Sunday field queue counts vs S0 trajectory + S0 gate utilization bar."""
    field = read_csv("policy_field_checks.csv")
    tr_s0 = read_csv("policy_trace_S0.csv")
    tr_full = read_csv("policy_trace_Full.csv")
    res = {r["scenario"]: r for r in read_csv("policy_results.csv")}

    fig = plt.figure(figsize=(7.6, 5.25), layout="constrained")
    gs = fig.add_gridspec(2, 1, height_ratios=[2.35, 1.0], hspace=0.14)
    ax = fig.add_subplot(gs[0])
    axu = fig.add_subplot(gs[1])

    # Top: Sunday queue trajectory
    ax.axvspan(22.7, 33.0, color="#FBF0EA", alpha=0.95, zorder=1)
    ax.annotate("13:22–13:33\nunexplained drop", xy=(30.0, 238), xytext=(44.0, 232),
                ha="left", va="center",
                arrowprops=dict(arrowstyle="->", color=C_RUST, lw=1.0),
                fontsize=8.5, color=C_RUST, fontweight="semibold",
                bbox=dict(boxstyle="round,pad=0.30", fc="#FBF0EA", ec="#E8C7B2", lw=0.8))

    x0 = np.array([int(r["minute"]) for r in tr_s0])
    y0 = np.array([float(r["queue"]) for r in tr_s0])
    h0 = np.array([float(r["hw95"]) for r in tr_s0])
    ax.plot(x0, y0, color=C_PURPLE, lw=2.3, label="S0 Baseline (70% mid bias, 30 runs)", zorder=4)
    ax.fill_between(x0, np.maximum(y0 - h0, 0), y0 + h0, color=C_PURPLE, alpha=0.14, zorder=3)

    q_obs = [r for r in field if r["metric"] == "queue"]
    times = [(int(r["time"][:2]) - 13) * 60 + int(r["time"][3:5]) + int(r["time"][6:]) / 60 for r in q_obs]
    obs_vals = [int(r["observed"]) for r in q_obs]
    ax.scatter(times, obs_vals, s=42, color=C_RUST, edgecolors="white", linewidths=0.8,
               zorder=6, label="Field snapshots (16 points)")

    ax.annotate("Late 10 points:\nMAE = 4.7 people", xy=(55, 11), xytext=(55, 86),
                arrowprops=dict(arrowstyle="->", color=C_PURPLE, lw=1.0),
                fontsize=8.8, fontweight="semibold", color=C_PURPLE,
                bbox=dict(boxstyle="round,pad=0.35", fc="#F6F1FA", ec="#DFD2EA", lw=0.8))

    ax.set_xticks(range(5, 91, 10))
    ax.set_xticklabels([f"{13 + m // 60}:{m % 60:02d}" for m in range(5, 91, 10)])
    ax.set_xlim(2, 91)
    ax.set_ylim(0, 288)
    ax.set_ylabel("Sidewalk queue (people)")
    ax.set_title("Sunday Queue Evolution: Field Counts vs. S0 Baseline", loc="left", pad=6)
    ax.grid(axis="y", color=C_GRID, ls="--", lw=0.8)
    ax.legend(frameon=False, loc="upper right", fontsize=8.5)

    # Bottom: S0 gate utilization imbalance
    s0 = res["S0"]
    gates = ["Visitor Middle", "Visitor Right", "Campus Lane 2"]
    utils = [float(s0["middle"]), float(s0["right"]), float(s0["campus2"])]
    cols = [C_RUST, C_TEAL_LT, C_PURPLE_LT]
    y_pos = np.arange(len(gates))
    axu.barh(y_pos, utils, height=0.56, color=cols, edgecolor="none", zorder=3)
    for i, u in enumerate(utils):
        if i == 0:
            axu.text(u - 2.2, i, f"{u:.1f}%  (saturated bottleneck)", va="center", ha="right",
                     fontsize=9.2, fontweight="bold", color="white", zorder=5)
        else:
            axu.text(u + 1.8, i, f"{u:.1f}%  (underused)", va="center", ha="left",
                     fontsize=9.2, color=C_CHARCOAL, zorder=5)
    axu.set_yticks(y_pos)
    axu.set_yticklabels(gates, fontsize=9.6, fontweight="semibold", color=C_CHARCOAL)
    axu.invert_yaxis()
    axu.set_xlim(0, 102)
    axu.set_xlabel("S0 gate utilization (%) — 30-run mean")
    axu.set_title("Why Baseline Jams: Severe Internal Lane Skew", loc="left", pad=5)
    axu.grid(axis="x", color=C_GRID, ls="--", lw=0.8)
    axu.set_xticks([0, 25, 50, 75, 100])

    save(fig, "v2_baseline_validation.png")


def make_policy_bars():
    """Slide 8: 8 main policies sorted by visitor wait with 95% CI."""
    res = {r["scenario"]: r for r in read_csv("policy_results.csv")}
    order = [
        ("S0", "S0\nBaseline", "#4A4154"),
        ("S1", "S1\nReminder", "#9A84B0"),
        ("T10_5", "S4\nDyn 10/5", "#D69878"),
        ("S3", "S3\nShare Only", "#C46534"),
        ("S2", "S2\nGuidance", "#4C9C91"),
        ("Both", "Both\nS1 + S2", "#268276"),
        ("Dynamic", "Dynamic\nAll + 10/5", "#1B7A6E"),
        ("Full", "Full\nRecommended", "#4B2168"),
    ]
    xs = np.arange(len(order))
    vals = [float(res[k]["visitor"]) for k, _, _ in order]
    hws = [float(res[k]["visitor_hw"]) for k, _, _ in order]
    cols = [c for _, _, c in order]

    fig, ax = plt.subplots(figsize=(7.2, 4.65), layout="constrained")
    ax.bar(xs, vals, width=0.60, color=cols, edgecolor="none", zorder=3)
    ax.errorbar(xs, vals, yerr=hws, fmt="none", ecolor=C_CHARCOAL, elinewidth=1.2, capsize=3.5, zorder=4)

    for i, (v, hw) in enumerate(zip(vals, hws)):
        is_hi = i in (0, 4, 7)
        ax.text(i, v + hw + 0.08, f"{v:.2f}", ha="center", va="bottom",
                fontsize=9.8 if is_hi else 9.0,
                fontweight="bold" if is_hi else "semibold",
                color=C_PURPLE if i == 7 else (C_TEAL if i == 4 else C_CHARCOAL))

    # Clean callout for S2 halving wait alone
    ax.annotate("S2 alone halves wait\n(zero campus impact)", xy=(4, 1.72), xytext=(3.85, 2.60),
                ha="center", arrowprops=dict(arrowstyle="->", color=C_TEAL, lw=1.2),
                fontsize=9.0, fontweight="semibold", color=C_TEAL,
                bbox=dict(boxstyle="round,pad=0.35", fc="#EDF6F4", ec="#BEE0DA", lw=0.9))

    # Clean callout for Full
    ax.annotate("−76.5% vs. S0", xy=(7, 0.96), xytext=(6.25, 1.78),
                ha="center", arrowprops=dict(arrowstyle="->", color=C_PURPLE, lw=1.2),
                fontsize=9.4, fontweight="bold", color=C_PURPLE,
                bbox=dict(boxstyle="round,pad=0.35", fc="#F3EEF7", ec="#D5C4E3", lw=0.9))

    ax.set_xticks(xs)
    ax.set_xticklabels([lbl for _, lbl, _ in order], fontsize=8.8, color=C_CHARCOAL)
    ax.set_ylim(0, 3.55)
    ax.set_ylabel("Mean visitor sidewalk wait (min)")
    ax.set_title("8 Main Policies Across 30 Paired Runs (95% CI)", loc="left", pad=8)
    ax.grid(axis="y", color=C_GRID, ls="--", lw=0.8)
    save(fig, "v2_policy_bars.png")


def make_stress_boundaries():
    """Slide 9: Two-panel stress test (Campus surge 1.0x-2.2x + Visitor surge 1.0x-1.3x)."""
    main = {r["scenario"]: r for r in read_csv("policy_results.csv")}
    stress = {r["scenario"]: r for r in read_csv("policy_stress.csv")}

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(7.0, 5.95),
                                   gridspec_kw={"height_ratios": [1.10, 1.0], "hspace": 0.42})

    # Top panel: Campus surge 1.0x to 2.2x
    scales = [1.0, 1.5, 1.8, 2.0, 2.2]
    x = np.arange(len(scales))
    ax1.axvspan(1.0, 2.0, color="#FBF2EA", alpha=0.95, zorder=1)
    ax1.text(1.5, 45.5, "1.5×–1.8×\nSwitch to Dynamic", ha="center", va="top",
             fontsize=8.4, fontweight="semibold", color=C_RUST)
    ax1.axvspan(2.0, 4.18, color="#F6EDF0", alpha=0.65, zorder=1)
    ax1.text(2.85, 45.5, ">1.8×\nPause Sharing", ha="center", va="top",
             fontsize=8.4, fontweight="semibold", color="#8A3B4C")

    series_spec = [
        ("Both", "Both (no sharing)", C_CHARCOAL, "--", "o"),
        ("Dynamic", "Dynamic (10/5)", C_TEAL, "-", "s"),
        ("Full", "Full-time (0/0)", C_PURPLE, "-", "^"),
    ]
    for key, label, col, ls, mk in series_spec:
        ys, errs = [], []
        for sc in scales:
            row = main[key] if sc == 1.0 else stress[f"Cam{int(round(sc * 100))}_{key}"]
            ys.append(float(row["campus"]))
            errs.append(float(row["campus_hw"]))
        ax1.errorbar(x, ys, yerr=errs, color=col, ls=ls, marker=mk, ms=5.0, lw=2.0,
                     capsize=3.0, label=label, zorder=4)

    ax1.axhline(10.0, color=C_TEAL, ls=":", lw=1.2, zorder=2)
    ax1.text(0.05, 10.9, "Ideal ≤ 10 s", fontsize=8.0, color=C_TEAL, fontweight="semibold")
    ax1.axhline(15.0, color=C_RUST, ls="-.", lw=1.2, zorder=2)
    ax1.text(0.05, 16.0, "Acceptable ≤ 15 s", fontsize=8.0, color=C_RUST, fontweight="semibold")

    ax1.set_xticks(x)
    ax1.set_xticklabels(["1.0×\n(439/hr)", "1.5×\n(658/hr)", "1.8×\n(790/hr)", "2.0×\n(877/hr)", "2.2×\n(965/hr)"])
    ax1.set_xlim(-0.2, 4.18)
    ax1.set_ylim(0, 48.5)
    ax1.set_ylabel("Campus wait (s)")
    ax1.set_title("(a) Campus Commute Surge: Where to Switch Modes", loc="left", pad=6)
    ax1.grid(axis="y", color=C_GRID, ls="--", lw=0.8)
    ax1.legend(frameon=False, loc="upper left", fontsize=8.3)

    # Bottom panel: Visitor demand surge (NHPP schedule 1.0x, 1.2x, 1.3x)
    vscales = [("Vis100", "1.0× NHPP\n(266 init)"), ("Vis120", "1.2× (+20%)\n(319 init)"), ("Vis130", "1.3× (+30%)\n(346 init)")]
    policies = [
        ("S0", "S0 Baseline", "#4A4154"),
        ("Both", "Both (S1+S2)", "#8A9E9B"),
        ("Dynamic", "Dynamic 10/5", C_TEAL),
        ("Full", "Full (0/0)", C_PURPLE),
    ]
    gx = np.arange(len(vscales))
    w = 0.19
    for j, (pk, plbl, col) in enumerate(policies):
        ys = [float(stress[f"{vp}_{pk}"]["visitor"]) for vp, _ in vscales]
        es = [float(stress[f"{vp}_{pk}"]["visitor_hw"]) for vp, _ in vscales]
        pos = gx + (j - 1.5) * w
        ax2.bar(pos, ys, width=w * 0.90, color=col, label=plbl, zorder=3)
        ax2.errorbar(pos, ys, yerr=es, fmt="none", ecolor=C_CHARCOAL, elinewidth=1.0, capsize=2.2, zorder=4)
        for px, yv, ev in zip(pos, ys, es):
            ax2.text(px, yv + ev + 0.25, f"{yv:.2f}", ha="center", va="bottom",
                     fontsize=7.7, fontweight="bold" if pk in ("S0", "Full") else "normal",
                     color=C_PURPLE if pk == "Full" else C_CHARCOAL)

    ax2.set_xticks(gx)
    ax2.set_xticklabels([lbl for _, lbl in vscales])
    ax2.set_ylim(0, 14.2)
    ax2.set_ylabel("Visitor wait (min)")
    ax2.set_title("(b) Visitor Demand Surge (+30%): Full Stays at 1.11 min vs. S0 11.92 min", loc="left", pad=6)
    ax2.grid(axis="y", color=C_GRID, ls="--", lw=0.8)
    ax2.legend(frameon=False, loc="upper left", ncol=2, fontsize=8.3)

    save(fig, "v2_stress_boundaries.png")


def make_app_person_hours():
    """Appendix A2: Cumulative person-hours breakdown (sidewalk vs gate zone)."""
    res = {r["scenario"]: r for r in read_csv("policy_results.csv")}
    order = [("S0", "S0 Baseline"), ("Both", "Both (S1+S2)"), ("Dynamic", "Dynamic 10/5"), ("Full", "Full (Recommended)")]
    ys = np.arange(len(order))
    main_h = [float(res[k]["person_hours"]) for k, _ in order]
    gate_h = [float(res[k]["front_hours"]) for k, _ in order]
    tot_h = [float(res[k]["total_hours"]) for k, _ in order]

    fig, ax = plt.subplots(figsize=(6.3, 3.85), layout="constrained")
    ax.barh(ys, main_h, height=0.52, color=C_PURPLE, label="Sidewalk main queue (person-hr)", zorder=3)
    ax.barh(ys, gate_h, left=main_h, height=0.52, color=C_TEAL_LT, label="Turnstile check zone (person-hr)", zorder=3)
    for i, (m, g, t) in enumerate(zip(main_h, gate_h, tot_h)):
        ax.text(t + 1.4, i, f"{t:.1f} p-hr  ({m:.1f} + {g:.1f})", va="center", fontsize=8.8,
                fontweight="bold" if i in (0, 3) else "normal", color=C_CHARCOAL)
    ax.set_yticks(ys)
    ax.set_yticklabels([lbl for _, lbl in order], fontsize=9.3, fontweight="semibold")
    ax.invert_yaxis()
    ax.set_xlim(0, 118)
    ax.set_xlabel("Cumulative visitor time in system (person-hours per run)")
    ax.set_title("System Time Conservation: −71.0% Total Reduction (No Queue Shifting)", loc="left", pad=6)
    ax.grid(axis="x", color=C_GRID, ls="--", lw=0.8)
    ax.legend(frameon=False, loc="lower right", fontsize=8.4)
    save(fig, "v2_app_person_hours.png")


def make_app_calibration_sat():
    """Appendix A3: 11-level bias calibration + Saturday out-of-sample check."""
    cal = read_csv("policy_calibration.csv")
    rout = [r for r in read_csv("s0_routing_results.csv") if r["mid_only"] != ""]
    sat = read_csv("policy_saturday_checks.csv")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.4, 3.85), gridspec_kw={"width_ratios": [1.0, 1.15]}, layout="constrained")

    ps = [float(r["mid_only"]) * 100 for r in cal]
    scores = [float(r["score"]) for r in cal]
    util_mid = [float(r["util_mid"]) for r in rout]

    l1, = ax1.plot(ps, scores, color=C_PURPLE, marker="o", ms=5.0, lw=2.1, label="Combined relative MAE (left)")
    ax1.axvline(70, color=C_RUST, ls="--", lw=1.1)
    ax1.scatter([70], [min(scores)], color=C_RUST, s=70, zorder=6)
    ax1.annotate("Selected: 70%\nScore = 0.352", xy=(70, min(scores)), xytext=(22, 0.24),
                 arrowprops=dict(arrowstyle="->", color=C_RUST, lw=1.0),
                 fontsize=8.8, fontweight="bold", color=C_RUST,
                 bbox=dict(boxstyle="round,pad=0.3", fc="#FAF2EB", ec="#E8C7B2", lw=0.8))
    ax1.set_xlabel("Mid-only lane preference p (%)")
    ax1.set_ylabel("Combined relative MAE score")
    ax1.set_ylim(0.15, 1.45)
    ax1.set_xlim(-3, 103)
    ax1.grid(axis="y", color=C_GRID, ls="--", lw=0.8)
    ax1.set_title("(a) 11-Level Calibration & Middle-Gate Cliff", loc="left", pad=8)

    ax1b = ax1.twinx()
    ax1b.spines["right"].set_visible(True)
    ax1b.spines["right"].set_color(C_TEAL_LT)
    ax1b.spines["top"].set_visible(False)
    l2, = ax1b.plot(ps, util_mid, color=C_TEAL, ls="-.", marker="s", ms=4.2, lw=1.6, label="Middle gate util % (right)")
    ax1b.set_ylabel("Middle gate utilization (%)", color=C_TEAL)
    ax1b.tick_params(axis="y", colors=C_TEAL)
    ax1b.set_ylim(60, 108)
    ax1b.annotate("80% → 99.0% util!", xy=(80, 99.1), xytext=(15, 96.5),
                  arrowprops=dict(arrowstyle="->", color=C_TEAL, lw=0.9),
                  fontsize=8.3, fontweight="semibold", color=C_TEAL)
    ax1.legend([l1, l2], [l1.get_label(), l2.get_label()], frameon=False, loc="upper left", fontsize=8.2)

    s0 = [r for r in sat if float(r["mid_only"]) == 0.0]
    s7 = [r for r in sat if float(r["mid_only"]) == 0.7]
    ix = np.arange(len(s7))
    ax2.plot(ix, [float(r["simulated"]) for r in s0], color=C_MUTED, ls="--", marker="^", ms=4.2, lw=1.5,
             label="0% bias (MAE = 5.46 people)")
    ax2.plot(ix, [float(r["simulated"]) for r in s7], color=C_TEAL, ls="-", marker="s", ms=4.2, lw=2.1,
             label="Frozen 70% bias (MAE = 4.44 people)")
    ax2.scatter(ix, [float(r["observed"]) for r in s7], color=C_RUST, s=38, edgecolors="white", lw=0.6,
                zorder=6, label="Saturday field counts (17 pts)")
    ax2.set_xticks(ix[::3])
    ax2.set_xticklabels([s7[i]["time"][:5] for i in ix[::3]])
    ax2.set_ylim(-1, 56)
    ax2.set_xlabel("Saturday clock time (14:33–15:57)")
    ax2.set_ylabel("Sidewalk queue (people)")
    ax2.set_title("(b) Independent Saturday Cross-Day Validation", loc="left", pad=8)
    ax2.grid(axis="y", color=C_GRID, ls="--", lw=0.8)
    ax2.legend(frameon=False, loc="upper left", fontsize=8.3)

    save(fig, "v2_app_calibration_sat.png")


def make_app_threshold_heatmap():
    """Appendix A5: 18-pair Process Analyzer dynamic threshold matrix."""
    res = {r["scenario"]: r for r in read_csv("policy_results.csv")}
    opens = [10, 20, 40, 60, 80]
    closes = [0, 5, 10, 15]
    vmat = np.full((len(opens), len(closes)), np.nan)
    cmat = np.full((len(opens), len(closes)), np.nan)
    for i, o in enumerate(opens):
        for j, c in enumerate(closes):
            k = f"T{o}_{c}"
            if k in res:
                vmat[i, j] = float(res[k]["visitor"])
                cmat[i, j] = float(res[k]["campus"])

    cmap_v = LinearSegmentedColormap.from_list("soft_teal", ["#E6F4F1", "#7EBBAE", "#1B7A6E", "#124E47"])
    cmap_c = LinearSegmentedColormap.from_list("soft_purp", ["#F4EFF8", "#C8B1DA", "#7A5496", "#4B2168"])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.4, 3.75), layout="constrained")
    panels = [
        (ax1, vmat, cmap_v, 1.81, 1.96, "Visitor Mean Wait (min)\nBest dynamic 10/5 = 1.823 · Full-time S3 = 1.754", "{:.3f}"),
        (ax2, cmat, cmap_c, 2.55, 3.08, "Campus Mean Wait (s)\nAll 18 pairs: 2.57–3.04 s (well under 10 s ideal)", "{:.2f}s"),
    ]
    for ax, mat, cmap, vmin, vmax, title, fmt in panels:
        cmap = cmap.copy()
        cmap.set_bad("#F5F3F7")
        ax.imshow(mat, cmap=cmap, vmin=vmin, vmax=vmax, aspect="auto")
        for i in range(len(opens)):
            for j in range(len(closes)):
                val = mat[i, j]
                if np.isnan(val):
                    ax.text(j, i, "—", ha="center", va="center", color="#B8B0C2", fontsize=10.5)
                else:
                    norm = (val - vmin) / (vmax - vmin)
                    tcol = "white" if norm > 0.42 else C_CHARCOAL
                    fw = "bold" if (i == 0 and j == 1) else "normal"
                    ax.text(j, i, fmt.format(val), ha="center", va="center", color=tcol,
                            fontsize=10.2, fontweight=fw)
        # Highlight optimal dynamic cell (10, 5) -> row 0, col 1
        rect = mpatches.Rectangle((1 - 0.48, 0 - 0.48), 0.96, 0.96,
                                  fill=False, edgecolor=C_RUST, lw=2.5, zorder=5)
        ax.add_patch(rect)
        ax.set_xticks(range(len(closes)))
        ax.set_xticklabels([str(c) for c in closes])
        ax.set_yticks(range(len(opens)))
        ax.set_yticklabels([str(o) for o in opens])
        ax.set_xlabel("Close threshold (people)")
        ax.set_ylabel("Open threshold (people)")
        ax.set_title(title, loc="center", pad=8, fontsize=10.4)
        for sp in ax.spines.values():
            sp.set_visible(True)
            sp.set_color(C_SPINE)

    save(fig, "v2_app_threshold_heatmap.png")


def main():
    make_arrivals_5min()
    make_baseline_validation()
    make_policy_bars()
    make_stress_boundaries()
    make_app_person_hours()
    make_app_calibration_sat()
    make_app_threshold_heatmap()
    print("Generated all 7 v2 defense charts in", OUT)


if __name__ == "__main__":
    main()
