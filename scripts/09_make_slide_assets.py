# -*- coding: utf-8 -*-
"""Generate unified-style English charts and visual assets for the 12-slide presentation."""

import csv
import math
import os
import struct
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "processed_data"
DAT = PROC / "output_analyzer_dat"
TXT = PROC / "input_analyzer_txt"
OUT = ROOT / "slides" / "assets"
OUT.mkdir(parents=True, exist_ok=True)

PAPER = "#FCFCF9"
PURPLE = "#56217C"
LILAC = "#9D73BD"
SLATE = "#2B3E4F"
TEAL = "#007D70"
RUST = "#C36532"
INK = "#183A39"
MUTED = "#60746E"
GRID = "#D9D8CE"

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Segoe UI", "Arial", "DejaVu Sans"],
    "axes.edgecolor": "#C5D0C9",
    "axes.linewidth": 0.9,
    "figure.facecolor": PAPER,
    "axes.facecolor": PAPER,
})


def read_dat_series(filename):
    raw = (DAT / filename).read_bytes().split(b"\x1a", 1)[1]
    return [y for x, y in struct.iter_unpack("<dd", raw) if x > 0]


def paired_ci(a, b):
    diffs = [x - y for x, y in zip(a, b)]
    n = len(diffs)
    mu = float(np.mean(diffs))
    sd = float(np.std(diffs, ddof=1))
    hw = float(stats.t.ppf(0.975, n - 1) * sd / math.sqrt(n))
    t_stat, p_val = stats.ttest_rel(a, b)
    return mu, hw, float(t_stat), float(p_val)


def make_cover_arch():
    # Crop the purple Tsinghua West Gate arch panel cleanly from S4.png (poster left panel)
    s4 = Image.open(ROOT / "arena_model" / "assets" / "animation" / "S4.png")
    # Poster starts at x=1704, purple panel width=495, arch sits in lower half
    arch_panel = s4.crop((1704, 455, 1704 + 495, 765))
    arch_panel.save(OUT / "cover_westgate_arch.png")
    print("Saved cover arch:", arch_panel.size)


def make_input_fits():
    specs = [
        ("sun_gate_mid_normal.txt", "Middle ID Gate (n = 92)", "GAMM(0.940, 4.871)",
         lambda x: stats.gamma.pdf(x, a=4.871, scale=0.940), 0.3795, TEAL, 16),
        ("sun_gate_right_normal.txt", "Right ID Gate (n = 95)", "LOGN(5.958, 3.632)",
         lambda x: stats.lognorm.pdf(x, s=math.sqrt(math.log(1 + (3.632 / 5.958) ** 2)),
                                     scale=5.958 / math.sqrt(1 + (3.632 / 5.958) ** 2)), 0.5543, SLATE, 22),
        ("sat_campus_service.txt", "Campus Gate (n = 117)", "1.33 + LOGN(5.381, 5.280)",
         lambda x: stats.lognorm.pdf(np.maximum(x - 1.33, 1e-6),
                                     s=math.sqrt(math.log(1 + (5.280 / 5.381) ** 2)),
                                     scale=5.381 / math.sqrt(1 + (5.280 / 5.381) ** 2)) * (x > 1.33), 0.9398, RUST, 22),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(11.6, 3.85), dpi=220)
    for ax, (fname, title, expr, pdf, pval, col, xmax) in zip(axes, specs):
        vals = [float(line.strip()) for line in (TXT / fname).read_text().splitlines() if line.strip()]
        ax.hist(vals, bins=14, range=(0, xmax), density=True, color=col, alpha=0.28, edgecolor=col, linewidth=0.9)
        xs = np.linspace(0.05, xmax, 300)
        ax.plot(xs, pdf(xs), color=col, linewidth=2.2)
        ax.set_title(title, fontsize=10.5, fontweight="bold", color=INK, pad=8)
        ax.set_xlabel("Service time (sec)", fontsize=9.2, color=INK)
        ax.text(0.96, 0.92, f"{expr}\nPython K-S p = {pval:.2f}",
                transform=ax.transAxes, ha="right", va="top", fontsize=8.8,
                color=INK, bbox=dict(boxstyle="round,pad=0.35", facecolor="white", edgecolor="#C5D0C9", alpha=0.95))
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.grid(axis="y", linestyle="--", alpha=0.35, color=GRID)
    axes[0].set_ylabel("Density", fontsize=9.5, color=INK)
    plt.tight_layout(w_pad=1.8)
    out = OUT / "en_input_fits.png"
    fig.savefig(out, dpi=220, facecolor=PAPER)
    plt.close(fig)
    print("Saved:", out)


