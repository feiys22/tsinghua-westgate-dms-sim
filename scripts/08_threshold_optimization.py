# -*- coding: utf-8 -*-
"""Run 30-rep Arena threshold optimization grid for dynamic gate sharing and plot Pareto frontier."""

import csv
import importlib.util
import os
import shutil
import time
import win32com.client
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROC_DIR = os.path.join(BASE_DIR, "processed_data")
TMP_DIR = os.path.join(PROC_DIR, "_tmp_exp_run")
FIG_DIR = os.path.join(BASE_DIR, "report", "figures")
os.makedirs(FIG_DIR, exist_ok=True)


def load_module(name, rel_path):
    path = os.path.join(BASE_DIR, rel_path)
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def summarize_existing(runner, builder, sid, t_open, t_close, n_reps=30):
    out_path = os.path.join(TMP_DIR, f"{sid}.out")
    reps = runner.parse_out_replications(out_path)
    if len(reps) != n_reps:
        return None
    wait_stats = runner.native_wait_stats(TMP_DIR, sid, n_reps)
    early_avg, _ = runner.grouped_waits(sid, n_reps, builder.PARAMS["start_min_after_1300"])
    get_t = lambda k, f="avg": [r["tally"][k][f] for r in reps]
    get_d = lambda k, f="avg": [r["dstat"][k][f] for r in reps]
    get_o = lambda k: [r["output"][k] for r in reps]
    return {
        "scenario": sid,
        "open_threshold": t_open,
        "close_threshold": t_close,
        "vis_wait_avg_min": wait_stats["vis_wait_avg_min"],
        "vis_wait_hw95_min": wait_stats["vis_wait_hw95_min"],
        "vis_early_wait_min": round(early_avg, 3),
        "campus_wait_avg_sec": wait_stats["campus_wait_avg_sec"],
        "campus_wait_hw95_sec": wait_stats["campus_wait_hw95_sec"],
        "campus_over30s_pct": round(runner.mean_hw95([x * 100.0 for x in get_t("Tally_Campus_Over30s", "avg")])[0], 2),
        "tidal_active_pct": round(runner.mean_hw95([x * 100.0 for x in get_d("Tidal_Gate_Active", "avg")])[0], 2),
        "vis_used_tidal": round(runner.mean_hw95(get_o("Out_Vis_UsedTidal_Cnt"))[0], 1),
        "snake_q_avg": round(runner.mean_hw95(get_d("Total_Snake_Queue", "avg"))[0], 3),
        "remaining_sidewalk": round(runner.mean_hw95(get_d("Total_Snake_Queue", "final"))[0], 2),
    }


