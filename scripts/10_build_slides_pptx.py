# -*- coding: utf-8 -*-
"""Build the 12-slide English presentation via officecli batch (unified West Gate editorial theme)."""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PPTX = ROOT / "slides" / "WestGate_Simulation_Optimization_EN.pptx"
ASSETS = ROOT / "slides" / "assets"
FIGS = ROOT / "report" / "figures"

# Palette unified with West Gate animation
PAPER = "FCFCF9"
WHITE = "FFFFFF"
PURPLE = "56217C"
LILAC_BG = "F3E8FD"
LILAC_BD = "D3C6DB"
LILAC_TXT = "D8B9F0"
SLATE = "2B3E4F"
SLATE_LT = "5A7D9A"
INK = "183A39"
TEAL = "007D70"
TEAL_BG = "E8F4F1"
RUST = "C36532"
RUST_BG = "FAEEE7"
MUTED = "60746E"
BORDER = "D5DDD8"

HEAD_FONT = "Georgia"
BODY_FONT = "Segoe UI"


def p_str(path):
    return str(path.resolve())


def build_commands():
    cmds = []
    slide_idx = [0]

    def new_slide(bg=PAPER):
        slide_idx[0] += 1
        cmds.append({"command": "add", "parent": "/", "type": "slide", "props": {"background": bg}})
        return f"/slide[{slide_idx[0]}]"

    def box(sl, x, y, w, h, fill=WHITE, line=None, lw="1pt", geom="rect", adj=None):
        props = {"x": f"{x:.2f}cm", "y": f"{y:.2f}cm", "width": f"{w:.2f}cm", "height": f"{h:.2f}cm", "geometry": geom}
        if fill is not None:
            props["fill"] = fill
        if line is not None:
            props["line"] = line
            props["lineWidth"] = lw
        if adj is not None:
            props["adj"] = adj
        cmds.append({"command": "add", "parent": sl, "type": "shape", "props": props})

    def txt(sl, x, y, w, h, text, size=18, color=INK, font=BODY_FONT, bold=False, italic=False,
            align="left", valign="top", fill=None, line=None, lw="1pt", margin="0.06cm", line_spacing=None):
        props = {
            "x": f"{x:.2f}cm", "y": f"{y:.2f}cm", "width": f"{w:.2f}cm", "height": f"{h:.2f}cm",
            "text": text, "font": font, "size": f"{size}pt", "color": color,
            "align": align, "valign": valign, "margin": margin,
        }
        if bold:
            props["bold"] = "true"
        if italic:
            props["italic"] = "true"
        if fill is not None:
            props["fill"] = fill
        if line is not None:
            props["line"] = line
            props["lineWidth"] = lw
        if line_spacing is not None:
            props["lineSpacing"] = line_spacing
        cmds.append({"command": "add", "parent": sl, "type": "shape", "props": props})

    def pic(sl, x, y, w, h, path):
        cmds.append({
            "command": "add", "parent": sl, "type": "picture",
            "props": {"x": f"{x:.2f}cm", "y": f"{y:.2f}cm", "width": f"{w:.2f}cm", "height": f"{h:.2f}cm", "src": p_str(path)},
        })

    def header(sl, eyebrow, title, num):
        txt(sl, 1.6, 0.45, 22.0, 0.65, eyebrow, size=11, color=PURPLE, bold=True, margin="0cm")
        txt(sl, 1.6, 1.05, 30.8, 1.75, title, size=34, color=INK, font=HEAD_FONT, bold=True, margin="0cm")
        box(sl, 1.6, 2.88, 2.8, 0.09, fill=PURPLE)
        box(sl, 1.6, 18.0, 30.67, 0.03, fill=BORDER)
        txt(sl, 1.6, 18.12, 22.0, 0.65, "Tsinghua West Gate · Queue Simulation & Optimization",
            size=11, color=MUTED, margin="0cm")
        txt(sl, 28.2, 18.12, 4.07, 0.65, f"{num:02d} / 12", size=11, color=MUTED, bold=True, align="right", margin="0cm")

    # =========================================================================
    # SLIDE 1: COVER (Editorial Poster Split — NO subtitle!)
    # =========================================================================
    s1 = new_slide(PAPER)
    box(s1, 0, 0, 12.2, 19.05, fill=PURPLE)
    txt(s1, 1.3, 1.35, 9.6, 0.85, "TSINGHUA UNIVERSITY", size=13, color=LILAC_TXT, bold=True, margin="0cm")
    box(s1, 1.3, 2.25, 9.6, 0.05, fill=LILAC_TXT)
    pic(s1, 0.6, 7.6, 11.0, 6.89, ASSETS / "cover_westgate_arch.png")
    box(s1, 1.3, 16.45, 9.6, 0.05, fill=LILAC_TXT)
    txt(s1, 1.3, 16.8, 9.6, 0.85, "West Gate · Weekend Access Study", size=14, color=LILAC_TXT, font=HEAD_FONT, margin="0cm")

    txt(s1, 14.2, 3.4, 18.2, 0.85, "DATA MODELING & SIMULATION ANALYSIS · AUTUMN 2026",
        size=13, color=TEAL, bold=True, margin="0cm")
    txt(s1, 14.2, 5.0, 18.2, 7.2, "Tsinghua West Gate:\nQueue Simulation\n& Optimization",
        size=44, color=INK, font=HEAD_FONT, bold=True, margin="0cm", line_spacing="1.15x")
    box(s1, 14.2, 12.6, 4.2, 0.12, fill=PURPLE)
    txt(s1, 14.2, 13.5, 17.5, 1.1, "DMS Project Group · December 2026",
        size=18, color=MUTED, margin="0cm")

    # =========================================================================
    # SLIDE 2: STORY & WHY SIMULATION?
    # =========================================================================
    s2 = new_slide()
    header(s2, "01 · MOTIVATION & PROBLEM FRAMING", "Weekend Contrast & Why Simulation", 2)

    # Left column: 2 observation cards
    box(s2, 1.6, 3.45, 14.6, 5.8, fill=WHITE, line=BORDER)
    box(s2, 1.6, 3.45, 14.6, 0.15, fill=TEAL)
    txt(s2, 2.1, 3.85, 13.6, 1.05, "Tourist Sidewalk Bottleneck", size=20, color=TEAL, bold=True, margin="0cm")
    txt(s2, 2.1, 5.0, 13.6, 3.9,
        "Every weekend leaving campus for part-time work: 260+ tourists packed along the sidewalk, waiting ~19 min at early peak.",
        size=18, color=INK, margin="0cm", line_spacing="1.18x")

    box(s2, 1.6, 9.65, 14.6, 5.35, fill=WHITE, line=BORDER)
    box(s2, 1.6, 9.65, 14.6, 0.15, fill=RUST)
    txt(s2, 2.1, 10.05, 13.6, 1.05, "Idle Campus Lanes Next Door", size=20, color=RUST, bold=True, margin="0cm")
    txt(s2, 2.1, 11.2, 13.6, 3.4,
        "Meters away, students and faculty clear two Campus lanes in 3.5 seconds — Lane 2 sits at only 23% utilization.",
        size=18, color=INK, margin="0cm", line_spacing="1.18x")

    # Right column: Why Simulation card (DMS-13 P79)
    box(s2, 16.9, 3.45, 15.37, 11.55, fill=LILAC_BG, line=LILAC_BD)
    box(s2, 16.9, 3.45, 0.2, 11.55, fill=PURPLE)
    txt(s2, 17.6, 3.85, 14.2, 1.1, "Why Analytical Formulas Fail", size=21, color=PURPLE, font=HEAD_FONT, bold=True, margin="0cm")
    txt(s2, 17.6, 5.1, 14.2, 9.6,
        "Queueing formulas fail on five coupled features:\n"
        "• 266-person backlog + bursty group arrivals\n"
        "• Hysteresis sharing (Open ≥ 40 / Close ≤ 15)\n"
        "• Strict campus priority on borrowed gate\n"
        "• Failed scans & denied-visitor rerouting\n"
        "• Non-stationary peak dissipation",
        size=17, color=INK, margin="0cm", line_spacing="1.15x")

    # Bottom thesis bar
    txt(s2, 1.6, 15.45, 30.67, 2.05,
        "Goal: Relieve tourist queues while protecting fast campus access (≤ 5 s avg, ≤ 2% over 30 s).",
        size=18, color=WHITE, bold=True, align="center", valign="middle", fill=PURPLE, margin="0.15cm")

    # =========================================================================
    # SLIDE 3: AI-BUILT FIELD TIMER & DATA COLLECTION
    # =========================================================================
    s3 = new_slide()
    header(s3, "02 · FIELD DATA COLLECTION", "AI-Built 3-Role Field Survey Tool", 3)

    # Left: 3-phone showcase (exact ratio 1.529 -> w=19.2, h=12.56)
    box(s3, 1.5, 3.55, 19.4, 12.76, fill=WHITE, line=BORDER)
    pic(s3, 1.6, 3.65, 19.2, 12.56, FIGS / "field_timer_tool.png")

    # Right column: 2 generous cards
    box(s3, 21.5, 3.55, 10.77, 6.45, fill=TEAL_BG, line=BORDER)
    txt(s3, 21.95, 3.82, 9.9, 1.0, "3 Simultaneous Roles", size=20, color=TEAL, bold=True, margin="0cm")
    txt(s3, 21.95, 4.88, 9.9, 4.95,
        "• Tab 1: 3 gates & splits\n"
        "• Tab 2: Arrivals & waits\n"
        "• Tab 3: Campus & photo\n"
        "• One-tap ms CSV export",
        size=17, color=INK, margin="0cm", line_spacing="1.15x")

    box(s3, 21.5, 10.3, 10.77, 7.25, fill=WHITE, line=BORDER)
    box(s3, 21.5, 10.3, 10.77, 0.14, fill=PURPLE)
    txt(s3, 21.95, 10.62, 9.9, 1.0, "Sunday Peak Dataset", size=20, color=PURPLE, bold=True, margin="0cm")
    txt(s3, 21.95, 11.68, 9.9, 5.5,
        "• 831 batches / 1,386 arrivals\n"
        "• 266 initial sidewalk backlog\n"
        "• 18 queue & 14 wait tracks\n"
        "• 7 split windows (516 ppl)\n"
        "• Sat. campus: 575 batches",
        size=17, color=INK, margin="0cm", line_spacing="1.14x")

    # =========================================================================
    # SLIDE 4: INPUT ANALYSIS (ARENA INPUT ANALYZER)
    # =========================================================================
    s4 = new_slide()
    header(s4, "03 · INPUT MODELING", "Input Modeling & Arena Input Analyzer", 4)

    # Left: Refined Native Input Analyzer screenshot (exact ratio 0.879 -> w=10.64, h=12.10)
    txt(s4, 1.6, 3.32, 10.8, 0.8, "Arena Input Analyzer Cross-Check (n = 117)",
        size=13, color=PURPLE, bold=True, margin="0cm")
    box(s4, 1.55, 4.15, 10.74, 12.20, fill=WHITE, line=BORDER)
    pic(s4, 1.6, 4.2, 10.64, 12.10, FIGS / "arena_input_analyzer.png")
    txt(s4, 1.6, 16.42, 10.8, 1.42,
        "1 + LOGN(5.6, 4.7) (6.60 s) · SqErr 0.0021\nChi-Sq p > 0.75 · K-S p > 0.15 (same family)",
        size=11.5, color=MUTED, bold=True, margin="0cm", line_spacing="1.12x")

    # Right top: 3 core fitted distributions (exact ratio 3.013 -> w=19.1, h=6.34)
    txt(s4, 13.05, 3.32, 19.2, 0.8, "Model Inputs · Python MLE Fit (All K-S p > 0.35)",
        size=14, color=TEAL, bold=True, margin="0cm")
    box(s4, 13.0, 4.15, 19.27, 6.44, fill=WHITE, line=BORDER)
    pic(s4, 13.08, 4.2, 19.1, 6.34, ASSETS / "en_input_fits.png")

    # Right bottom: Scope & 3 Data Categories
    box(s4, 13.0, 10.85, 19.27, 6.95, fill=WHITE, line=BORDER)
    box(s4, 13.0, 10.85, 0.18, 6.95, fill=TEAL)
    txt(s4, 13.6, 11.08, 18.2, 0.95, "Model Parameters, Scope & Data", size=19.5, color=INK, bold=True, margin="0cm")
    txt(s4, 13.6, 12.05, 18.2, 5.65,
        "• Model Uses Python MLE: Campus mean 6.71 s vs. Input Analyzer 6.60 s (same Shifted Lognormal family).\n"
        "• Rules: 5 gates (3 visitor + 2 campus), 7/194 fail-to-Wide, 10% denied reroute.\n"
        "• Scope: North exit excluded; photo plaza isolated on Stream 9.",
        size=15.5, color=INK, margin="0cm", line_spacing="1.12x")

    # =========================================================================
    # SLIDE 5: MODEL ARCHITECTURE, KEY KPIS & VALIDATION
    # =========================================================================
    s5 = new_slide()
    header(s5, "04 · MODEL CORE & VALIDATION", "Key KPIs, Architecture & Validation", 5)

    # Top row: 3 KPI cards (y=3.35, h=3.45)
    kpis = [
        (1.6, TEAL, "KPI 1 · Primary Objective", "Visitor Wait (min)", "Sidewalk to gate (S0: 4.21 m)"),
        (12.0, RUST, "KPI 2 · Campus Guard", "Campus Wait (sec)", "Limit ≤ 5.0 s (S0: 3.54 s)"),
        (22.4, PURPLE, "KPI 3 · Tail-Risk Guard", "Campus > 30s (%)", "Limit ≤ 2.0% (S0: 0.95%)"),
    ]
    for kx, kcol, ktag, ktitle, ksub in kpis:
        box(s5, kx, 3.35, 9.87, 3.45, fill=WHITE, line=BORDER)
        box(s5, kx, 3.35, 9.87, 0.14, fill=kcol)
        txt(s5, kx + 0.4, 3.68, 9.1, 0.75, ktag, size=13, color=kcol, bold=True, margin="0cm")
        txt(s5, kx + 0.4, 4.45, 9.1, 1.05, ktitle, size=20, color=INK, bold=True, margin="0cm")
        txt(s5, kx + 0.4, 5.6, 9.1, 0.95, ksub, size=14, color=MUTED, margin="0cm")

    # Bottom left: Calibration checks (ratio 2.886 -> w=20.0, h=6.93)
    box(s5, 1.6, 7.15, 20.2, 7.13, fill=WHITE, line=BORDER)
    pic(s5, 1.7, 7.25, 20.0, 6.93, ASSETS / "en_validation.png")
    txt(s5, 1.6, 14.55, 20.2, 3.15,
        "3 submodels + 3,500-slot FIFO array (Student Edition OK). Batch runs disable animation for fast 30-rep statistics; Demo builds match Rep 1 identically.",
        size=15, color=MUTED, margin="0cm", line_spacing="1.15x")

    # Bottom right: Verification vs Validation
    box(s5, 22.3, 7.15, 9.97, 10.5, fill=LILAC_BG, line=LILAC_BD)
    txt(s5, 22.75, 7.45, 9.1, 1.05, "Verify vs. Validate", size=20, color=PURPLE, font=HEAD_FONT, bold=True, margin="0cm")
    txt(s5, 22.75, 8.5, 9.1, 9.0,
        "• Verify: 100% flow balance; streams 8/9/10 isolated.\n\n"
        "• Same-Day Fit: 16 queues (MAE 9.81), 12 waits (11.5 s).\n\n"
        "• Gaps: 13:17 (209 vs 262) & late pass (267 vs ~379); 0.55 pace is descriptive.",
        size=15, color=INK, margin="0cm", line_spacing="1.12x")

    # =========================================================================
    # SLIDE 6: LIVE ARENA DEMO 1 — CURRENT SYSTEM (S0 BASELINE)
    # =========================================================================
    s6 = new_slide()
    header(s6, "05 · LIVE DEMO (BASELINE)", "Live Demo 1: Current Baseline (S0)", 6)

    # Left: S0 map keyframe backup (ratio 1.687 -> w=19.6, h=11.62)
    box(s6, 1.55, 3.5, 19.7, 11.72, fill=WHITE, line=BORDER)
    pic(s6, 1.6, 3.55, 19.6, 11.62, FIGS / "arena_S0_map.png")
    txt(s6, 1.6, 15.5, 19.6, 2.1,
        "S0 Keyframe (13:06:14): 250 visitors queued on sidewalk; Middle & Right gates busy while Campus lanes stay clear.",
        size=15, color=MUTED, margin="0cm", line_spacing="1.15x")

    # Right: Live Demo cues
    txt(s6, 21.8, 3.5, 10.47, 1.85, "LIVE ARENA DEMO\nWestGate_S0_Baseline.doe",
        size=16, color=WHITE, bold=True, align="center", valign="middle", fill=SLATE, margin="0.1cm")

    box(s6, 21.8, 5.65, 10.47, 9.3, fill=WHITE, line=BORDER)
    txt(s6, 22.25, 5.95, 9.6, 1.05, "Pause Checkpoints", size=20, color=SLATE, bold=True, margin="0cm")
    txt(s6, 22.25, 7.1, 9.6, 7.6,
        "1. Key [1] 2D Stage:\n250+ backlog vs. idle Lane 2.\n\n"
        "2. Key [5] Gate Zoom:\nSide-gate denial & 10% reroute.\n\n"
        "3. Key [2] Dashboard:\n4.21 min vs. 3.54 s baseline.",
        size=16, color=INK, margin="0cm", line_spacing="1.15x")

    txt(s6, 21.8, 15.25, 10.47, 2.4,
        "DMS-13: Animation aids intuition; decisions rest on 30-rep statistics.",
        size=14, color=MUTED, italic=True, valign="middle", fill=TEAL_BG, line=BORDER, margin="0.18cm")

    # =========================================================================
    # SLIDE 7: OPTIMIZATION IDEAS — MULTI-STRATEGY DESIGN
    # =========================================================================
    s7 = new_slide()
    header(s7, "06 · IMPROVEMENT DESIGN", "Multi-Strategy Improvement Design", 7)

    levers = [
        (1.6, SLATE_LT, "S1 · ID Reminder",
         "App pop-up & audio cues get IDs ready before the gate.",
         "−10% normal scan time\n(Tested at 5% & 15%)"),
        (12.0, "7E57A6", "S2 · Lane Guidance",
         "Ground arrows & staff remove Middle-lane crowd bias.",
         "Strict shortest-lane rule\n(50/50 split on ties)"),
        (22.4, RUST, "S3 · Dynamic Sharing",
         "Borrow Campus Lane 2 during heavy visitor surges.",
         "Open ≥ 40 / Close ≤ 15\nStrict campus priority"),
    ]
    for lx, lcol, ltitle, ldesc, lmod in levers:
        box(s7, lx, 3.5, 9.87, 7.7, fill=WHITE, line=BORDER)
        box(s7, lx, 3.5, 9.87, 0.16, fill=lcol)
        txt(s7, lx + 0.45, 3.9, 9.0, 1.05, ltitle, size=20, color=INK, bold=True, margin="0cm")
        txt(s7, lx + 0.45, 5.1, 9.0, 3.0, ldesc, size=18, color=INK, margin="0cm", line_spacing="1.18x")
        box(s7, lx + 0.45, 8.35, 9.0, 2.45, fill=PAPER, line=BORDER)
        txt(s7, lx + 0.65, 8.6, 8.6, 2.0, lmod, size=15, color=MUTED, bold=True, margin="0cm", line_spacing="1.18x")

    # Bottom constrained optimization banner
    box(s7, 1.6, 11.75, 30.67, 5.85, fill=LILAC_BG, line=LILAC_BD)
    box(s7, 1.6, 11.75, 0.25, 5.85, fill=PURPLE)
    txt(s7, 2.35, 12.1, 29.3, 1.05, "S4 Combined (S1 + S2 + S3) · Constrained Optimization",
        size=21, color=PURPLE, font=HEAD_FONT, bold=True, margin="0cm")
    txt(s7, 2.35, 13.3, 29.3, 4.0,
        "Objective:     Minimize  Avg. Visitor Sidewalk Wait (min)\n"
        "Subject to:    Avg. Campus Wait ≤ 5.0 s   AND   Campus > 30s ≤ 2.0%\n"
        "Method:        Stepwise S0–S4 ablation + 6-pair threshold grid (30 reps each).",
        size=18, color=INK, margin="0cm", line_spacing="1.2x")

    # =========================================================================
    # SLIDE 8: MULTI-SCENARIO EVALUATION (S0-S4 & OUTPUT ANALYZER)
    # =========================================================================
    s8 = new_slide()
    header(s8, "07 · MULTI-SCENARIO EVALUATION", "S0–S4 Ablation & Output Analyzer", 8)

    # Left top: S0-S4 comparison chart (ratio 2.747 -> w=17.6, h=6.41)
    box(s8, 1.55, 3.45, 17.7, 6.51, fill=WHITE, line=BORDER)
    pic(s8, 1.6, 3.5, 17.6, 6.41, ASSETS / "en_s0_s4_comparison.png")

    # Left bottom: Marginal contribution takeaways
    box(s8, 1.55, 10.3, 17.7, 7.4, fill=WHITE, line=BORDER)
    box(s8, 1.55, 10.3, 0.18, 7.4, fill=PURPLE)
    txt(s8, 2.1, 10.55, 16.8, 0.95, "Marginal Contributions (30 Reps)", size=19, color=PURPLE, bold=True, margin="0cm")
    txt(s8, 2.1, 11.55, 16.8, 6.05,
        "• S2 Guidance (−0.04 m): both ID lanes already ~88% full.\n"
        "• S1 Reminder (−0.44 m): −10.5% wait, zero campus cost.\n"
        "• S3 Sharing (−1.27 m): biggest lever; campus at 5.07 s.\n"
        "• S4 Combined (−1.64 m, −39%): early 18.5→11.3 m; 4.92 s ✓",
        size=15.5, color=INK, margin="0cm", line_spacing="1.15x")

    # Right: Refined compact Output Analyzer Paired-t screenshot (ratio 2.164 -> w=12.4, h=5.73)
    txt(s8, 19.8, 3.35, 12.47, 0.8, "Output Analyzer · Paired-t (95% CI)",
        size=14, color=PURPLE, bold=True, margin="0cm")
    box(s8, 19.75, 4.18, 12.52, 5.83, fill=WHITE, line=BORDER)
    pic(s8, 19.81, 4.23, 12.4, 5.73, FIGS / "arena_output_analyzer.png")

    # Right bottom: Stat pill
    txt(s8, 19.75, 10.35, 12.52, 7.3,
        "Paired-t Proof (30 Reps)\n\n"
        "S0 − S4 Visitor Wait:\n1.64 ± 0.06 min\nREJECT H0 (α = 0.05)\n\n"
        "Campus Trade-off:\n+1.38 s (4.92 s ≤ 5.0 s ✓)",
        size=16.5, color=WHITE, bold=True, align="center", valign="middle", fill=PURPLE, margin="0.2cm", line_spacing="1.15x")

    # =========================================================================
    # SLIDE 9: THRESHOLD OPTIMIZATION (PAN METHODOLOGY)
    # =========================================================================
    s9 = new_slide()
    header(s9, "08 · THRESHOLD SENSITIVITY", "Threshold Sensitivity & Practical Selection", 9)

    # Top wide chart: fig7_threshold_optimization.png (ratio 2.545 -> w=25.8, h=10.14)
    box(s9, 3.95, 3.35, 25.96, 10.24, fill=WHITE, line=BORDER)
    pic(s9, 4.03, 3.4, 25.8, 10.14, FIGS / "fig7_threshold_optimization.png")

    # Bottom 3 crisp decision cards (y=13.95, h=3.75)
    cards9 = [
        (1.6, SLATE, "1. PAN-Style Control Sweep",
         "6 Open/Close pairs × 30 reps via Arena COM; visitor wait is statistically flat (2.55–2.57 m)."),
        (12.0, TEAL, "2. Flat Plateau = Robustness",
         "(30,15)–(60,25) have overlapping CIs (4.92–4.96 ± 0.26 s): insensitive to visual counting error."),
        (22.4, PURPLE, "3. Practical Point: (40, 15)",
         "Selected operationally over (20,10) (5.16 s): lowest point avg (4.92 s) + 25-ppl anti-flip buffer."),
    ]
    for cx, ccol, ctitle, cbody in cards9:
        box(s9, cx, 13.95, 9.87, 3.75, fill=WHITE, line=BORDER)
        box(s9, cx, 13.95, 9.87, 0.13, fill=ccol)
        txt(s9, cx + 0.35, 14.2, 9.2, 0.85, ctitle, size=16, color=ccol, bold=True, margin="0cm")
        txt(s9, cx + 0.35, 15.1, 9.2, 2.45, cbody, size=14, color=INK, margin="0cm", line_spacing="1.15x")

    # =========================================================================
    # SLIDE 10: LIVE ARENA DEMO 2 — OPTIMIZED SYSTEM (S4 COMBINED)
    # =========================================================================
    s10 = new_slide()
    header(s10, "09 · LIVE DEMO (OPTIMIZED)", "Live Demo 2: S4 Sharing in Action", 10)

    # Left column: 2 stacked S4 keyframes (ratio 1.687 -> w=11.0, h=6.52)
    box(s10, 1.55, 3.35, 11.1, 6.62, fill=WHITE, line=BORDER)
    pic(s10, 1.6, 3.4, 11.0, 6.52, FIGS / "arena_S4_map.png")
    txt(s10, 1.6, 10.05, 11.1, 0.9, "Top: Sharing ON (Q ≥ 40) · Bottom: OFF (Q ≤ 15)",
        size=12, color=RUST, bold=True, margin="0cm")

    box(s10, 1.55, 11.0, 11.1, 6.62, fill=WHITE, line=BORDER)
    pic(s10, 1.6, 11.05, 11.0, 6.52, FIGS / "arena_S4_closed.png")

    # Right column: Live Demo badge + Dashboard keyframe + KPIs + Checkpoints
    txt(s10, 13.3, 3.35, 18.97, 1.35, "LIVE ARENA DEMO · WestGate_S4_Combined.doe (40 / 15)",
        size=16, color=WHITE, bold=True, align="center", valign="middle", fill=PURPLE, margin="0.1cm")

    # Dashboard preview (ratio 1.687 -> w=12.4, h=7.35)
    box(s10, 13.3, 4.95, 12.5, 7.45, fill=WHITE, line=BORDER)
    pic(s10, 13.35, 5.0, 12.4, 7.35, FIGS / "arena_S4_dashboard.png")

    # Side KPI card next to dashboard
    box(s10, 26.2, 4.95, 6.07, 7.45, fill=LILAC_BG, line=LILAC_BD)
    txt(s10, 26.5, 5.2, 5.5, 0.9, "30-Rep Final", size=16, color=PURPLE, bold=True, margin="0cm")
    txt(s10, 26.5, 6.15, 5.5, 6.0,
        "Visitor Wait:\n2.57 min (−39%)\n"
        "Campus Wait:\n4.92 sec\n"
        "Campus >30s:\n1.91%\n"
        "Active: 27.0%",
        size=14, color=INK, bold=True, margin="0cm", line_spacing="1.12x")

    # Bottom right checkpoints
    box(s10, 13.3, 12.7, 18.97, 4.95, fill=WHITE, line=BORDER)
    box(s10, 13.3, 12.7, 0.18, 4.95, fill=PURPLE)
    txt(s10, 13.85, 12.92, 18.1, 0.95, "Live Demo Walkthrough Points", size=18, color=PURPLE, bold=True, margin="0cm")
    txt(s10, 13.85, 13.82, 18.1, 3.7,
        "1. Peak Trigger: Orange lamp lights; visitors follow purple 'When open' arc.\n"
        "2. Auto Close: At Q ≤ 15 lamp turns gray — campus lane restored.\n"
        "3. Key [2] Dashboard: Live queue curve & all three KPIs together.",
        size=14, color=INK, margin="0cm", line_spacing="1.12x")

    # =========================================================================
    # SLIDE 11: ROBUSTNESS & 1.3x STRESS TESTING
    # =========================================================================
    s11 = new_slide()
    header(s11, "10 · ROBUSTNESS & STRESS TEST", "Robustness & 1.3× Surge Stress Test", 11)

    # Top wide chart: en_stress_robustness.png (ratio 2.815 -> w=28.0, h=9.95)
    box(s11, 2.85, 3.35, 28.16, 10.05, fill=WHITE, line=BORDER)
    pic(s11, 2.93, 3.4, 28.0, 9.95, ASSETS / "en_stress_robustness.png")

    # Bottom 3 summary cards (y=13.75, h=3.95)
    cards11 = [
        (1.6, PURPLE, "1.3× Surge Resilience",
         "S0 stalls with 323.7 stuck at 14:30 (12.44 m wait). S4 cuts backlog 91% (29.5 left, 3.80 m wait)."),
        (12.0, TEAL, "Model Invariance",
         "Stochastic 5-min (−39%) & flat service (1.42→0.77 m, −46%) keep the same policy ranking."),
        (22.4, RUST, "30% Reroute Check",
         "Even if 30% of denied visitors join campus lanes, S4 adds just +0.38 s to campus wait (5.30 s)."),
    ]
    for cx, ccol, ctitle, cbody in cards11:
        box(s11, cx, 13.75, 9.87, 3.95, fill=WHITE, line=BORDER)
        box(s11, cx, 13.75, 9.87, 0.13, fill=ccol)
        txt(s11, cx + 0.35, 14.02, 9.2, 0.85, ctitle, size=16, color=ccol, bold=True, margin="0cm")
        txt(s11, cx + 0.35, 14.92, 9.2, 2.6, cbody, size=14, color=INK, margin="0cm", line_spacing="1.15x")

    # =========================================================================
    # SLIDE 12: CONCLUSION, ZERO-HARDWARE ROLLOUT & LIMITATIONS
    # =========================================================================
    s12 = new_slide()
    header(s12, "11 · CONCLUSION & IMPLEMENTATION", "Zero-Hardware Rollout & Conclusions", 12)

    # Left column: 3 Managerial Rollout Steps
    box(s12, 1.6, 3.45, 15.2, 14.15, fill=WHITE, line=BORDER)
    box(s12, 1.6, 3.45, 15.2, 0.18, fill=TEAL)
    txt(s12, 2.15, 3.88, 14.1, 1.05, "Zero-Hardware Rollout Plan", size=20, color=TEAL, font=HEAD_FONT, bold=True, margin="0cm")
    txt(s12, 2.15, 5.05, 14.1, 12.1,
        "1. Stanchion Markers (40 / 15 Lines)\n"
        "Mark 40-person and 15-person sidewalk lines; guards flip the 'Shared' sign by sight — zero sensors.\n\n"
        "2. Pre-Entry ID Reminder\n"
        "Add an ID-ready pop-up to booking app + short queue audio prompt.\n\n"
        "3. Queue-Head Ground Arrows\n"
        "Split visitors evenly across Middle & Right ID gates.",
        size=17, color=INK, margin="0cm", line_spacing="1.16x")

    # Right top: Hero Conclusion Card (Purple)
    box(s12, 17.5, 3.45, 14.77, 6.95, fill=PURPLE)
    txt(s12, 18.1, 3.82, 13.6, 1.0, "Key Impact · S4 vs. S0 (30 Reps)", size=20, color=LILAC_TXT, font=HEAD_FONT, bold=True, margin="0cm")
    txt(s12, 18.1, 4.95, 13.6, 5.2,
        "• Sunday Replay: −39% Wait (4.21 → 2.57 min)\n"
        "• 1.3× Surge: −91% Backlog (324 → 30 ppl)\n"
        "• Replay Campus: 4.92 s avg, 1.91% > 30s\n"
        "• Zero New Hardware Cost",
        size=16.5, color=WHITE, bold=True, margin="0cm", line_spacing="1.2x")

    # Right bottom: Honest Limitations + Q&A
    box(s12, 17.5, 10.8, 14.77, 6.8, fill=WHITE, line=BORDER)
    box(s12, 17.5, 10.8, 0.18, 6.8, fill=RUST)
    txt(s12, 18.1, 11.08, 13.7, 0.9, "Limitations & Next Steps", size=19, color=RUST, bold=True, margin="0cm")
    txt(s12, 18.1, 12.02, 13.7, 3.85,
        "• Same-day fit (0.55 descriptive; late pass gap).\n"
        "• Sat. campus & 10% reroute are assumptions.\n"
        "• Next: Out-of-sample check & 40/15 pilot.",
        size=15.5, color=INK, margin="0cm", line_spacing="1.15x")
    txt(s12, 18.1, 16.05, 13.7, 1.2, "Thank You!  Questions & Live Demo Q&A",
        size=16.5, color=PURPLE, font=HEAD_FONT, bold=True, margin="0cm")

    return cmds


def main():
    if PPTX.exists():
        PPTX.unlink()
    subprocess.run(["officecli", "create", str(PPTX)], check=True)
    cmds = build_commands()
    batch_file = ROOT / "_tmp_artwork" / "slides_batch.json"
    batch_file.parent.mkdir(exist_ok=True)
    batch_file.write_text(json.dumps(cmds, ensure_ascii=False, indent=2), encoding="utf-8")

    res = subprocess.run(
        ["officecli", "batch", str(PPTX), "--input", str(batch_file), "--json"],
        capture_output=True, text=True, encoding="utf-8",
    )
    if res.returncode != 0:
        print(res.stdout)
        print(res.stderr, file=sys.stderr)
        raise RuntimeError(f"officecli batch failed with code {res.returncode}")
    summary = json.loads(res.stdout)["data"]["summary"]
    print("Batch summary:", summary)
    subprocess.run(["officecli", "save", str(PPTX)], check=True)
    print("Built PPTX:", PPTX)


if __name__ == "__main__":
    main()
