# -*- coding: utf-8 -*-
"""Build the 14-slide English presentation via officecli batch (unified West Gate editorial theme)."""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PPTX = ROOT / "slides" / "WestGate_Simulation_Optimization_EN.pptx"
ASSETS = ROOT / "slides" / "assets"
FIGS = ROOT / "report" / "figures"

TOTAL_SLIDES = 14

# Palette unified with West Gate animation
PAPER = "FCFCF9"
WHITE = "FFFFFF"
PURPLE = "56217C"
PURPLE_DK = "3E165B"
LILAC_BG = "F3E8FD"
LILAC_BD = "D3C6DB"
LILAC_TXT = "DFC3F4"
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
        txt(sl, 1.6, 0.42, 22.0, 0.62, eyebrow, size=11, color=PURPLE, bold=True, margin="0cm")
        txt(sl, 1.6, 1.00, 30.8, 1.65, title, size=33, color=INK, font=HEAD_FONT, bold=True, margin="0cm")
        box(sl, 1.6, 2.78, 2.8, 0.09, fill=PURPLE)
        box(sl, 1.6, 18.02, 30.67, 0.03, fill=BORDER)
        txt(sl, 1.6, 18.14, 22.0, 0.62, "Tsinghua West Gate · Queue Simulation & Optimization",
            size=11, color=MUTED, margin="0cm")
        txt(sl, 28.2, 18.14, 4.07, 0.62, f"{num:02d} / {TOTAL_SLIDES:02d}",
            size=11, color=MUTED, bold=True, align="right", margin="0cm")

    # =========================================================================
    # SLIDE 1: COVER (Editorial Poster Split — NO subtitle)
    # =========================================================================
    s1 = new_slide(PAPER)
    box(s1, 0, 0, 12.2, 19.05, fill=PURPLE)
    txt(s1, 1.3, 1.35, 9.6, 0.85, "TSINGHUA UNIVERSITY", size=13, color=LILAC_TXT, bold=True, margin="0cm")
    box(s1, 1.3, 2.25, 9.6, 0.05, fill=LILAC_TXT)
    # Vertically centered West Gate arch (exact ratio 1.5968 -> 11.0 x 6.89)
    pic(s1, 0.6, 5.85, 11.0, 6.89, ASSETS / "cover_westgate_arch.png")
    box(s1, 1.3, 16.45, 9.6, 0.05, fill=LILAC_TXT)
    txt(s1, 1.3, 16.8, 9.6, 0.85, "West Gate · Weekend Access Study", size=14, color=LILAC_TXT, font=HEAD_FONT, margin="0cm")

    txt(s1, 14.2, 3.6, 18.2, 0.85, "DATA MODELING & SIMULATION ANALYSIS · AUTUMN 2026",
        size=13, color=TEAL, bold=True, margin="0cm")
    txt(s1, 14.2, 5.2, 18.2, 7.2, "Tsinghua West Gate:\nQueue Simulation\n& Optimization",
        size=44, color=INK, font=HEAD_FONT, bold=True, margin="0cm", line_spacing="1.15x")
    box(s1, 14.2, 12.8, 4.2, 0.12, fill=PURPLE)
    txt(s1, 14.2, 13.7, 17.5, 1.1, "DMS Project Group · December 2026",
        size=18, color=MUTED, margin="0cm")

    # =========================================================================
    # SLIDE 2: STORY & WHY SIMULATION? (Hero Contrast Metrics)
    # =========================================================================
    s2 = new_slide()
    header(s2, "01 · MOTIVATION & PROBLEM FRAMING", "Weekend Contrast & Why Simulation", 2)

    # Left top: Tourist Sidewalk Bottleneck with big hero stat block
    box(s2, 1.6, 3.35, 14.7, 5.75, fill=WHITE, line=BORDER)
    box(s2, 1.6, 3.35, 14.7, 0.14, fill=TEAL)
    box(s2, 1.95, 3.82, 4.85, 4.92, fill=TEAL_BG)
    txt(s2, 2.05, 4.15, 4.65, 1.85, "266", size=40, color=TEAL, font=HEAD_FONT, bold=True, align="center", margin="0cm")
    txt(s2, 2.05, 6.08, 4.65, 2.35, "initial backlog\n~19 min peak wait",
        size=13.5, color=INK, bold=True, align="center", margin="0cm", line_spacing="1.18x")
    txt(s2, 7.15, 3.82, 8.85, 0.88, "Tourist Bottleneck", size=18.5, color=TEAL, bold=True, margin="0cm")
    txt(s2, 7.15, 4.78, 8.85, 4.05,
        "Every weekend leaving campus for part-time work: 260+ tourists packed along the sidewalk waiting for two saturated ID gates.",
        size=15, color=INK, margin="0cm", line_spacing="1.15x")

    # Left bottom: Idle Campus Lanes with big hero stat block
    box(s2, 1.6, 9.45, 14.7, 5.55, fill=WHITE, line=BORDER)
    box(s2, 1.6, 9.45, 14.7, 0.14, fill=RUST)
    box(s2, 1.95, 9.92, 4.85, 4.72, fill=RUST_BG)
    txt(s2, 2.05, 10.22, 4.65, 1.85, "3.5 s", size=40, color=RUST, font=HEAD_FONT, bold=True, align="center", margin="0cm")
    txt(s2, 2.05, 12.12, 4.65, 2.25, "avg. campus wait\n23% Lane 2 util.",
        size=13.5, color=INK, bold=True, align="center", margin="0cm", line_spacing="1.18x")
    txt(s2, 7.15, 9.92, 8.85, 0.88, "Idle Campus Lanes", size=18.5, color=RUST, bold=True, margin="0cm")
    txt(s2, 7.15, 10.88, 8.85, 3.85,
        "Meters away, students and faculty clear two Campus lanes effortlessly — Lane 2 sits largely idle during peak hours.",
        size=15, color=INK, margin="0cm", line_spacing="1.15x")

    # Right column: Why Simulation card
    box(s2, 16.9, 3.35, 15.37, 11.65, fill=LILAC_BG, line=LILAC_BD)
    box(s2, 16.9, 3.35, 0.2, 11.65, fill=PURPLE)
    txt(s2, 17.6, 3.78, 14.2, 1.1, "Why Analytical Formulas Fail", size=21, color=PURPLE, font=HEAD_FONT, bold=True, margin="0cm")
    txt(s2, 17.6, 5.05, 14.2, 9.6,
        "Standard M/M/c formulas break on five coupled features:\n"
        "• 266-person initial backlog + bursty group arrivals\n"
        "• Hysteresis sharing switch (Open ≥ 40 / Close ≤ 15)\n"
        "• Strict non-preemptive campus priority on Lane 2\n"
        "• Failed scans (Wide gate) & denied-visitor rerouting\n"
        "• Non-stationary peak queue dissipation",
        size=16.5, color=INK, margin="0cm", line_spacing="1.18x")

    # Bottom thesis bar
    txt(s2, 1.6, 15.42, 30.67, 2.1,
        "Goal: Relieve tourist queues with zero new hardware while keeping campus access fast (≤ 5 s avg, ≤ 2% over 30 s).",
        size=17.5, color=WHITE, bold=True, align="center", valign="middle", fill=PURPLE, margin="0.15cm")

    # =========================================================================
    # SLIDE 3: AI-BUILT FIELD TIMER & DATA COLLECTION
    # =========================================================================
    s3 = new_slide()
    header(s3, "02 · FIELD DATA COLLECTION", "AI-Built 3-Role Field Survey Tool", 3)

    # Left: 3-phone showcase (exact ratio 1.529 -> w=19.2, h=12.56)
    box(s3, 1.5, 3.35, 19.4, 12.76, fill=WHITE, line=BORDER)
    pic(s3, 1.6, 3.45, 19.2, 12.56, FIGS / "field_timer_tool.png")
    txt(s3, 1.6, 16.25, 19.2, 1.50,
        "Custom AI-built mobile web tool: 3 observers log synchronized millisecond CSV records simultaneously.",
        size=13, color=MUTED, margin="0cm", line_spacing="1.12x")

    # Right top: 3 Simultaneous Roles
    box(s3, 21.45, 3.35, 10.82, 5.65, fill=TEAL_BG, line=BORDER)
    txt(s3, 21.9, 3.60, 9.95, 0.85, "3 Synchronized Tabs", size=19, color=TEAL, bold=True, margin="0cm")
    txt(s3, 21.9, 4.52, 9.95, 4.35,
        "• Tab 1: 3 visitor gates & splits\n"
        "• Tab 2: Arrivals, queues & waits\n"
        "• Tab 3: Campus lanes & photo flow\n"
        "• One-tap millisecond CSV export",
        size=15.5, color=INK, margin="0cm", line_spacing="1.15x")

    # Right bottom: Sunday Peak Dataset as crisp 2x2 KPI Grid
    box(s3, 21.45, 9.32, 10.82, 8.32, fill=WHITE, line=BORDER)
    box(s3, 21.45, 9.32, 10.82, 0.14, fill=PURPLE)
    txt(s3, 21.9, 9.60, 9.95, 0.82, "Sunday Peak (13:02–14:30)", size=16.5, color=PURPLE, bold=True, margin="0cm")

    mini_stats = [
        (21.85, 10.55, "1,386", "visitors (831 batches)", PURPLE),
        (27.05, 10.55, "266", "initial backlog", RUST),
        (21.85, 13.52, "18 / 14", "queue & wait tracks", TEAL),
        (27.05, 13.52, "516", "split counts (7 wins)", SLATE),
    ]
    for mx, my, mval, mlbl, mcol in mini_stats:
        box(s3, mx, my, 4.85, 2.72, fill=PAPER, line=BORDER)
        txt(s3, mx + 0.15, my + 0.18, 4.55, 1.25, mval, size=24, color=mcol, font=HEAD_FONT, bold=True, align="center", margin="0cm")
        txt(s3, mx + 0.15, my + 1.48, 4.55, 1.12, mlbl, size=11, color=MUTED, bold=True, align="center", margin="0cm", line_spacing="1.1x")

    txt(s3, 21.9, 16.42, 9.95, 1.12, "+ Sat. campus (575 batches, 117 scans) & photo flow",
        size=11, color=MUTED, italic=True, margin="0cm", line_spacing="1.12x")

    # =========================================================================
    # SLIDE 4: INPUT MODELING & ARENA INPUT ANALYZER
    # =========================================================================
    s4 = new_slide()
    header(s4, "03 · INPUT MODELING", "Input Modeling & Arena Input Analyzer", 4)

    # Left: Refined Native Input Analyzer screenshot (exact ratio 0.879 -> w=10.64, h=12.10)
    txt(s4, 1.6, 3.22, 10.8, 0.78, "Arena Input Analyzer Cross-Check (n = 117)",
        size=13, color=PURPLE, bold=True, margin="0cm")
    box(s4, 1.55, 4.02, 10.74, 12.20, fill=WHITE, line=BORDER)
    pic(s4, 1.6, 4.07, 10.64, 12.10, FIGS / "arena_input_analyzer.png")
    txt(s4, 1.6, 16.32, 10.8, 1.42,
        "1 + LOGN(5.6, 4.7) (6.60 s) · SqErr 0.0021\nChi-Sq p > 0.75 · K-S p > 0.15 (same family)",
        size=11.5, color=MUTED, bold=True, margin="0cm", line_spacing="1.12x")

    # Right top: 3 core fitted distributions (exact ratio 3.013 -> w=19.1, h=6.34)
    txt(s4, 13.05, 3.22, 19.2, 0.78, "Model Inputs · Python MLE Fit (All K-S p > 0.35)",
        size=14, color=TEAL, bold=True, margin="0cm")
    box(s4, 13.0, 4.02, 19.27, 6.44, fill=WHITE, line=BORDER)
    pic(s4, 13.08, 4.07, 19.1, 6.34, ASSETS / "en_input_fits.png")

    # Right bottom: Scope & Data Categories
    box(s4, 13.0, 10.75, 19.27, 6.95, fill=WHITE, line=BORDER)
    box(s4, 13.0, 10.75, 0.18, 6.95, fill=TEAL)
    txt(s4, 13.6, 11.00, 18.2, 0.95, "Model Parameters, Scope & Data", size=19.5, color=INK, bold=True, margin="0cm")
    txt(s4, 13.6, 11.98, 18.2, 5.55,
        "• Model Uses Python MLE: Campus mean 6.71 s vs. Input Analyzer 6.60 s (same Shifted Lognormal family).\n"
        "• Operational Rules: 5 gates (3 visitor + 2 campus), 7/194 fail-to-Wide, 10% denied reroute.\n"
        "• Scope Boundary: North exit excluded; photo plaza isolated on Stream 9 (zero KPI impact).",
        size=15.5, color=INK, margin="0cm", line_spacing="1.14x")

    # =========================================================================
    # SLIDE 5: KEY KPIS, ARCHITECTURE & SAME-DAY CALIBRATION
    # =========================================================================
    s5 = new_slide()
    header(s5, "04 · MODEL CORE & CALIBRATION", "Key KPIs, Architecture & Same-Day Fit", 5)

    # Top sleek horizontal KPI strip (compact h=2.35 -> more room for validation chart!)
    kpis = [
        (1.6, TEAL, "KPI 1 · PRIMARY OBJECTIVE", "Visitor Wait (min)", "S0: 4.21 min (18.5 m early)"),
        (12.0, RUST, "KPI 2 · CAMPUS GUARD", "Campus Wait ≤ 5.0 s", "S0 baseline: 3.54 s"),
        (22.4, PURPLE, "KPI 3 · TAIL-RISK GUARD", "Campus > 30s ≤ 2.0%", "S0 baseline: 0.95%"),
    ]
    for kx, kcol, ktag, ktitle, ksub in kpis:
        box(s5, kx, 3.22, 9.87, 2.42, fill=WHITE, line=BORDER)
        box(s5, kx, 3.22, 0.16, 2.42, fill=kcol)
        txt(s5, kx + 0.38, 3.34, 9.2, 0.55, ktag, size=10.5, color=kcol, bold=True, margin="0cm")
        txt(s5, kx + 0.38, 3.92, 9.2, 0.85, ktitle, size=18.5, color=INK, bold=True, margin="0cm")
        txt(s5, kx + 0.38, 4.82, 9.2, 0.65, ksub, size=13, color=MUTED, margin="0cm")

    # Bottom left: Bigger Validation chart (ratio 2.6695 -> w=20.6, h=7.72)
    box(s5, 1.6, 5.95, 20.8, 7.90, fill=WHITE, line=BORDER)
    pic(s5, 1.7, 6.04, 20.6, 7.72, ASSETS / "en_validation.png")

    # Compact 2-pill architecture strip underneath chart
    box(s5, 1.6, 14.15, 10.2, 3.45, fill=TEAL_BG, line=BORDER)
    txt(s5, 1.95, 14.35, 9.5, 0.72, "Student Edition Architecture", size=14.5, color=TEAL, bold=True, margin="0cm")
    txt(s5, 1.95, 15.12, 9.5, 2.3,
        "3 submodels + 3,500-slot FIFO array keep live entities < 150 even at 346-ppl surge.",
        size=13.5, color=INK, margin="0cm", line_spacing="1.15x")

    box(s5, 12.2, 14.15, 10.2, 3.45, fill=WHITE, line=BORDER)
    txt(s5, 12.55, 14.35, 9.5, 0.72, "Batch vs. Demo Integrity", size=14.5, color=SLATE, bold=True, margin="0cm")
    txt(s5, 12.55, 15.12, 9.5, 2.3,
        "30-rep batches disable animation for speed; live Demo builds match Rep 1 bit-for-bit.",
        size=13.5, color=INK, margin="0cm", line_spacing="1.15x")

    # Bottom right: Verify vs Same-Day Fit
    box(s5, 22.85, 5.95, 9.42, 11.65, fill=LILAC_BG, line=LILAC_BD)
    box(s5, 22.85, 5.95, 9.42, 0.14, fill=PURPLE)
    txt(s5, 23.28, 6.32, 8.6, 0.95, "Verify vs. Calibrate", size=19, color=PURPLE, font=HEAD_FONT, bold=True, margin="0cm")
    txt(s5, 23.28, 7.42, 8.6, 9.9,
        "• Verify: 100% flow balance (480 reps); streams 8/9/10 isolated.\n\n"
        "• Same-Day Fit: 16 queues (MAE 9.81) & 12 waits (11.5 s) via piecewise pace.\n\n"
        "• Candid Gaps: 13:17 (209 vs 262), late pass (267 vs ~379); 0.55 is descriptive.",
        size=14.5, color=INK, margin="0cm", line_spacing="1.14x")

    # =========================================================================
    # SLIDE 6: LIVE ARENA DEMO 1 — CURRENT SYSTEM (S0 BASELINE)
    # =========================================================================
    s6 = new_slide()
    header(s6, "05 · LIVE DEMO (BASELINE)", "Live Demo 1: Current Baseline (S0)", 6)

    # Left: S0 map keyframe backup (ratio 1.6869 -> w=19.6, h=11.62)
    box(s6, 1.55, 3.35, 19.7, 11.72, fill=WHITE, line=BORDER)
    pic(s6, 1.6, 3.4, 19.6, 11.62, FIGS / "arena_S0_map.png")
    txt(s6, 1.6, 15.35, 19.6, 2.25,
        "S0 Keyframe (13:06:14): 250 visitors queued on sidewalk; Middle & Right gates busy while Campus lanes stay clear.",
        size=15, color=MUTED, margin="0cm", line_spacing="1.16x")

    # Right: Live Demo cues with clean numbered badges
    txt(s6, 21.8, 3.35, 10.47, 1.85, "LIVE ARENA DEMO\nWestGate_S0_Baseline.doe",
        size=16, color=WHITE, bold=True, align="center", valign="middle", fill=SLATE, margin="0.1cm")

    box(s6, 21.8, 5.5, 10.47, 9.5, fill=WHITE, line=BORDER)
    txt(s6, 22.25, 5.8, 9.6, 0.95, "Pause Checkpoints", size=19, color=SLATE, bold=True, margin="0cm")

    cues_s6 = [
        (7.00, "1", "Key [1] 2D Stage", "250+ backlog vs. idle Lane 2."),
        (9.65, "2", "Key [5] Gate Zoom", "Side-gate denial & 10% reroute."),
        (12.30, "3", "Key [2] Dashboard", "4.21 min vs. 3.54 s baseline."),
    ]
    for cy, cnum, ctitle, cdesc in cues_s6:
        txt(s6, 22.25, cy, 0.95, 0.95, cnum, size=14, color=WHITE, bold=True, align="center", valign="middle", fill=SLATE, margin="0cm")
        txt(s6, 23.45, cy - 0.05, 8.4, 0.72, ctitle, size=15.5, color=INK, bold=True, margin="0cm")
        txt(s6, 23.45, cy + 0.68, 8.4, 1.55, cdesc, size=13.5, color=MUTED, margin="0cm", line_spacing="1.12x")

    txt(s6, 21.8, 15.32, 10.47, 2.28,
        "DMS-13: Animation aids intuition; decisions rest on 30-rep statistics.",
        size=13.5, color=MUTED, italic=True, valign="middle", fill=TEAL_BG, line=BORDER, margin="0.18cm")

    # =========================================================================
    # SLIDE 7: MULTI-STRATEGY IMPROVEMENT DESIGN (S1-S4)
    # =========================================================================
    s7 = new_slide()
    header(s7, "06 · IMPROVEMENT DESIGN", "Multi-Strategy Improvement Design", 7)

    levers = [
        (1.6, SLATE_LT, "S1", "ID Reminder",
         "App pop-up & brief queue audio cue get IDs ready before the scanner.",
         "Model: −10% normal scan time\nSensitivity: 5% & 15%"),
        (12.0, "7E57A6", "S2", "Lane Guidance",
         "Ground arrows & staff cueing eliminate Middle-lane crowd bias.",
         "Model: Strict shortest-lane rule\n(50/50 split on ties)"),
        (22.4, RUST, "S3", "Dynamic Sharing",
         "Temporarily borrow Campus Lane 2 during heavy visitor surges.",
         "Model: Open ≥ 40 / Close ≤ 15\nStrict non-preemptive priority"),
    ]
    for lx, lcol, lcode, ltitle, ldesc, lmod in levers:
        box(s7, lx, 3.35, 9.87, 7.65, fill=WHITE, line=BORDER)
        box(s7, lx, 3.35, 9.87, 0.16, fill=lcol)
        txt(s7, lx + 0.45, 3.82, 1.35, 0.95, lcode, size=15, color=WHITE, bold=True, align="center", valign="middle", fill=lcol, margin="0cm")
        txt(s7, lx + 2.02, 3.84, 7.4, 0.95, ltitle, size=20, color=INK, bold=True, valign="middle", margin="0cm")
        txt(s7, lx + 0.45, 5.10, 9.0, 2.85, ldesc, size=16.5, color=INK, margin="0cm", line_spacing="1.18x")
        box(s7, lx + 0.45, 8.05, 9.0, 2.65, fill=PAPER, line=BORDER)
        txt(s7, lx + 0.65, 8.22, 8.6, 2.38, lmod, size=13.5, color=MUTED, bold=True, margin="0cm", line_spacing="1.15x")

    # Bottom structured 3-column constrained formulation banner
    box(s7, 1.6, 11.50, 30.67, 6.10, fill=LILAC_BG, line=LILAC_BD)
    box(s7, 1.6, 11.50, 0.24, 6.10, fill=PURPLE)
    txt(s7, 2.30, 11.82, 29.4, 1.0, "S4 Combined (S1 + S2 + S3) · Constrained Formulation",
        size=20.5, color=PURPLE, font=HEAD_FONT, bold=True, margin="0cm")

    fcols = [
        (2.30, 9.1, "OBJECTIVE", "Minimize Avg. Visitor\nSidewalk Wait (min)", PURPLE),
        (11.95, 9.8, "CAMPUS CONSTRAINTS", "Avg. Campus Wait ≤ 5.0 s\nAND  Campus > 30s ≤ 2.0%", RUST),
        (22.30, 9.4, "EVALUATION DESIGN", "Stepwise S0–S4 ablation +\n6-pair sweep (30 reps each)", TEAL),
    ]
    for fx, fw, ftag, ftxt, fcol in fcols:
        box(s7, fx, 13.05, fw, 4.15, fill=WHITE, line=LILAC_BD)
        txt(s7, fx + 0.35, 13.30, fw - 0.7, 0.65, ftag, size=11.5, color=fcol, bold=True, margin="0cm")
        txt(s7, fx + 0.35, 14.08, fw - 0.7, 2.85, ftxt, size=15.5, color=INK, bold=True, margin="0cm", line_spacing="1.22x")

    # =========================================================================
    # SLIDE 8: S0-S4 ABLATION & ARENA OUTPUT ANALYZER
    # =========================================================================
    s8 = new_slide()
    header(s8, "07 · MULTI-SCENARIO EVALUATION", "S0–S4 Ablation & Output Analyzer", 8)

    # Left top: Enlarged S0-S4 comparison chart (ratio 2.6067 -> w=18.74, h=7.19)
    box(s8, 1.55, 3.30, 18.88, 7.31, fill=WHITE, line=BORDER)
    pic(s8, 1.62, 3.36, 18.74, 7.19, ASSETS / "en_s0_s4_comparison.png")

    # Left bottom: Marginal contribution takeaways
    box(s8, 1.55, 10.90, 18.88, 6.72, fill=WHITE, line=BORDER)
    box(s8, 1.55, 10.90, 0.18, 6.72, fill=PURPLE)
    txt(s8, 2.08, 11.12, 18.0, 0.90, "Marginal Contributions (30 Reps · Sunday Replay)", size=17.5, color=PURPLE, bold=True, margin="0cm")
    txt(s8, 2.08, 12.05, 18.0, 5.4,
        "• S2 Guidance (−0.04 m): both ID lanes already ~88% full.\n"
        "• S1 Reminder (−0.44 m): −10.5% wait with zero campus cost.\n"
        "• S3 Sharing (−1.27 m): biggest single lever; campus at 5.07 s.\n"
        "• S4 Combined (−1.64 m, −39%): early 18.5→11.3 m; campus 4.92 s ✓",
        size=14.8, color=INK, margin="0cm", line_spacing="1.15x")

    # Right top: Output Analyzer Paired-t screenshot (ratio 2.164 -> w=11.16, h=5.16)
    txt(s8, 20.95, 3.22, 11.32, 0.72, "Output Analyzer · Paired-t (95% CI)",
        size=13.5, color=PURPLE, bold=True, margin="0cm")
    box(s8, 20.92, 3.98, 11.35, 5.30, fill=WHITE, line=BORDER)
    pic(s8, 21.01, 4.05, 11.16, 5.16, FIGS / "arena_output_analyzer.png")

    # Right bottom: High-impact Purple Hero Paired-t Stat Card
    box(s8, 20.92, 9.60, 11.35, 8.02, fill=PURPLE)
    txt(s8, 21.25, 9.95, 10.7, 0.68, "PAIRED-T PROOF · 30 REPS (α = 0.05)",
        size=11, color=LILAC_TXT, bold=True, align="center", margin="0cm")
    txt(s8, 21.25, 10.80, 10.7, 2.10, "−1.64 min",
        size=40, color=WHITE, font=HEAD_FONT, bold=True, align="center", margin="0cm")
    txt(s8, 21.25, 12.92, 10.7, 1.65, "95% CI: ± 0.06 min\nREJECT H0 (t = 54.05)",
        size=13.8, color=LILAC_TXT, bold=True, align="center", margin="0cm", line_spacing="1.14x")
    box(s8, 22.6, 14.78, 8.0, 0.04, fill=LILAC_TXT)
    txt(s8, 21.25, 15.05, 10.7, 2.35, "Campus Trade-off: +1.38 s\n4.92 s avg · 1.91% > 30s ✓",
        size=14.5, color=WHITE, bold=True, align="center", margin="0cm", line_spacing="1.20x")

    # =========================================================================
    # SLIDE 9: THRESHOLD SENSITIVITY & PRACTICAL SELECTION (Full-Width Flush!)
    # =========================================================================
    s9 = new_slide()
    header(s9, "08 · THRESHOLD SENSITIVITY", "Threshold Sensitivity & Practical Selection", 9)

    # Top full-width chart flush with 3 cards (ratio 3.0361 -> w=30.51, h=10.05)
    box(s9, 1.60, 3.22, 30.67, 10.19, fill=WHITE, line=BORDER)
    pic(s9, 1.68, 3.29, 30.51, 10.05, FIGS / "fig7_threshold_optimization.png")

    # Bottom 3 crisp decision cards (y=13.72, h=3.92)
    cards9 = [
        (1.6, SLATE, "1. PAN-Style Control Sweep",
         "6 Open/Close pairs × 30 reps via Arena COM; visitor wait is statistically flat (2.55–2.57 m)."),
        (12.0, TEAL, "2. Flat Plateau = Robustness",
         "(30,15)–(60,25) have overlapping CIs (4.92–4.96 ± 0.26 s): insensitive to visual counting error."),
        (22.4, PURPLE, "3. Practical Point: (40, 15)",
         "Chosen operationally over (20,10) (5.16 s): lowest point avg (4.92 s) + 25-ppl anti-flip buffer."),
    ]
    for cx, ccol, ctitle, cbody in cards9:
        box(s9, cx, 13.72, 9.87, 3.92, fill=WHITE, line=BORDER)
        box(s9, cx, 13.72, 9.87, 0.13, fill=ccol)
        txt(s9, cx + 0.35, 13.98, 9.2, 0.85, ctitle, size=16, color=ccol, bold=True, margin="0cm")
        txt(s9, cx + 0.35, 14.90, 9.2, 2.55, cbody, size=14, color=INK, margin="0cm", line_spacing="1.15x")

    # =========================================================================
    # SLIDE 10: LIVE ARENA DEMO 2 — S4 SHARING IN ACTION (30% Larger Visuals!)
    # =========================================================================
    s10 = new_slide()
    header(s10, "09 · LIVE DEMO (OPTIMIZED)", "Live Demo 2: S4 Sharing in Action", 10)

    # Left top: Large S4 Sharing ON map (ratio 1.6869 -> w=14.50, h=8.60)
    txt(s10, 1.60, 3.16, 14.66, 0.65, "Sharing ON (Q ≥ 40): Orange Lamp & Purple Path",
        size=12.5, color=RUST, bold=True, margin="0cm")
    box(s10, 1.58, 3.84, 14.66, 8.72, fill=WHITE, line=BORDER)
    pic(s10, 1.66, 3.90, 14.50, 8.60, FIGS / "arena_S4_map.png")

    # Left bottom: Auto-Close map inset (w=8.45, h=5.01) + 30-Rep Final card
    txt(s10, 1.60, 12.76, 8.55, 0.58, "Auto-Close (Q ≤ 15): Gray Lamp",
        size=11.5, color=MUTED, bold=True, margin="0cm")
    box(s10, 1.58, 13.36, 8.57, 4.30, fill=WHITE, line=BORDER)
    # exact ratio 1.6869 inside h=4.18 -> w=7.05 centered inside 8.57
    pic(s10, 2.34, 13.42, 7.05, 4.18, FIGS / "arena_S4_closed.png")

    box(s10, 10.42, 12.82, 5.82, 4.84, fill=LILAC_BG, line=LILAC_BD)
    box(s10, 10.42, 12.82, 5.82, 0.12, fill=PURPLE)
    txt(s10, 10.68, 13.06, 5.30, 0.68, "30-Rep Final (S4)", size=13.5, color=PURPLE, bold=True, margin="0cm")
    txt(s10, 10.68, 13.78, 5.30, 3.75,
        "Visitor: 2.57 m (−39%)\n"
        "Campus: 4.92 s\n"
        "> 30s: 1.91%\n"
        "Active: 27.0%",
        size=13.2, color=INK, bold=True, margin="0cm", line_spacing="1.16x")

    # Right column: Live Demo badge + Larger Dashboard + Walkthrough
    txt(s10, 16.80, 3.22, 15.47, 1.25, "LIVE ARENA DEMO · WestGate_S4_Combined.doe (40 / 15)",
        size=14.5, color=WHITE, bold=True, align="center", valign="middle", fill=PURPLE, margin="0.1cm")

    # Dashboard preview (ratio 1.6869 -> w=14.20, h=8.42)
    box(s10, 16.80, 4.68, 15.47, 8.62, fill=WHITE, line=BORDER)
    pic(s10, 17.43, 4.78, 14.20, 8.42, FIGS / "arena_S4_dashboard.png")

    # Bottom right walkthrough
    box(s10, 16.80, 13.55, 15.47, 4.11, fill=WHITE, line=BORDER)
    box(s10, 16.80, 13.55, 0.18, 4.11, fill=PURPLE)
    txt(s10, 17.30, 13.74, 14.7, 0.78, "Live Demo Walkthrough Points", size=16.5, color=PURPLE, bold=True, margin="0cm")
    txt(s10, 17.30, 14.42, 14.7, 3.20,
        "1. Peak (Q ≥ 40): Orange lamp ON; visitors branch to Shared gate.\n"
        "2. Close (Q ≤ 15): Lamp gray — Lane 2 returns to campus.\n"
        "3. Key [2] Dashboard: Faster dissipation & all three live KPIs.",
        size=12.0, color=INK, margin="0cm", line_spacing="1.12x")

    # =========================================================================
    # SLIDE 11: ROBUSTNESS & 1.3x SURGE STRESS TEST (Full-Width Flush!)
    # =========================================================================
    s11 = new_slide()
    header(s11, "10 · ROBUSTNESS & STRESS TEST", "Robustness & 1.3× Surge Stress Test", 11)

    # Top full-width chart flush with 3 cards (ratio 3.1111 -> w=30.51, h=9.81)
    box(s11, 1.60, 3.22, 30.67, 9.95, fill=WHITE, line=BORDER)
    pic(s11, 1.68, 3.29, 30.51, 9.81, ASSETS / "en_stress_robustness.png")

    # Bottom 3 summary cards (y=13.50, h=4.14)
    cards11 = [
        (1.6, PURPLE, "1.3× Surge Resilience",
         "S0 stalls with 323.7 stuck at 14:30 (12.44 m wait). S4 cuts backlog 91% (29.5 left, 3.80 m wait)."),
        (12.0, TEAL, "Model Invariance",
         "Stochastic 5-min (−39%) & flat service (1.42→0.77 m, −46%) keep the same policy ranking."),
        (22.4, RUST, "30% Reroute Check",
         "Even if 30% of denied visitors join campus lanes, S4 adds just +0.38 s to campus wait (5.30 s)."),
    ]
    for cx, ccol, ctitle, cbody in cards11:
        box(s11, cx, 13.50, 9.87, 4.14, fill=WHITE, line=BORDER)
        box(s11, cx, 13.50, 9.87, 0.13, fill=ccol)
        txt(s11, cx + 0.35, 13.78, 9.2, 0.85, ctitle, size=16, color=ccol, bold=True, margin="0cm")
        txt(s11, cx + 0.35, 14.70, 9.2, 2.75, cbody, size=14, color=INK, margin="0cm", line_spacing="1.15x")

    # =========================================================================
    # SLIDE 12: ZERO-HARDWARE ROLLOUT & CORE IMPACT (Dedicated Impact Slide)
    # =========================================================================
    s12 = new_slide()
    header(s12, "11 · IMPLEMENTATION & IMPACT", "Zero-Hardware Rollout & Core Impact", 12)

    # Top 4-tile Hero Impact Strip (y=3.25..6.85)
    hero12 = [
        (1.60, PURPLE, WHITE, LILAC_TXT, "−39%", "Sunday Replay Wait", "4.21 → 2.57 min (p < 0.0001)", True),
        (9.42, TEAL, WHITE, "CFEBE6", "−91%", "1.3× Surge Backlog", "324 → 30 ppl stuck at 14:30", True),
        (17.24, WHITE, RUST, MUTED, "4.92 s", "Replay Campus Wait", "1.91% > 30s · within targets", False),
        (25.06, WHITE, SLATE, MUTED, "¥0", "New Hardware Cost", "Stanchion lines + flip sign", False),
    ]
    for hx, hbg, hfg, hsubc, hnum, htitle, hsub, solid in hero12:
        if solid:
            box(s12, hx, 3.25, 7.21, 3.60, fill=hbg)
        else:
            box(s12, hx, 3.25, 7.21, 3.60, fill=WHITE, line=BORDER)
            box(s12, hx, 3.25, 7.21, 0.14, fill=hfg)
        txt(s12, hx + 0.25, 3.55, 6.71, 1.55, hnum, size=34, color=hfg, font=HEAD_FONT, bold=True, align="center", margin="0cm")
        txt(s12, hx + 0.25, 5.15, 6.71, 0.72, htitle, size=13.5, color=WHITE if solid else INK, bold=True, align="center", margin="0cm")
        txt(s12, hx + 0.25, 5.90, 6.71, 0.75, hsub, size=11.5, color=hsubc, align="center", margin="0cm")

    # Bottom left: Phase 1 Zero-Hardware Rollout (3 structured horizontal rows)
    box(s12, 1.60, 7.28, 19.65, 10.35, fill=WHITE, line=BORDER)
    box(s12, 1.60, 7.28, 19.65, 0.16, fill=TEAL)
    txt(s12, 2.10, 7.68, 18.6, 0.95, "Phase 1 · Immediate Zero-Hardware Rollout", size=19, color=TEAL, font=HEAD_FONT, bold=True, margin="0cm")

    steps12 = [
        (8.92, "1", PURPLE, "Stanchion Markers (40 / 15 Lines)",
         "Mark 40-ppl and 15-ppl sidewalk points; guards flip the 'Shared (Campus Priority)' sign by sight — zero sensors."),
        (11.82, "2", TEAL, "Pre-Entry ID Reminder (App + Audio)",
         "Trigger an ID-ready pop-up 30 min before entry plus a 5-second queue-head audio prompt."),
        (14.72, "3", RUST, "Queue-Head Ground Arrows",
         "Split visitors evenly across Middle & Right ID gates to reinforce S1 and S3."),
    ]
    for sy, snum, scol, stitle, sdesc in steps12:
        txt(s12, 2.10, sy + 0.05, 1.05, 1.05, snum, size=16, color=WHITE, bold=True, align="center", valign="middle", fill=scol, margin="0cm")
        txt(s12, 3.45, sy, 17.2, 0.78, stitle, size=16.5, color=INK, bold=True, margin="0cm")
        txt(s12, 3.45, sy + 0.78, 17.2, 1.75, sdesc, size=14.2, color=MUTED, margin="0cm", line_spacing="1.15x")

    # Bottom right: Phase 2 Optional Software Extension (Host + Official booking unification)
    box(s12, 21.85, 7.28, 10.42, 10.35, fill=LILAC_BG, line=LILAC_BD)
    box(s12, 21.85, 7.28, 0.20, 10.35, fill=PURPLE)
    txt(s12, 22.45, 7.62, 9.4, 1.82, "Phase 2 · Optional\nSoftware Extension", size=18, color=PURPLE, font=HEAD_FONT, bold=True, margin="0cm", line_spacing="1.10x")
    txt(s12, 22.45, 9.60, 9.4, 7.80,
        "Unify host-booking & official-booking checks at visitor gates:\n"
        "• Cuts ~26–77 misrouted 2nd-queue trips per peak.\n"
        "• Keeps campus lanes dedicated (< 0.2 s mean impact; cleaner UX).\n"
        "• Decoupled from Phase 1 so S4 pilots immediately.",
        size=13.6, color=INK, margin="0cm", line_spacing="1.22x")

    # =========================================================================
    # SLIDE 13: LIMITATIONS, METHOD BOUNDARIES & NEXT STEPS (Dedicated Slide!)
    # =========================================================================
    s13 = new_slide()
    header(s13, "12 · HONEST BOUNDARIES", "Limitations, Method Boundaries & Next Steps", 13)

    lim_cards = [
        (1.60, 3.40, 14.95, 6.80, RUST, WHITE, BORDER,
         "1. Same-Day Calibration vs. Validation",
         "• Piecewise pace (2.077 / 0.55 / 1.30) fits Sunday snapshots (MAE 9.81), yet 0.55 is descriptive rather than observed scanner speedup.\n"
         "• Remaining gaps: 13:17 (209 vs 262) & late pass counts (267 vs ~379); flat-service check confirms policy ranking."),
        (17.32, 3.40, 14.95, 6.80, SLATE, WHITE, BORDER,
         "2. Cross-Day & Scenario Assumptions",
         "• Campus arrivals/service & photo flow come from Saturday (cross-day gap vs. Sunday visitor sample).\n"
         "• S1 (−10% scan), S0 lane bias (70%/20%), and 10% denied reroute are assumptions — bounded by 5%/15% and 30% tests."),
        (1.60, 10.65, 14.95, 6.95, TEAL, WHITE, BORDER,
         "3. Student Edition Tool Boundary (PAN)",
         "• Controls are PAN-ready, yet standalone Pan.exe / siman.exe hits 19156:BBLORK on our 3-submodel replay .p file.\n"
         "• We ran the identical 6-pair control sweep via Arena COM (DemoLimitsExceeded = False); full Arena adds OptQuest."),
        (17.32, 10.65, 14.95, 6.95, PURPLE, LILAC_BG, LILAC_BD,
         "4. Concrete Next Steps",
         "• Independent Check: Collect a new weekend peak with continuous gate counts across 13:15–13:35.\n"
         "• Field Pilot: Trial the zero-hardware 40/15 flip-sign on one peak to measure realized S1/S3 gains.\n"
         "• Phase-2 Follow-Up: Review cross-system booking unification with Security."),
    ]
    for lx, ly, lw, lh, lcol, lbg, lbd, ltitle, lbody in lim_cards:
        box(s13, lx, ly, lw, lh, fill=lbg, line=lbd)
        box(s13, lx, ly, lw, 0.15, fill=lcol)
        txt(s13, lx + 0.45, ly + 0.36, lw - 0.90, 0.85, ltitle, size=16.5, color=lcol, bold=True, margin="0cm")
        txt(s13, lx + 0.45, ly + 1.28, lw - 0.90, lh - 1.52, lbody, size=13.5, color=INK, margin="0cm", line_spacing="1.16x")

    # =========================================================================
    # SLIDE 14: THANK YOU & LIVE Q&A (Dedicated Editorial Bookend!)
    # =========================================================================
    s14 = new_slide(PAPER)
    box(s14, 0, 0, 12.2, 19.05, fill=PURPLE)
    txt(s14, 1.3, 1.35, 9.6, 0.85, "TSINGHUA UNIVERSITY", size=13, color=LILAC_TXT, bold=True, margin="0cm")
    box(s14, 1.3, 2.25, 9.6, 0.05, fill=LILAC_TXT)
    pic(s14, 0.6, 5.85, 11.0, 6.89, ASSETS / "cover_westgate_arch.png")
    box(s14, 1.3, 16.45, 9.6, 0.05, fill=LILAC_TXT)
    txt(s14, 1.3, 16.8, 9.6, 0.85, "West Gate · Weekend Access Study", size=14, color=LILAC_TXT, font=HEAD_FONT, margin="0cm")

    txt(s14, 14.2, 3.6, 18.0, 0.85, "END OF PRESENTATION · Q&A SESSION",
        size=13, color=TEAL, bold=True, margin="0cm")
    txt(s14, 14.2, 5.15, 18.0, 2.8, "Thank You",
        size=54, color=INK, font=HEAD_FONT, bold=True, margin="0cm")
    txt(s14, 14.2, 8.15, 18.0, 1.3, "Questions & Live Arena Discussion",
        size=24, color=PURPLE, font=HEAD_FONT, bold=True, margin="0cm")
    box(s14, 14.2, 9.95, 4.2, 0.12, fill=PURPLE)

    # Clean live-demo Q&A shortcut panel so judges know any model view can be opened live
    box(s14, 14.2, 10.90, 18.0, 5.00, fill=WHITE, line=BORDER)
    box(s14, 14.2, 10.90, 0.18, 5.00, fill=TEAL)
    txt(s14, 14.75, 11.20, 17.0, 0.82, "Live Arena Models Ready for Q&A",
        size=16.5, color=TEAL, bold=True, margin="0cm")
    txt(s14, 14.75, 12.12, 17.0, 3.55,
        "• Hotkeys: [1] Stage  ·  [2] Dashboard  ·  [4] Flowchart  ·  [5] Gate Zoom\n"
        "• Models: WestGate_S0_Baseline.doe & WestGate_S4_Combined.doe\n"
        "• Stats: 16 Scenarios × 30 Replications · Input & Output Analyzer",
        size=12.8, color=INK, margin="0cm", line_spacing="1.25x")

    txt(s14, 14.2, 16.55, 17.8, 0.80, "DMS Project Group · December 2026",
        size=14.5, color=MUTED, margin="0cm")
    txt(s14, 14.2, 18.12, 13.8, 0.65, "GitHub: https://github.com/feiys22/tsinghua-westgate-dms-sim",
        size=10.5, color=MUTED, margin="0cm")
    txt(s14, 28.2, 18.12, 4.07, 0.65, f"14 / {TOTAL_SLIDES:02d}",
        size=11, color=MUTED, bold=True, align="right", margin="0cm")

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