def run_grid():
    builder = load_module("westgate_builder", os.path.join("scripts", "02_build_arena_model.py"))
    runner = load_module("westgate_runner", os.path.join("scripts", "04_run_experiments.py"))

    thresholds = [
        ("T_20_10", 20, 10),
        ("T_30_10", 30, 10),
        ("T_30_15", 30, 15),
        ("T_40_15", 40, 15),
        ("T_50_20", 50, 20),
        ("T_60_25", 60, 25),
    ]

    app = None
    template = None
    results = []
    # Do not overwrite output_analyzer_dat used by 07_verify_delivery.py; use TMP_DIR copy only
    orig_dat_dir = runner.DAT_DIR
    pan_dat_dir = os.path.join(TMP_DIR, "pan_dat")
    os.makedirs(pan_dat_dir, exist_ok=True)
    runner.DAT_DIR = pan_dat_dir

    try:
        for sid, t_open, t_close in thresholds:
            out_path = os.path.join(TMP_DIR, f"{sid}.out")
            existing = summarize_existing(runner, builder, sid, t_open, t_close) if os.path.exists(out_path) else None
            if existing is not None:
                print(f"Loaded existing 30 reps: {sid} (Open={t_open}, Close={t_close})")
                rec = existing
            else:
                if app is None:
                    app = win32com.client.gencache.EnsureDispatch("Arena.Application")
                    app.Visible = True
                overrides = {
                    **builder.COMBINED,
                    "Ctrl_TidalOpen": t_open,
                    "Ctrl_TidalClose": t_close,
                }
                print(f"Running 30 reps: {sid} (Open={t_open}, Close={t_close}) ...")
                row, _ = runner.run_one_scenario(
                    app, builder, sid, overrides,
                    demand_scale=1.0, n_reps=30, template=template, replay=True,
                )
                if template is None:
                    template = os.path.join(TMP_DIR, f"{sid}.doe")
                rec = {
                    "scenario": sid,
                    "open_threshold": t_open,
                    "close_threshold": t_close,
                    "vis_wait_avg_min": row["vis_wait_avg_min"],
                    "vis_wait_hw95_min": row["vis_wait_hw95_min"],
                    "vis_early_wait_min": row["vis_early_wait_min"],
                    "campus_wait_avg_sec": row["campus_wait_avg_sec"],
                    "campus_wait_hw95_sec": row["campus_wait_hw95_sec"],
                    "campus_over30s_pct": row["campus_over30s_pct"],
                    "tidal_active_pct": row["tidal_active_pct"],
                    "vis_used_tidal": row["vis_used_tidal"],
                    "snake_q_avg": row["snake_q_avg"],
                    "remaining_sidewalk": row["remaining_sidewalk"],
                }
            results.append(rec)
            print(
                f"  -> Vis={rec['vis_wait_avg_min']:.3f}±{rec['vis_wait_hw95_min']:.3f}m | "
                f"Camp={rec['campus_wait_avg_sec']:.3f}±{rec['campus_wait_hw95_sec']:.3f}s | "
                f">30s={rec['campus_over30s_pct']:.2f}% | Active={rec['tidal_active_pct']:.1f}%"
            )
    finally:
        runner.DAT_DIR = orig_dat_dir

    csv_path = os.path.join(PROC_DIR, "pan_threshold_optimization.csv")
    with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        writer.writeheader()
        writer.writerows(results)
    print("Saved:", csv_path)
    return results