def make_validation():
    q_rows = list(csv.DictReader((PROC / "queue_validation_comparison.csv").open(encoding="utf-8-sig")))
    w_rows = list(csv.DictReader((PROC / "wait_validation_comparison.csv").open(encoding="utf-8-sig")))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.6, 4.35), dpi=220)

    # Panel A: 16 queue snapshots
    idx = np.arange(len(q_rows))
    obs_q = [float(r["observed_people"]) for r in q_rows]
    sim_q = [float(r["calibrated_S0"]) for r in q_rows]
    flat_q = [float(r["flat"]) for r in q_rows]
    times = [r["clock_hms"][:5] for r in q_rows]

    ax1.plot(idx, flat_q, linestyle=":", color="#9AA5A0", linewidth=1.8, label="Uncalibrated Flat (MAE 53.2)")
    ax1.plot(idx, sim_q, color=PURPLE, linewidth=2.6, marker="o", markersize=5.0, label="Calibrated S0 (MAE 9.81)")
    ax1.scatter(idx, obs_q, color=RUST, s=48, zorder=5, label="Field Snapshots (n = 16)")
    ax1.annotate("13:17 gap\n(209 vs 262)", xy=(2, obs_q[2]), xytext=(4.35, 190),
                 fontsize=8.3, fontweight="bold", color=RUST,
                 bbox=dict(boxstyle="round,pad=0.22", facecolor="white", edgecolor="#E6C9BC", alpha=0.92),
                 arrowprops=dict(arrowstyle="->", color=RUST, lw=1.1))
    ax1.set_xticks(idx[::3])
    ax1.set_xticklabels([times[i] for i in range(0, len(times), 3)], fontsize=9.3, color=INK)
    ax1.tick_params(axis="y", labelsize=9.2)
    ax1.set_ylabel("Sidewalk Queue (people)", fontsize=10.2, color=INK)
    ax1.set_title("A. Same-Day Queue Fit (16 Field Snapshots)", fontsize=11.2, fontweight="bold", color=INK, pad=8)
    ax1.legend(frameon=True, facecolor="white", edgecolor="#D9D8CE", fontsize=8.6, loc="upper right")
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.grid(axis="y", linestyle="--", alpha=0.35, color=GRID)

    # Panel B: Post-peak 12 tracked waits (samples 3..14)
    post = w_rows[2:]
    px = np.arange(len(post))
    obs_w = [float(r["observed_sec"]) for r in post]
    sim_w = [float(r["matched_mean_sec"]) for r in post]
    w_labels = [r["entry"][:5] for r in post]

    ax2.bar(px - 0.18, obs_w, width=0.36, color=RUST, alpha=0.88, label="Field Tracked Wait")
    ax2.bar(px + 0.18, sim_w, width=0.36, color=TEAL, alpha=0.88, label="S0 Matched 30-Rep Mean")
    ax2.set_xticks(px[::2])
    ax2.set_xticklabels([w_labels[i] for i in range(0, len(w_labels), 2)], fontsize=9.1, color=INK)
    ax2.tick_params(axis="y", labelsize=9.2)
    ax2.set_ylabel("Sidewalk Wait (sec)", fontsize=10.2, color=INK)
    ax2.set_title("B. Post-Peak Wait Checks (12 Visitors, MAE 11.5 s)", fontsize=11.2, fontweight="bold", color=INK, pad=8)
    ax2.legend(frameon=True, facecolor="white", edgecolor="#D9D8CE", fontsize=8.6, loc="upper right")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.grid(axis="y", linestyle="--", alpha=0.35, color=GRID)

    plt.tight_layout(w_pad=2.0)
    out = OUT / "en_validation.png"
    fig.savefig(out, dpi=220, facecolor=PAPER)
    plt.close(fig)
    print("Saved:", out)


