# -*- coding: utf-8 -*-
"""
清华西门周末入校排队系统仿真 · 多重复统计提取(SQLite .db)与高质量可视化图表生成脚本
输出目录: report/figures/（基于仓库根目录自动解析）
"""

import csv
import json
import os
import sqlite3
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROC_DIR = os.path.join(BASE_DIR, "processed_data")
MODEL_DIR = os.path.join(BASE_DIR, "arena_model")
FIG_DIR = os.path.join(BASE_DIR, "report", "figures")
os.makedirs(FIG_DIR, exist_ok=True)

# 配置中文字体
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False


def load_csv(path):
    with open(path, "r", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def main():
    val_q = load_csv(os.path.join(PROC_DIR, "validation_queue_trajectory.csv"))
    val_w = load_csv(os.path.join(PROC_DIR, "validation_wait_samples.csv"))
    sc_path = os.path.join(PROC_DIR, "arena_multi_rep_results.csv")
    if not os.path.exists(sc_path):
        sc_path = os.path.join(PROC_DIR, "arena_scenarios_preview.csv")
    sc_rows = load_csv(sc_path)
    with open(os.path.join(PROC_DIR, "arena_q_trajectories.json"), "r", encoding="utf-8") as f:
        q_traj = json.load(f)

    # ---------------------------------------------------------
    # 图 1: 模型验证图 (实测 18 次队长快照 vs Arena Baseline 仿真曲线)
    # ---------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.2), dpi=180, gridspec_kw={"width_ratios": [1.55, 1.0]})

    obs_t = [float(r["sim_min"]) for r in val_q]
    obs_q = [float(r["observed_queue"]) for r in val_q]
    sim_t = [i * 5.0 for i in range(19)]

    ax1.plot(obs_t, obs_q, "o-", color="#1e293b", linewidth=2.2, markersize=6, label="周日实测队长快照 (18次)", zorder=5)
    if "S0_Baseline" in q_traj:
        ax1.plot(sim_t, q_traj["S0_Baseline"], "s--", color="#2563eb", linewidth=2.2, markersize=5, label="Arena 现状仿真 (Baseline 平稳劝离)")
    if "S0b_Baseline_BurstVal" in q_traj:
        ax1.plot(sim_t, q_traj["S0b_Baseline_BurstVal"], "^-", color="#0ea5e9", linewidth=2.0, markersize=5, alpha=0.9, label="Arena 现状仿真 (含 13:22-13:33 保安集中劝离)")
    if "S4_Combined_Optimal" in q_traj:
        ax1.plot(sim_t, q_traj["S4_Combined_Optimal"], "d-", color="#16a34a", linewidth=2.0, markersize=4.5, alpha=0.85, label="方案4 组合优化 (源头预筛 + 动态潮汐)")

    ax1.axvspan(22.5, 33.0, color="#fef3c7", alpha=0.45, label="实测集中劝离窗 (13:22-13:33)")
    ax1.set_title("图1a · 周日下午西门蛇形总队长：实测 vs Arena 仿真验证", fontsize=12, fontweight="bold")
    ax1.set_xlabel("仿真时间 (分钟，0 = 13:00，90 = 14:30)", fontsize=10)
    ax1.set_ylabel("蛇形队列总人数 (人)", fontsize=10)
    ax1.set_xlim(0, 92)
    ax1.set_ylim(-5, 310)
    ax1.grid(True, linestyle="--", alpha=0.4)
    ax1.legend(fontsize=8.5, loc="upper right")

    # 图 1b: 等待时间分段验证 (开场高峰 13:04-13:07 vs 清空后 13:33-14:30)
    early_obs = [float(r["wait_min"]) for r in val_w if float(r["enter_sim_min"]) <= 10.0]
    late_obs = [float(r["wait_min"]) for r in val_w if float(r["enter_sim_min"]) >= 32.0]
    s0 = next((r for r in sc_rows if r["scenario"] == "S0_Baseline"), sc_rows[0])
    s0b = next((r for r in sc_rows if r["scenario"] == "S0b_Baseline_BurstVal"), s0)

    cats = ["开场高峰队尾\n(13:04-13:07 进队)", "长队清空后\n(13:33-14:30 进队)"]
    obs_means = [np.mean(early_obs), np.mean(late_obs)]
    sim_s0_means = [float(s0["vis_early_wait_min"]), float(s0["vis_late_wait_min"])]
    sim_s0b_means = [float(s0b["vis_early_wait_min"]), float(s0b["vis_late_wait_min"])]

    x = np.arange(len(cats))
    w = 0.25
    b1 = ax2.bar(x - w, obs_means, w, color="#1e293b", label="实测追踪均值")
    b2 = ax2.bar(x, sim_s0_means, w, color="#2563eb", label="Arena Baseline")
    b3 = ax2.bar(x + w, sim_s0b_means, w, color="#0ea5e9", label="Arena 含集中劝离")
    for bars in (b1, b2, b3):
        for bar in bars:
            h = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width() / 2, h + 0.35, f"{h:.2f}m", ha="center", va="bottom", fontsize=8.5)
    ax2.set_title("图1b · 游客分段等待时间验证 (分钟)", fontsize=12, fontweight="bold")
    ax2.set_xticks(x)
    ax2.set_xticklabels(cats, fontsize=10)
    ax2.set_ylabel("平均等待时间 (分钟)", fontsize=10)
    ax2.set_ylim(0, max(obs_means + sim_s0_means + sim_s0b_means) * 1.25)
    ax2.grid(True, axis="y", linestyle="--", alpha=0.4)
    ax2.legend(fontsize=8.5)

    plt.tight_layout()
    plt.savefig(os.path.join(FIG_DIR, "fig1_validation_queue_and_wait.png"), dpi=180)
    plt.close()

    # ---------------------------------------------------------
    # 图 2: 5 大方案多目标权衡对比 (游客平均等待 / 婴儿车宽道等待 / 师生平均等待秒数)
    # ---------------------------------------------------------
    main_ids = [
        ("S0_Baseline", "S0 现状\nBaseline"),
        ("S1_PreScreen_StrollerGuide", "S1 源头预筛\n+宽道引导"),
        ("S2_StaticBorrow_1Gate", "S2 静态借道\n(1师生闸)"),
        ("S3_DynamicTidal_N40", "S3 动态潮汐\n(师生优先)"),
        ("S4_Combined_Optimal", "S4 组合优化\n(预筛+潮汐)"),
    ]
    row_map = {r["scenario"]: r for r in sc_rows}
    avail = [(sid, lbl) for sid, lbl in main_ids if sid in row_map]

    fig, axes = plt.subplots(1, 3, figsize=(15.5, 4.8), dpi=180)
    labels = [lbl for _, lbl in avail]
    x = np.arange(len(avail))
    colors = ["#64748b", "#0ea5e9", "#f59e0b", "#8b5cf6", "#16a34a"]

    # 2a: 游客平均等待时间 (min)
    vis_w = [float(row_map[s]["vis_wait_avg_min"]) for s, _ in avail]
    bars = axes[0].bar(x, vis_w, color=colors[:len(avail)], width=0.58)
    for b, v in zip(bars, vis_w):
        axes[0].text(b.get_x() + b.get_width() / 2, v + 0.15, f"{v:.2f}m", ha="center", va="bottom", fontsize=9, fontweight="bold")
    axes[0].set_title("游客平均等待时间 (分钟) ↓", fontsize=11.5, fontweight="bold")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(labels, fontsize=8.8)
    axes[0].set_ylim(0, max(vis_w) * 1.22 + 0.5)
    axes[0].grid(True, axis="y", linestyle="--", alpha=0.4)

    # 2b: 婴儿车/行李宽通道游客平均等待时间 (min)
    stroll_w = [float(row_map[s]["stroller_wait_avg_min"]) for s, _ in avail]
    bars = axes[1].bar(x, stroll_w, color=colors[:len(avail)], width=0.58)
    for b, v in zip(bars, stroll_w):
        axes[1].text(b.get_x() + b.get_width() / 2, v + 0.15, f"{v:.2f}m", ha="center", va="bottom", fontsize=9, fontweight="bold")
    axes[1].set_title("婴儿车/行李宽道游客等待 (分钟) ↓", fontsize=11.5, fontweight="bold")
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(labels, fontsize=8.8)
    axes[1].set_ylim(0, max(stroll_w) * 1.22 + 0.5)
    axes[1].grid(True, axis="y", linestyle="--", alpha=0.4)

    # 2c: 本校师生平均通行耗时/等待 (秒) — 展示师生权益保护
    camp_w = [float(row_map[s]["campus_wait_avg_sec"]) for s, _ in avail]
    bars = axes[2].bar(x, camp_w, color=colors[:len(avail)], width=0.58)
    for b, v in zip(bars, camp_w):
        axes[2].text(b.get_x() + b.get_width() / 2, v + 0.2, f"{v:.1f}s", ha="center", va="bottom", fontsize=9, fontweight="bold")
    axes[2].set_title("本校师生平均过闸总耗时 (秒) — 权益权衡", fontsize=11.5, fontweight="bold")
    axes[2].set_xticks(x)
    axes[2].set_xticklabels(labels, fontsize=8.8)
    axes[2].set_ylim(0, max(camp_w) * 1.28 + 1.0)
    axes[2].grid(True, axis="y", linestyle="--", alpha=0.4)

    fig.suptitle("图2 · 清华西门 5 套优化方案多目标性能对比 (Process Analyzer 指标)", fontsize=13, fontweight="bold", y=1.02)
    plt.tight_layout()
    plt.savefig(os.path.join(FIG_DIR, "fig2_scenario_kpi_comparison.png"), dpi=180, bbox_inches="tight")
    plt.close()

    # ---------------------------------------------------------
    # 图 3: 5 台闸机利用率对比 (直观展示“中忙右空”与师生通道闲置→均衡)
    # ---------------------------------------------------------
    fig, ax = plt.subplots(figsize=(12.5, 5.0), dpi=180)
    gates = [
        ("util_mid", "游客中道 (Mid)", "#2563eb"),
        ("util_right", "游客右道 (Right)", "#60a5fa"),
        ("util_left", "左道宽通道 (Left)", "#16a34a"),
        ("util_campus_fixed", "师生固定道 (Fixed)", "#7c3aed"),
        ("util_campus_tidal", "师生/潮汐共享道 (Tidal)", "#f97316"),
    ]
    w = 0.15
    for idx, (col, g_lbl, c) in enumerate(gates):
        vals = [float(row_map[s].get(col, 0.0)) for s, _ in avail]
        offset = (idx - 2) * w
        bars = ax.bar(x + offset, vals, w, label=g_lbl, color=c)
        for b, v in zip(bars, vals):
            if v > 1.0:
                ax.text(b.get_x() + b.get_width() / 2, v + 1.2, f"{v:.0f}%", ha="center", va="bottom", fontsize=7.5)
    ax.set_title("图3 · 西门 3+2 异质闸机利用率对比（揭示“中忙右空”与潮汐资源均衡效果）", fontsize=12, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=9.5)
    ax.set_ylabel("闸机利用率 (%)", fontsize=10)
    ax.set_ylim(0, 112)
    ax.axhline(85, color="#dc2626", linestyle=":", linewidth=1.2, label="高负荷警戒线 (85%)")
    ax.grid(True, axis="y", linestyle="--", alpha=0.4)
    ax.legend(ncol=3, fontsize=8.5, loc="upper right")
    plt.tight_layout()
    plt.savefig(os.path.join(FIG_DIR, "fig3_gate_utilization_balance.png"), dpi=180)
    plt.close()

    # ---------------------------------------------------------
    # 图 4: 潮汐阈值敏感性分析 (N=20/40/60) 与 1.3x 客流压力测试
    # ---------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 4.8), dpi=180)

    sens_ids = [
        ("S2_StaticBorrow_1Gate", "静态借道\n(N=0)"),
        ("Sens_Tidal_N20", "潮汐阈值\nN=20"),
        ("S3_DynamicTidal_N40", "潮汐阈值\nN=40"),
        ("Sens_Tidal_N60", "潮汐阈值\nN=60"),
        ("S0_Baseline", "不借道\n(N=∞)"),
    ]
    s_avail = [(sid, lbl) for sid, lbl in sens_ids if sid in row_map]
    sx = np.arange(len(s_avail))
    s_vis = [float(row_map[s]["vis_wait_avg_min"]) for s, _ in s_avail]
    s_camp = [float(row_map[s]["campus_wait_avg_sec"]) for s, _ in s_avail]
    s_act = [float(row_map[s]["tidal_active_pct"]) for s, _ in s_avail]

    ax1_r = ax1.twinx()
    l1 = ax1.plot(sx, s_vis, "o-", color="#2563eb", linewidth=2.2, markersize=7, label="游客平均等待 (分钟)")
    l2 = ax1_r.plot(sx, s_camp, "s--", color="#dc2626", linewidth=2.0, markersize=6, label="师生平均过闸耗时 (秒)")
    ax1.set_title("图4a · 动态潮汐开启阈值 N 敏感性分析", fontsize=11.5, fontweight="bold")
    ax1.set_xticks(sx)
    ax1.set_xticklabels([l for _, l in s_avail], fontsize=9)
    ax1.set_ylabel("游客平均等待 (分钟)", color="#2563eb", fontsize=10)
    ax1_r.set_ylabel("师生平均过闸耗时 (秒)", color="#dc2626", fontsize=10)
    ax1.grid(True, linestyle="--", alpha=0.4)
    lines = l1 + l2
    ax1.legend(lines, [l.get_label() for l in lines], loc="upper left", fontsize=8.5)

    # 图 4b: 1.3x 高峰压力测试对比
    stress_ids = [
        ("S0_Baseline", "1.0× 现状"),
        ("S4_Combined_Optimal", "1.0× 组合优化"),
        ("Stress_1.3x_Baseline", "1.3× 高峰现状"),
        ("Stress_1.3x_Combined", "1.3× 组合优化"),
    ]
    st_avail = [(sid, lbl) for sid, lbl in stress_ids if sid in row_map]
    tx = np.arange(len(st_avail))
    st_w = [float(row_map[s]["vis_wait_avg_min"]) for s, _ in st_avail]
    st_q = [float(row_map[s]["snake_q_max"]) for s, _ in st_avail]
    b_cols = ["#64748b", "#16a34a", "#dc2626", "#059669"]
    bars = ax2.bar(tx, st_w, color=b_cols[:len(st_avail)], width=0.52)
    for b, v, qv in zip(bars, st_w, st_q):
        ax2.text(b.get_x() + b.get_width() / 2, v + 0.2, f"{v:.2f}m\n(峰值{qv:.0f}人)", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    ax2.set_title("图4b · 1.3× 节假日客流压力测试：抗崩溃能力对比", fontsize=11.5, fontweight="bold")
    ax2.set_xticks(tx)
    ax2.set_xticklabels([l for _, l in st_avail], fontsize=9.5)
    ax2.set_ylabel("游客平均等待时间 (分钟)", fontsize=10)
    ax2.set_ylim(0, max(st_w) * 1.28 + 1.0)
    ax2.grid(True, axis="y", linestyle="--", alpha=0.4)

    plt.tight_layout()
    plt.savefig(os.path.join(FIG_DIR, "fig4_sensitivity_and_stress.png"), dpi=180)
    plt.close()
    print("ALL 4 CHARTS SAVED TO:", FIG_DIR)


if __name__ == "__main__":
    main()