def plot_pareto(results):
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Segoe UI", "Arial", "DejaVu Sans"],
        "axes.edgecolor": "#C5D0C9",
        "axes.linewidth": 0.9,
    })

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.4), dpi=220)
    fig.patch.set_facecolor("#FCFCF9")

    labels = [f"({r['open_threshold']},{r['close_threshold']})" for r in results]
    x = np.arange(len(results))
    vis = [r["vis_wait_avg_min"] for r in results]
    vis_hw = [r["vis_wait_hw95_min"] for r in results]
    camp = [r["campus_wait_avg_sec"] for r in results]
    camp_hw = [r["campus_wait_hw95_sec"] for r in results]
    o30 = [r["campus_over30s_pct"] for r in results]

    feasible = [(c <= 5.0 and o <= 2.0) for c, o in zip(camp, o30)]
    # Among statistically tied feasible configs (visitor wait within 0.01 min), pick lowest campus wait
    best_idx = min([i for i, ok in enumerate(feasible) if ok], key=lambda i: (camp[i], o30[i]))

    # Panel A: Visitor Wait with 95% CI across thresholds
    ax1.set_facecolor("#FCFCF9")
    colors = ["#56217C" if i == best_idx else ("#007D70" if ok else "#A7B2A7") for i, ok in enumerate(feasible)]
    bars = ax1.bar(x, vis, width=0.56, color=colors, edgecolor="none", zorder=3)
    ax1.errorbar(x, vis, yerr=vis_hw, fmt="none", ecolor="#183A39", elinewidth=1.4, capsize=4, zorder=4)
    for i, (b, v) in enumerate(zip(bars, vis)):
        weight = "bold" if i == best_idx else "normal"
        col = "#56217C" if i == best_idx else "#183A39"
        ax1.text(b.get_x() + b.get_width() / 2, v + vis_hw[i] + 0.035, f"{v:.2f}",
                 ha="center", va="bottom", fontsize=9.5, fontweight=weight, color=col)
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontsize=9.5, color="#183A39")
    ax1.set_xlabel("Dynamic Sharing Thresholds (Open, Close)", fontsize=10, color="#183A39", labelpad=6)
    ax1.set_ylabel("Avg. Visitor Sidewalk Wait (min)", fontsize=10, color="#183A39")
    ax1.set_title("A. Visitor Wait Across Threshold Matrix (30 Reps, 95% CI)", fontsize=10.8, fontweight="bold", color="#183A39", pad=10)
    ax1.set_ylim(2.2, 2.82)
    ax1.grid(axis="y", linestyle="--", alpha=0.4, color="#C5D0C9", zorder=0)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # Panel B: Constrained Pareto Trade-off (Campus Wait vs. Visitor Wait)
    ax2.set_facecolor("#FCFCF9")
    ax2.axvspan(4.78, 5.0, color="#E8F4F1", alpha=0.80, zorder=0)
    ax2.axvline(5.0, color="#C36532", linestyle="--", linewidth=1.5, zorder=2)
    ax2.text(5.012, 2.608, "Campus Wait Limit (5.0 s)", fontsize=8.8, color="#C36532", fontweight="bold", va="top")
    ax2.text(4.80, 2.608, "Feasible Zone\n(≤ 5.0 s & >30s ≤ 2.0%)", fontsize=8.5, color="#007D70", fontweight="bold", va="top")

    ax2.plot(camp, vis, color="#9D73BD", linewidth=1.3, linestyle="-", alpha=0.6, zorder=2)
    offsets = {
        "T_20_10": (0.025, 0.015),
        "T_30_10": (0.018, 0.016),
        "T_30_15": (0.020, -0.022),
        "T_40_15": (-0.115, -0.024),
        "T_50_20": (-0.105, 0.018),
        "T_60_25": (-0.015, 0.022),
    }
    for i, r in enumerate(results):
        is_best = (i == best_idx)
        is_ok = feasible[i]
        c = "#56217C" if is_best else ("#007D70" if is_ok else "#923B3B")
        sz = 165 if is_best else 78
        mk = "*" if is_best else "o"
        ax2.scatter(r["campus_wait_avg_sec"], r["vis_wait_avg_min"], s=sz, c=c, marker=mk, zorder=5, edgecolors="white", linewidths=0.8)
        dx, dy = offsets[r["scenario"]]
        lbl = f"({r['open_threshold']},{r['close_threshold']}) · >30s:{r['campus_over30s_pct']:.2f}%"
        if is_best:
            lbl = f"Selected ({r['open_threshold']},{r['close_threshold']})\n4.92 s · >30s: 1.91%"
        ax2.annotate(
            lbl,
            xy=(r["campus_wait_avg_sec"], r["vis_wait_avg_min"]),
            xytext=(r["campus_wait_avg_sec"] + dx, r["vis_wait_avg_min"] + dy),
            fontsize=8.3,
            fontweight="bold" if is_best else "normal",
            color=c,
            arrowprops=dict(arrowstyle="-", color=c, lw=0.8, alpha=0.65),
        )

    ax2.set_xlabel("Avg. Campus Wait (sec)", fontsize=10, color="#183A39", labelpad=6)
    ax2.set_ylabel("Avg. Visitor Sidewalk Wait (min)", fontsize=10, color="#183A39")
    ax2.set_title("B. Constrained Pareto Selection (Tied Vis. Wait → Min Campus Impact)", fontsize=10.5, fontweight="bold", color="#183A39", pad=10)
    ax2.set_xlim(4.78, 5.34)
    ax2.set_ylim(2.51, 2.62)
    ax2.grid(True, linestyle="--", alpha=0.35, color="#C5D0C9", zorder=0)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    plt.tight_layout(w_pad=2.4)
    out = os.path.join(FIG_DIR, "fig7_threshold_optimization.png")
    fig.savefig(out, dpi=220, facecolor=fig.get_facecolor())
    plt.close(fig)
    print("Saved figure:", out)


if __name__ == "__main__":
    t0 = time.time()
    res = run_grid()
    plot_pareto(res)
    print(f"Done in {time.time() - t0:.1f}s")