def make_s0_s4_comparison():
    rows = {r["scenario"]: r for r in csv.DictReader((PROC / "arena_multi_rep_results.csv").open(encoding="utf-8-sig"))}
    order = [
        ("S0_Baseline", "S0\nBaseline", SLATE),
        ("S1_Reminder", "S1\nReminder", "#5A7D9A"),
        ("S2_Guidance", "S2\nGuidance", LILAC),
        ("S3_Sharing", "S3\nSharing", RUST),
        ("S4_Combined", "S4\nCombined", PURPLE),
    ]
    vis = [float(rows[k]["vis_wait_avg_min"]) for k, _, _ in order]
    vis_hw = [float(rows[k]["vis_wait_hw95_min"]) for k, _, _ in order]
    camp = [float(rows[k]["campus_wait_avg_sec"]) for k, _, _ in order]
    camp_hw = [float(rows[k]["campus_wait_hw95_sec"]) for k, _, _ in order]
    o30 = [float(rows[k]["campus_over30s_pct"]) for k, _, _ in order]
    labels = [lbl for _, lbl, _ in order]
    cols = [c for _, _, c in order]

    # Exact Paired-t from native Output Analyzer .dat files
    s0_v, s4_v = read_dat_series("S0_Baseline_vis_wait.dat"), read_dat_series("S4_Combined_vis_wait.dat")
    s0_c, s4_c = read_dat_series("S0_Baseline_campus_wait.dat"), read_dat_series("S4_Combined_campus_wait.dat")
    dv_mu, dv_hw, dv_t, dv_p = paired_ci(s4_v, s0_v)
    dc_mu, dc_hw, dc_t, dc_p = paired_ci(s4_c, s0_c)
    print(f"Paired-t Vis (S4-S0): {dv_mu:.3f} ± {dv_hw:.3f} min (t={dv_t:.2f}, p={dv_p:.2e})")
    print(f"Paired-t Campus (S4-S0): {dc_mu:+.3f} ± {dc_hw:.3f} sec (t={dc_t:.2f}, p={dc_p:.2e})")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.6, 4.45), dpi=220)
    x = np.arange(len(order))

    b1 = ax1.bar(x, vis, width=0.58, color=cols, zorder=3)
    ax1.errorbar(x, vis, yerr=vis_hw, fmt="none", ecolor=INK, elinewidth=1.5, capsize=4, zorder=4)
    for i, (b, v, hw) in enumerate(zip(b1, vis, vis_hw)):
        ax1.text(b.get_x() + b.get_width() / 2, v + hw + 0.08, f"{v:.2f}",
                 ha="center", va="bottom", fontsize=10.8, fontweight="bold" if i in (0, 4) else "normal", color=INK)
    ax1.annotate(f"−39.0% ({dv_mu:.2f} ± {dv_hw:.2f} min)\nPaired-t: p < 0.0001",
                 xy=(4, vis[4] + 0.36), xytext=(2.55, 4.36),
                 fontsize=9.2, fontweight="bold", color=PURPLE,
                 bbox=dict(boxstyle="round,pad=0.35", facecolor="#F3E8FD", edgecolor=LILAC),
                 arrowprops=dict(arrowstyle="->", color=PURPLE, lw=1.5))
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontsize=10.0, color=INK)
    ax1.tick_params(axis="y", labelsize=9.5)
    ax1.set_ylabel("Avg. Sidewalk Wait (min)", fontsize=10.5, color=INK)
    ax1.set_title("A. Visitor Sidewalk Wait (30 Reps, 95% CI)", fontsize=11.4, fontweight="bold", color=INK, pad=10)
    ax1.set_ylim(0, 5.3)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.grid(axis="y", linestyle="--", alpha=0.35, color=GRID, zorder=0)

    b2 = ax2.bar(x, camp, width=0.58, color=cols, zorder=3)
    ax2.errorbar(x, camp, yerr=camp_hw, fmt="none", ecolor=INK, elinewidth=1.5, capsize=4, zorder=4)
    ax2.axhline(5.0, color=RUST, linestyle="--", linewidth=1.4, zorder=2)
    ax2.text(0.02, 5.14, "Campus Target (≤ 5.0 s)", fontsize=9.0, fontweight="bold", color=RUST)
    for i, (b, c, hw, p30) in enumerate(zip(b2, camp, camp_hw, o30)):
        ax2.text(b.get_x() + b.get_width() / 2, c + hw + 0.10, f"{c:.2f}s\n({p30:.1f}%)",
                 ha="center", va="bottom", fontsize=9.3, fontweight="bold" if i in (0, 4) else "normal", color=INK)
    ax2.set_xticks(x)
    ax2.set_xticklabels(labels, fontsize=10.0, color=INK)
    ax2.tick_params(axis="y", labelsize=9.5)
    ax2.set_ylabel("Avg. Campus Wait (sec) & >30s Share", fontsize=10.5, color=INK)
    ax2.set_title("B. Campus Access Impact (≤ 5.0 s & >30s ≤ 2%)", fontsize=11.4, fontweight="bold", color=INK, pad=10)
    ax2.set_ylim(0, 6.55)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.grid(axis="y", linestyle="--", alpha=0.35, color=GRID, zorder=0)

    plt.tight_layout(w_pad=2.2)
    out = OUT / "en_s0_s4_comparison.png"
    fig.savefig(out, dpi=220, facecolor=PAPER)
    plt.close(fig)
    print("Saved:", out)


def make_stress_robustness():
    rows = {r["scenario"]: r for r in csv.DictReader((PROC / "arena_multi_rep_results.csv").open(encoding="utf-8-sig"))}

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 4.05), dpi=220)

    # Panel A: 1.3x Stress Test (Wait & End Backlog)
    groups = ["Avg. Wait\n(min)", "End Backlog\n(×10 people)"]
    s0_vals = [float(rows["Stress_1.3x_Baseline"]["vis_wait_avg_min"]),
               float(rows["Stress_1.3x_Baseline"]["remaining_sidewalk"]) / 10.0]
    s4_vals = [float(rows["Stress_1.3x_Combined"]["vis_wait_avg_min"]),
               float(rows["Stress_1.3x_Combined"]["remaining_sidewalk"]) / 10.0]
    x = np.arange(len(groups))
    w = 0.34
    b1 = ax1.bar(x - w / 2, s0_vals, width=w, color=SLATE, label="S0 Baseline (1.3×)", zorder=3)
    b2 = ax1.bar(x + w / 2, s4_vals, width=w, color=PURPLE, label="S4 Combined (1.3×)", zorder=3)
    ax1.text(b1[0].get_x() + w / 2, s0_vals[0] + 0.8, f"{s0_vals[0]:.2f} min", ha="center", fontsize=10.2, fontweight="bold", color=SLATE)
    ax1.text(b2[0].get_x() + w / 2, s4_vals[0] + 0.8, f"{s4_vals[0]:.2f} min\n(−69.5%)", ha="center", fontsize=9.8, fontweight="bold", color=PURPLE)
    ax1.text(b1[1].get_x() + w / 2, s0_vals[1] + 0.8, f"323.7 ppl", ha="center", fontsize=10.2, fontweight="bold", color=SLATE)
    ax1.text(b2[1].get_x() + w / 2, s4_vals[1] + 0.8, f"29.5 ppl\n(−90.9%)", ha="center", fontsize=9.8, fontweight="bold", color=PURPLE)
    ax1.set_xticks(x)
    ax1.set_xticklabels(groups, fontsize=10.4, color=INK)
    ax1.tick_params(axis="y", labelsize=9.5)
    ax1.set_title("A. 1.3× Peak Surge Stress Test (30 Reps)", fontsize=11.4, fontweight="bold", color=INK, pad=10)
    ax1.set_ylim(0, 38.5)
    ax1.legend(frameon=True, facecolor="white", edgecolor="#D9D8CE", fontsize=9.2, loc="upper left")
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.grid(axis="y", linestyle="--", alpha=0.35, color=GRID, zorder=0)

    # Panel B: Robustness across arrival, calibration & rerouting assumptions (S0 vs S4 visitor wait)
    pairs = [
        ("Field Replay\n(10% reroute)", "S0_Baseline", "S4_Combined"),
        ("5-min Schedule\n(Stochastic)", "Schedule_S0", "Schedule_S4"),
        ("30% Reroute\nto Campus", "Sens_Redirect30", "Sens_Redirect30_S4"),
        ("Flat Service\n(No Segments)", "Cal_100", "Sens_Flat_S4"),
    ]
    px = np.arange(len(pairs))
    s0_r = [float(rows[a]["vis_wait_avg_min"]) for _, a, _ in pairs]
    s4_r = [float(rows[b]["vis_wait_avg_min"]) for _, _, b in pairs]
    r1 = ax2.bar(px - w / 2, s0_r, width=w, color=SLATE, label="S0 Baseline", zorder=3)
    r2 = ax2.bar(px + w / 2, s4_r, width=w, color=TEAL, label="S4 Combined", zorder=3)
    for b, v in zip(r1, s0_r):
        ax2.text(b.get_x() + w / 2, v + 0.08, f"{v:.2f}", ha="center", fontsize=9.4, color=SLATE)
    for b, v, v0 in zip(r2, s4_r, s0_r):
        pct = (v - v0) / v0 * 100
        ax2.text(b.get_x() + w / 2, v + 0.08, f"{v:.2f}\n({pct:.0f}%)", ha="center", fontsize=9.2, fontweight="bold", color=TEAL)
    ax2.set_xticks(px)
    ax2.set_xticklabels([p[0] for p in pairs], fontsize=9.6, color=INK)
    ax2.tick_params(axis="y", labelsize=9.5)
    ax2.set_ylabel("Avg. Visitor Wait (min)", fontsize=10.4, color=INK)
    ax2.set_title("B. Robustness Across Alternative Assumptions", fontsize=11.4, fontweight="bold", color=INK, pad=10)
    ax2.set_ylim(0, 5.2)
    ax2.legend(frameon=True, facecolor="white", edgecolor="#D9D8CE", fontsize=9.2, loc="upper right")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.grid(axis="y", linestyle="--", alpha=0.35, color=GRID, zorder=0)

    plt.tight_layout(w_pad=2.2)
    out = OUT / "en_stress_robustness.png"
    fig.savefig(out, dpi=220, facecolor=PAPER)
    plt.close(fig)
    print("Saved:", out)


if __name__ == "__main__":
    make_cover_arch()
    make_input_fits()
    make_validation()
    make_s0_s4_comparison()
    make_stress_robustness()
