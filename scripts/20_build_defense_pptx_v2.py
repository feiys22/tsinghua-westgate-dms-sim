# -*- coding: utf-8 -*-
"""Build the softened, uniform-radius, authentic-screenshot 16-slide defense deck via officecli."""

import json
import subprocess
import sys
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SLIDES_DIR = ROOT / "slides"
ASSETS = SLIDES_DIR / "assets"
FIG = ROOT / "report" / "figures"
PROC = ROOT / "processed_data"
ICONS = ROOT / "arena_model" / "assets" / "icons_png"
OUT_PPTX = SLIDES_DIR / "WestGate_Defense_Ornate_Refined_EN.pptx"
TMP_BATCH = PROC / "_tmp_global" / "defense_pptx_batch.json"
TMP_BATCH.parent.mkdir(parents=True, exist_ok=True)

# Slide canvas: 16:9 widescreen (33.87 x 19.05 cm)
W, H = 33.87, 19.05

# Tsinghua Soft Editorial Palette
C_BG = "F8F6F2"           # Warm ivory paper canvas
C_DARK_BG1 = "321649"     # Deep soft Tsinghua purple (cover/close gradient start)
C_DARK_BG2 = "4C226A"     # Rich soft Tsinghua purple (gradient end)
C_DARK_CARD = "462263"    # Solid velvety purple card on dark slides
C_DARK_PILL = "58307A"    # Solid velvety pill button on dark slides
C_DARK_BDR = "8B64AD"     # Soft lilac border on dark slides
C_DARK_BTN_BDR = "B894D6" # Warm bright lilac border for interactive dark buttons
C_PURPLE = "4B2168"       # Primary Tsinghua purple
C_PURPLE_MID = "6D3F8E"   # Solid medium purple (S1 badge)
C_PURPLE_SOFT = "F3EEF7"  # Soft lavender card fill
C_PURPLE_BDR = "DDD1E8"   # Subtle lavender hairline border
C_TEAL = "1B7A6E"         # Visitor sage-teal
C_TEAL_SOFT = "ECF5F3"    # Soft sage card fill
C_TEAL_BDR = "CBE2DD"     # Subtle teal hairline border
C_RUST = "C46534"         # Campus warm terracotta
C_RUST_SOFT = "FAF1E9"    # Soft warm sand card fill
C_RUST_BDR = "ECD3C0"     # Subtle warm border
C_WHITE = "FFFFFF"        # Clean gallery card fill
C_CARD_BDR = "E5DFEA"     # Whisper-soft card hairline
C_INK = "231D29"          # Warm charcoal main text
C_SUB = "5B5265"          # Warm muted body text
C_MUTED = "8B8196"        # Soft caption / footer text
C_GOLD_LIGHT = "F4DC9A"   # Soft warm champagne accent on dark cover/close
C_LAVENDER_TXT = "E8DDF2" # Soft light text on dark background

FONT_HEAD = "Georgia"
FONT_BODY = "Segoe UI"


def cm(v):
    return f"{v:.3f}cm"


def round_adj(w, h, r_cm=0.28):
    """Return exact OOXML roundRect adjustment producing a uniform physical corner radius (cm)."""
    val = int(round((r_cm / min(w, h)) * 100000))
    val = max(500, min(50000, val))
    return f"adj:val {val}"


def fit_pic(img_path, bx, by, bw, bh):
    """Return exact (x, y, w, h) fitting img_path inside box without cropping or stretching."""
    with Image.open(img_path) as im:
        pw, ph = im.size
    scale = min(bw / pw, bh / ph)
    w, h = pw * scale, ph * scale
    x = bx + (bw - w) / 2.0
    y = by + (bh - h) / 2.0
    return x, y, w, h


class DeckBuilder:
    def __init__(self):
        self.cmds = []
        self.slide_idx = 0
        self.deferred_links = []
        self._link_seq = 0

    def add_slide(self, background=C_BG, hidden=False, name=None):
        self.slide_idx += 1
        props = {"layout": "blank", "background": background}
        if hidden:
            props["hidden"] = "true"
        if name:
            props["name"] = name
        self.cmds.append({"command": "add", "parent": "/", "type": "slide", "props": props})
        return self.slide_idx

    def _s(self, s=None):
        return f"/slide[{s or self.slide_idx}]"

    def shape(self, x, y, w, h, *, text=None, fill="none", line="none",
              preset="rect", adj=None, font=FONT_BODY, size=14, color=C_INK,
              bold=False, italic=False, align="left", valign="top",
              margin="0.03cm", line_spacing=None, opacity=None,
              name=None, link=None, tooltip=None, slide=None):
        props = {
            "x": cm(x), "y": cm(y), "width": cm(w), "height": cm(h),
            "fill": fill, "line": line, "geometry": preset,
        }
        if adj:
            props["adj"] = adj
        if opacity is not None:
            props["opacity"] = str(opacity)
        if name:
            props["name"] = name
        if text is not None:
            props.update({
                "text": text,
                "font": font,
                "size": str(size),
                "color": color,
                "align": align,
                "valign": valign,
            })
            if bold:
                props["bold"] = "true"
            if italic:
                props["italic"] = "true"
            if margin is not None:
                props["margin"] = margin
            if line_spacing:
                props["lineSpacing"] = line_spacing
        if link:
            if link.startswith("slide[") or link in ("previousslide", "lastslide", "firstslide"):
                assert name, "Linked shapes must have a unique name"
                self.deferred_links.append((slide or self.slide_idx, name, link, tooltip))
            else:
                props["link"] = link
                if tooltip:
                    props["tooltip"] = tooltip
        self.cmds.append({"command": "add", "parent": self._s(slide), "type": "shape", "props": props})

    def card(self, x, y, w, h, *, fill=C_WHITE, line=f"{C_CARD_BDR}:0.8",
             r_cm=0.28, name=None):
        self.shape(x, y, w, h, fill=fill, line=line, preset="roundRect",
                   adj=round_adj(w, h, r_cm), name=name)

    def badge(self, x, y, w, h, text, *, fill=C_PURPLE, color=C_WHITE, line="none",
              size=11.5, font=FONT_BODY, r_cm=None, name=None):
        adj = "adj:val 50000" if r_cm is None else round_adj(w, h, r_cm)
        self.shape(x, y, w, h, text=text, fill=fill, line=line, preset="roundRect", adj=adj,
                   font=font, size=size, color=color, bold=True, align="center", valign="middle",
                   margin="0.02cm", name=name)

    def link_badge(self, x, y, w, h, text, target, *, fill=C_PURPLE_SOFT, color=C_PURPLE,
                   line=f"{C_PURPLE_BDR}:0.85", size=10.5, font=FONT_BODY, r_cm=0.22,
                   tooltip=None):
        """Two-layer clean clickable button: styled text pill + transparent full-area link overlay.
        Eliminates harsh electric-blue underlined hyperlink overrides across PowerPoint/WPS/HTML!"""
        adj = "adj:val 50000" if r_cm is None else round_adj(w, h, r_cm)
        self.shape(x, y, w, h, text=text, fill=fill, line=line, preset="roundRect", adj=adj,
                   font=font, size=size, color=color, bold=True, align="center", valign="middle",
                   margin="0.02cm")
        self._link_seq += 1
        nm = f"Hotspot_{self.slide_idx}_{self._link_seq}"
        self.shape(x, y, w, h, text=None, fill="FFFFFF", opacity=0.0, line="none",
                   preset="roundRect", adj=adj, name=nm, link=target,
                   tooltip=tooltip or f"Jump to {text}")

    def pic(self, path, bx, by, bw, bh, alt, *, exact=False, slide=None):
        p = str(Path(path).resolve())
        if exact:
            x, y, w, h = bx, by, bw, bh
        else:
            x, y, w, h = fit_pic(path, bx, by, bw, bh)
        self.cmds.append({
            "command": "add",
            "parent": self._s(slide),
            "type": "picture",
            "props": {
                "src": p, "x": cm(x), "y": cm(y), "width": cm(w), "height": cm(h),
                "alt": alt,
            },
        })

    def notes(self, text, slide=None):
        self.cmds.append({
            "command": "add",
            "parent": self._s(slide),
            "type": "notes",
            "props": {"text": text},
        })

    def add_header(self, badge_text, title, page_label, *,
                   badge_bg=C_PURPLE_SOFT, badge_fg=C_PURPLE,
                   footer_links=None, is_appendix=False, app_code=None):
        """Consistent soft editorial header: aligned pill badge + single-line Georgia title + logo."""
        pill_w = max(5.6, len(badge_text) * 0.225 + 1.2)
        self.badge(1.45, 0.65, pill_w, 0.72, badge_text, fill=badge_bg, color=badge_fg, size=10)

        title_sz = 26 if len(title) > 46 else 28
        self.shape(1.45, 1.46, 25.60, 1.35,
                   text=title, font=FONT_HEAD, size=title_sz,
                   color=C_INK, bold=True, align="left", valign="middle", margin="0.02cm")

        if is_appendix:
            # Aligned at exact same y=0.65cm as top-left APPENDIX pill, matching soft borders, ZERO blue underline!
            self.badge(25.15, 0.65, 1.45, 0.72, app_code, fill=C_PURPLE_SOFT, color=C_PURPLE,
                       line=f"{C_PURPLE_BDR}:0.85", size=10.5)
            self.link_badge(26.85, 0.65, 2.55, 0.72, "← Back", "previousslide",
                            fill=C_WHITE, color=C_PURPLE, line=f"{C_PURPLE_BDR}:0.95",
                            size=10.5, r_cm=None, tooltip="Return to previous slide")
            self.link_badge(29.65, 0.65, 2.75, 0.72, "Q&A Hub", "slide[10]",
                            fill=C_PURPLE_SOFT, color=C_PURPLE, line=f"{C_PURPLE_BDR}:0.95",
                            size=10.5, r_cm=None, tooltip="Return to Slide 10 Q&A hub")
        else:
            self.pic(ASSETS / "tsinghua_logo_purple.png", 27.75, 0.72, 4.65, 1.42,
                     "Tsinghua University logo")

        # Minimal quiet footer
        self.shape(1.45, 18.08, 12.50, 0.72,
                   text="Tsinghua University West Gate · DMS 2026",
                   font=FONT_BODY, size=10, color=C_MUTED, align="left", valign="middle", margin="0.02cm")

        if footer_links:
            cur_x = 30.00
            for lbl, target in reversed(footer_links):
                pw = max(3.7, len(lbl) * 0.21 + 1.0)
                cur_x -= pw + 0.30
                self.link_badge(cur_x, 18.02, pw, 0.74, lbl, target,
                                fill=C_PURPLE_SOFT, color=C_PURPLE, line=f"{C_PURPLE_BDR}:0.8",
                                size=9.5, r_cm=None, tooltip=f"Jump to {lbl}")

        if page_label:
            self.shape(30.30, 18.08, 2.10, 0.72,
                       text=page_label, font=FONT_BODY, size=10, color=C_MUTED,
                       bold=True, align="right", valign="middle", margin="0.02cm")

    def add_table(self, x, y, w, h, headers, rows, col_widths, *,
                  header_bg=C_PURPLE, header_fg=C_WHITE,
                  row_bg1=C_WHITE, row_bg2="F7F4FA",
                  highlight_row=None, highlight_bg=C_PURPLE_SOFT, highlight_fg=C_PURPLE,
                  font_size=11.5, header_size=11.5, col_aligns=None, name="Tbl"):
        nrows = 1 + len(rows)
        ncols = len(headers)
        s = self._s()
        self.cmds.append({
            "command": "add", "parent": s, "type": "table",
            "props": {
                "name": name,
                "rows": str(nrows), "cols": str(ncols),
                "x": cm(x), "y": cm(y), "width": cm(w), "height": cm(h),
                "colWidths": ",".join(cm(cw) for cw in col_widths),
                "style": "none",
                "border.all": "none",
                "border.horizontal": f"0.5pt solid {C_CARD_BDR}",
                "border.bottom": f"1.0pt solid {C_PURPLE_BDR}",
            },
        })
        tpath = f"{s}/table[@name={name}]"
        for c, htxt in enumerate(headers, 1):
            al = (col_aligns[c - 1] if col_aligns else ("left" if c == 1 else "center"))
            self.cmds.append({
                "command": "set", "path": f"{tpath}/tr[1]/tc[{c}]",
                "props": {
                    "text": htxt, "fill": header_bg, "font": FONT_BODY,
                    "size": str(header_size), "bold": "true", "color": header_fg,
                    "align": al, "valign": "center", "padding": "0.10cm",
                },
            })
        for r_idx, rdata in enumerate(rows, 2):
            is_hi = (highlight_row is not None and (r_idx - 2) == highlight_row)
            rbg = highlight_bg if is_hi else (row_bg1 if r_idx % 2 == 0 else row_bg2)
            rfg = highlight_fg if is_hi else C_INK
            for c, val in enumerate(rdata, 1):
                al = (col_aligns[c - 1] if col_aligns else ("left" if c == 1 else "center"))
                props = {
                    "text": str(val), "fill": rbg, "font": FONT_BODY,
                    "size": str(font_size), "color": rfg,
                    "align": al, "valign": "center", "padding": "0.10cm",
                }
                if is_hi or c == 1:
                    props["bold"] = "true"
                self.cmds.append({"command": "set", "path": f"{tpath}/tr[{r_idx}]/tc[{c}]", "props": props})

    def finalize_links(self):
        for s_idx, nm, link, tooltip in self.deferred_links:
            props = {"link": link}
            if tooltip:
                props["tooltip"] = tooltip
            self.cmds.append({
                "command": "set",
                "path": f"/slide[{s_idx}]/shape[@name={nm}]",
                "props": props,
            })


def build_all_slides():
    b = DeckBuilder()

    # =========================================================================
    # SLIDE 1 — COVER
    # =========================================================================
    b.add_slide(background=f"{C_DARK_BG1}-{C_DARK_BG2}-135", name="Cover")
    b.pic(ASSETS / "tsinghua_logo_white.png", 1.85, 1.25, 5.80, 1.76, "Tsinghua University white logo")

    b.badge(1.85, 3.65, 11.90, 0.78, "DATA MODELING & SIMULATION ANALYSIS · AUTUMN 2026",
            fill=C_DARK_PILL, color=C_GOLD_LIGHT, line=f"{C_DARK_BDR}:0.7", size=10)

    b.shape(1.85, 4.75, 17.50, 4.75,
            text="Tsinghua West Gate\nQueue Simulation &\nLane Optimization",
            font=FONT_HEAD, size=34, color=C_WHITE, bold=True,
            align="left", valign="middle", line_spacing="1.12x", margin="0.02cm")

    b.shape(1.85, 9.75, 17.20, 3.05,
            text="Without building any new gate, can we balance visitor lanes and share one quiet campus lane—without slowing campus users?",
            font=FONT_BODY, size=16, color=C_LAVENDER_TXT,
            align="left", valign="top", line_spacing="1.22x", margin="0.02cm")

    pills = [
        ("31 + 26 Scenarios", 4.65),
        ("1,710 Arena Runs", 4.55),
        ("10-Min Talk + 5-Min Q&A", 5.95),
    ]
    px = 1.85
    for txt, pw in pills:
        b.badge(px, 13.05, pw, 0.88, txt, fill=C_DARK_PILL, color=C_WHITE,
                line=f"{C_DARK_BDR}:0.7", size=11)
        px += pw + 0.35

    b.shape(1.85, 14.55, 17.40, 2.55,
            text="Group Presentation (English) · 30 December 2026\nArena 16.20 · Input Analyzer · Output Analyzer · Process Analyzer",
            font=FONT_BODY, size=12, color="D6C6E4",
            align="left", valign="top", line_spacing="1.24x", margin="0.02cm")

    b.card(20.45, 3.05, 11.65, 13.05, fill=C_DARK_CARD, line=f"{C_DARK_BDR}:0.85", r_cm=0.35)
    b.pic(ICONS / "icon_tsinghua_westgate_hd.png", 21.35, 3.80, 9.85, 9.15,
          "Tsinghua University West Gate architectural illustration")
    b.shape(20.85, 13.35, 10.85, 2.25,
            text="Two Live Arena 16.20 Models Ready\nWestGate_Baseline.doe · WestGate_Optimized.doe",
            font=FONT_BODY, size=11, color=C_LAVENDER_TXT,
            align="center", valign="middle", line_spacing="1.22x", margin="0.02cm")

    b.notes(
        "[Speaker A | 0:00–0:20 | ~54 words]\n"
        "【中文提醒】上台前先在后台打开 WestGate_Baseline.doe 和 WestGate_Optimized.doe（均停在视角 1）。全程用全团视角 we / our team。\n\n"
        "Good morning Professor, TA, and everyone.\n"
        "On weekend afternoons at Tsinghua's West Gate, visitors wait in a long line while students and teachers walk right through next door.\n"
        "Our team asked a simple question: without building any new gate, can we balance visitor lanes and share one quiet campus lane without slowing campus users?"
    )

    # =========================================================================
    # SLIDE 2 — 01 · BACKGROUND & CURRENT REALITY
    # =========================================================================
    b.add_slide(name="Background_Reality")
    b.add_header("01 · BACKGROUND & CURRENT REALITY",
                 "One crowded lane sits beside two quiet gates",
                 "02 / 10", footer_links=[("A4 All Policies", "slide[14]")])

    b.card(1.45, 3.05, 19.65, 14.62, fill=C_WHITE, line=f"{C_CARD_BDR}:0.85", r_cm=0.28)
    # Vertically balanced live S0 Arena screenshot above clean caption
    b.pic(FIG / "arena_S0_map.png", 1.78, 3.36, 19.00, 11.45,
          "Live Arena 2D animation of Tsinghua West Gate baseline showing 250 visitors in queue and 5 gates")
    b.shape(1.85, 14.92, 18.85, 2.65,
            text="Arena 2D stage (Key 1): 2 campus lanes left (Fixed, Lane 2) · 3 visitor lanes right (Wide, Middle, Right).\nVisitors join one sidewalk line; wait ends at the front. North photo area runs independently.",
            font=FONT_BODY, size=11.5, color=C_SUB, align="left", valign="middle", line_spacing="1.15x", margin="0.02cm")

    # Right KPI cards: unified x-alignment for all 3 two-line labels (rx + 5.15cm)!
    rx, rw = 21.85, 10.55
    lbl_x = rx + 5.15
    lbl_w = rw - 5.45

    b.card(rx, 3.05, rw, 3.32, fill=C_PURPLE_SOFT, line=f"{C_PURPLE_BDR}:0.75", r_cm=0.28)
    b.shape(rx + 0.42, 3.22, 4.60, 1.65, text="266", font=FONT_HEAD, size=36, color=C_PURPLE, bold=True, align="left", valign="middle", margin="0.02cm")
    b.shape(lbl_x, 3.26, lbl_w, 1.60, text="Waiting at 13:02\nSunday baseline", font=FONT_BODY, size=13.5, color=C_INK, bold=True, align="left", valign="middle", line_spacing="1.15x", margin="0.02cm")
    b.shape(rx + 0.42, 4.96, 9.72, 1.28, text="S0 mean wait: 2.96 min (early peak 10.90 min).", font=FONT_BODY, size=12, color=C_SUB, align="left", valign="middle", margin="0.02cm")

    b.card(rx, 6.68, rw, 3.32, fill=C_RUST_SOFT, line=f"{C_RUST_BDR}:0.75", r_cm=0.28)
    b.shape(rx + 0.42, 6.85, 4.65, 1.65, text="90.6%", font=FONT_HEAD, size=35, color=C_RUST, bold=True, align="left", valign="middle", margin="0.02cm")
    b.shape(lbl_x, 6.89, lbl_w, 1.60, text="Middle gate busy\nvs. 40.4% Right", font=FONT_BODY, size=13.5, color=C_INK, bold=True, align="left", valign="middle", line_spacing="1.15x", margin="0.02cm")
    b.shape(rx + 0.42, 8.59, 9.72, 1.28, text="Visitors crowd Middle while Right sits open.", font=FONT_BODY, size=12, color=C_SUB, align="left", valign="middle", margin="0.02cm")

    b.card(rx, 10.31, rw, 3.32, fill=C_TEAL_SOFT, line=f"{C_TEAL_BDR}:0.75", r_cm=0.28)
    b.shape(rx + 0.42, 10.48, 4.60, 1.65, text="2.17 s", font=FONT_HEAD, size=35, color=C_TEAL, bold=True, align="left", valign="middle", margin="0.02cm")
    b.shape(lbl_x, 10.52, lbl_w, 1.60, text="Campus wait\nLane 2 busy 32.1%", font=FONT_BODY, size=13.5, color=C_INK, bold=True, align="left", valign="middle", line_spacing="1.15x", margin="0.02cm")
    b.shape(rx + 0.42, 12.22, 9.72, 1.28, text="Only 0.59% of campus users wait over 30 s.", font=FONT_BODY, size=12, color=C_SUB, align="left", valign="middle", margin="0.02cm")

    b.card(rx, 13.94, rw, 3.73, fill=C_WHITE, line=f"{C_PURPLE_BDR}:1.0", r_cm=0.28)
    b.shape(rx + 0.42, 14.12, 9.72, 0.56, text="CAMPUS PROTECTION GOALS", font=FONT_BODY, size=10.5, color=C_PURPLE, bold=True, align="left", valign="middle", margin="0.02cm")
    b.shape(rx + 0.42, 14.70, 9.72, 2.86,
            text="• Ideal: mean ≤ 10 s and ≤ 3% over 30 s\n• Limit: mean ≤ 15 s and ≤ 5% over 30 s\n• Goal: shortest wait within campus limits",
            font=FONT_BODY, size=12, color=C_INK, align="left", valign="middle", line_spacing="1.18x", margin="0.02cm")

    b.notes(
        "[Speaker A | 0:20–1:10 | ~108 words]\n"
        "【中文提醒】先指左侧原版 Arena 2D 现场图，交代左 2 师生道、右 3 游客道；再顺着右侧卡片自上而下念清三个数字反差和师生底线。\n\n"
        "Look left at West Gate's five lanes from our Arena model: two campus lanes on the left—Fixed and Lane 2—and three visitor lanes on the right—Wide, Middle, and Right. Visitors join one sidewalk line, and wait ends at the front.\n"
        "On the right is our Sunday baseline: 266 visitors were already waiting after 1 p.m., averaging almost 3 minutes. Middle is over 90% busy, while Right is only 40% busy. Meanwhile, campus users wait just 2.2 seconds, and Lane 2 is busy only a third of the time.\n"
        "Our hard rule: keep campus wait under 10 seconds ideal, and never above 15 seconds."
    )

    # =========================================================================
    # SLIDE 3 — 02 · FIELD DATA & INPUT ANALYZER (Zero-Void Enlarged Input Analyzer!)
    # =========================================================================
    b.add_slide(name="Data_InputAnalyzer")
    b.add_header("02 · FIELD DATA & INPUT ANALYZER",
                 "Arrivals come in waves; scans are right-skewed",
                 "03 / 10", footer_links=[("A1 Input Analyzer", "slide[11]")])

    # Left Top: Authentic mobile timer screenshot + 4 crisp stacked stat pills
    b.card(1.45, 3.05, 15.55, 7.25, fill=C_WHITE, line=f"{C_CARD_BDR}:0.85", r_cm=0.28)
    b.shape(1.80, 3.22, 14.85, 0.58,
            text="3-OBSERVER MOBILE TIMER · 28–29 NOV (MILLISECOND LOGS)",
            font=FONT_BODY, size=10.5, color=C_PURPLE, bold=True, align="left", valign="middle", margin="0.02cm")
    b.pic(FIG / "field_timer_tool.png", 1.80, 3.88, 9.05, 6.15,
          "Three-screen mobile web timer used at West Gate for gate timing, queue tail, and campus entry")

    stat_pills = [
        (C_PURPLE_SOFT, C_PURPLE, "831 groups · 1,386 vis.", "Sunday 13:02–14:30"),
        (C_TEAL_SOFT, C_TEAL, "62% in groups of 2+", "Up to 14 per group"),
        (C_RUST_SOFT, C_RUST, "18 queue logs + 7 win.", "67.8% ok · 15.9% denied"),
        ("F5F3F7", C_SUB, "Sat independent data", "Campus + cross-check"),
    ]
    sy = 3.92
    for bg, col, top_t, sub_t in stat_pills:
        b.card(11.00, sy, 5.70, 1.42, fill=bg, line="none", r_cm=0.20)
        b.shape(11.20, sy + 0.08, 5.30, 0.66, text=top_t, font=FONT_BODY, size=10.5, color=col, bold=True, align="left", valign="middle", margin="0.02cm")
        b.shape(11.20, sy + 0.74, 5.30, 0.60, text=sub_t, font=FONT_BODY, size=9.5, color=C_SUB, align="left", valign="middle", margin="0.02cm")
        sy += 1.54

    # Left Bottom: 5-min arrival wave bar chart
    b.card(1.45, 10.65, 15.55, 7.02, fill=C_WHITE, line=f"{C_CARD_BDR}:0.85", r_cm=0.28)
    b.shape(1.80, 10.82, 14.85, 0.58,
            text="SUNDAY 5-MINUTE ARRIVAL WAVES (EXACT GROUP REPLAY)",
            font=FONT_BODY, size=10.5, color=C_PURPLE, bold=True, align="left", valign="middle", margin="0.02cm")
    b.pic(ASSETS / "v2_arrivals_5min.png", 1.75, 11.45, 14.95, 5.98,
          "Sunday 5-minute visitor arrivals showing waves from 51 to 116 visitors per 5 minutes")

    # Right Card: Enlarged Authentic Native Input Analyzer (left) + 3 Raw Fit Cards (right) -> ZERO wasted void!
    b.card(17.65, 3.05, 14.75, 14.62, fill=C_WHITE, line=f"{C_CARD_BDR}:0.85", r_cm=0.28)
    b.shape(18.05, 3.22, 13.95, 0.58,
            text="ARENA INPUT ANALYZER · RAW FITS (NO SPEED FACTORS)",
            font=FONT_BODY, size=10.5, color=C_PURPLE, bold=True, align="left", valign="middle", margin="0.02cm")

    # Much larger native Input Analyzer screenshot on the left side of the right card (readable summary!)
    b.pic(FIG / "fig05_input_analyzer.png", 18.02, 3.90, 9.15, 11.45,
          "Native Arena Input Analyzer window showing shifted lognormal fit for 117 campus card checks")

    # 3 crisp vertical raw-fit cards beside the screenshot
    fit_cards = [
        (C_PURPLE_SOFT, C_PURPLE_BDR, C_PURPLE, "MIDDLE NORMAL (SUN)", "4.58 s", "n = 92 · Gamma\nGAMM(0.94, 4.87)"),
        (C_RUST_SOFT, C_RUST_BDR, C_RUST, "RIGHT NORMAL (SUN)", "6.00 s", "n = 95 · Lognormal\nLOGN(5.96, 3.63)"),
        (C_TEAL_SOFT, C_TEAL_BDR, C_TEAL, "CAMPUS CARD (SAT)", "6.59 s", "n = 117 · Shifted Logn.\n1.33+LOGN(5.38,5.28)"),
    ]
    fy = 3.96
    for bg, bdr, col, hdr, mean_v, expr_t in fit_cards:
        b.card(27.45, fy, 4.60, 3.62, fill=bg, line=f"{bdr}:0.75", r_cm=0.22)
        b.shape(27.64, fy + 0.16, 4.22, 0.50, text=hdr, font=FONT_BODY, size=8.5, color=col, bold=True, align="left", valign="middle", margin="0.02cm")
        b.shape(27.64, fy + 0.66, 4.22, 1.00, text=mean_v, font=FONT_HEAD, size=23, color=col, bold=True, align="left", valign="middle", margin="0.02cm")
        b.shape(27.64, fy + 1.66, 4.22, 1.85, text=expr_t, font=FONT_BODY, size=9.2, color=C_INK, align="left", valign="top", line_spacing="1.15x", margin="0.02cm")
        fy += 3.86

    # Clean balanced 2-line caption specifying Campus Card cross-check
    b.shape(18.05, 15.45, 14.00, 2.15,
            text="Input Analyzer cross-check: 1 + LOGN(5.6, 4.7) · SqErr 0.0021 · Chi-Sq p > 0.75.\nAll 8 raw service distributions (no speed multipliers) are in Appendix A1.",
            font=FONT_BODY, size=10.0, color=C_TEAL, bold=True, align="left", valign="middle", line_spacing="1.15x", margin="0.02cm")

    b.notes(
        "[Speaker A | 1:10–2:10 | ~103 words]\n"
        "【中文提醒】先指左上手机三端打点器原图，再指左下 5 分钟波浪到达，最后指右侧大尺寸原生 Arena Input Analyzer 窗口与三道拟合参数，强调零人为变速倍率。\n\n"
        "Three teammates stood at West Gate with our custom mobile timer—top left—logging arrivals, queues, and scans to the millisecond.\n"
        "On Sunday we logged 831 groups, nearly 1,400 visitors. Bottom left shows sharp waves from 51 to 116 people in five minutes, and over 60% come in groups of two or more. So Arena replays every group's exact time and size.\n"
        "On the right is the real Arena Input Analyzer window for 117 campus scans. Most pass in 3 to 6 seconds, while slow scans pull a long right tail. We use these raw fits directly, with zero artificial speed factors."
    )

    # =========================================================================
    # SLIDE 4 — 03 · LIVE DEMO 1 · BASELINE MODEL (Cleanly Trimmed Raw Screenshots!)
    # =========================================================================
    b.add_slide(name="LiveDemo_Baseline")
    b.add_header("03 · LIVE ARENA DEMO · BASELINE (S0)",
                 "Baseline demo: middle lane jams, two sit quiet",
                 "04 / 10", badge_bg=C_RUST_SOFT, badge_fg=C_RUST)

    b.card(1.45, 3.05, 15.10, 10.95, fill=C_WHITE, line=f"{C_CARD_BDR}:0.85", r_cm=0.28)
    b.shape(1.85, 3.24, 14.30, 0.58,
            text="KEY 5 · CORE GATES ZOOM (SLOW SPEED FOR DETAILS)",
            font=FONT_BODY, size=11, color=C_RUST, bold=True, align="left", valign="middle", margin="0.02cm")
    b.pic(ASSETS / "v2_s0_gate_detail_clean.png", 1.85, 3.88, 14.30, 8.05,
          "Live Arena close-up of the five turnstiles showing middle lane load, wide gate, and side exit")
    b.shape(1.85, 12.02, 14.30, 1.88,
            text="Watch: Middle packs up; strollers & failed scans (3.6%) use Wide; side exit sends 10% of denied visitors (host-booked) to campus.",
            font=FONT_BODY, size=11.2, color=C_SUB, align="left", valign="middle", line_spacing="1.15x", margin="0.02cm")

    b.card(17.30, 3.05, 15.10, 10.95, fill=C_WHITE, line=f"{C_CARD_BDR}:0.85", r_cm=0.28)
    b.shape(17.70, 3.24, 14.30, 0.58,
            text="KEY 2 · LIVE KPI DASHBOARD (FAST-FORWARD FOR TREND)",
            font=FONT_BODY, size=11, color=C_PURPLE, bold=True, align="left", valign="middle", margin="0.02cm")
    b.pic(ASSETS / "v2_s0_dashboard_clean.png", 17.70, 3.88, 14.30, 8.05,
          "Live Arena S0 Baseline KPI dashboard showing 254 visitors in queue and real-time curve")
    b.shape(17.70, 12.02, 14.30, 1.88,
            text="Watch: Sidewalk backlog lingers above 200 early on; visitor wait climbs while campus wait stays near 2 seconds.",
            font=FONT_BODY, size=11.2, color=C_SUB, align="left", valign="middle", line_spacing="1.15x", margin="0.02cm")

    b.card(1.45, 14.38, 30.95, 3.28, fill=C_PURPLE_SOFT, line=f"{C_PURPLE_BDR}:0.85", r_cm=0.28)
    b.shape(1.90, 14.56, 13.50, 0.70,
            text="LIVE DEMO · WestGate_Baseline.doe (~50 sec)",
            font=FONT_BODY, size=12, color=C_PURPLE, bold=True, align="left", valign="middle", margin="0.02cm")
    b.shape(15.60, 14.56, 16.35, 0.70,
            text="Pace: Fast-forward ( > ) first, then slow down ( < ) on Key 5",
            font=FONT_BODY, size=11.5, color=C_RUST, bold=True, align="right", valign="middle", margin="0.02cm")

    hotkeys = [
        ("Key 1", "2D Stage"),
        ("Key 2", "Dashboard"),
        ("Key 3", "Split View"),
        ("Key 4", "Flowchart"),
        ("Key 5", "5-Gate Zoom"),
    ]
    hx = 1.90
    for k, desc in hotkeys:
        b.badge(hx, 15.50, 5.75, 1.66, f"{k}  ·  {desc}", fill=C_WHITE, color=C_INK,
                line=f"{C_PURPLE_BDR}:0.85", size=13.5, r_cm=0.22)
        hx += 6.08

    b.notes(
        "[Speaker A | 2:10–3:10 | ~70 words | 实机演示 ~50 秒]\n"
        "【中文演示提醒】切到 WestGate_Baseline.doe → 点画布获焦 → 按 F5/Go。\n"
        "①【先快】按 > 加速，切热键 1 和 2 看 266 人长队迟迟消不掉；\n"
        "②【后慢】按 < 放慢，切热键 5 看中道挤满、右道与师生二号道空闲、推车/失败转左宽道、小门橙线转排；\n"
        "③ 闪按热键 4 看流程图与 3 子模型，Pause 回 PPT 第 5 页！\n\n"
        "Let's run WestGate_Baseline.doe live in Arena.\n"
        "[Go → Fast > → Key 1 & 2] Speeding up on Keys 1 and 2, watch the 266-person line stay heavy while campus runs smoothly.\n"
        "[Slow < → Key 5] Slowing down on Key 5, Middle stays packed while Right and Campus Lane 2 stay mostly empty. Strollers and failed scans move to Wide, and the side exit sends host-booked guests to campus.\n"
        "[Flash Key 4] Key 4 flashes our flowchart and three submodels. Now let's diagnose why."
    )

    # =========================================================================
    # SLIDE 5 — 04 · BASELINE DIAGNOSIS & VALIDATION (Speaker A Handoff)
    # =========================================================================
    b.add_slide(name="Baseline_Diagnosis")
    b.add_header("04 · BASELINE DIAGNOSIS & VALIDATION",
                 "Lane skew—not gate count—causes the queue",
                 "05 / 10", footer_links=[("A3 Calibration & Sat", "slide[13]")])

    b.card(1.45, 3.05, 18.85, 14.62, fill=C_WHITE, line=f"{C_CARD_BDR}:0.85", r_cm=0.28)
    b.pic(ASSETS / "v2_baseline_validation.png", 1.75, 3.30, 18.25, 14.12,
          "Sunday queue evolution comparing field counts with S0 baseline and S0 gate utilization skew")

    rx, rw = 21.05, 11.35

    b.card(rx, 3.05, rw, 4.62, fill=C_PURPLE_SOFT, line=f"{C_PURPLE_BDR}:0.75", r_cm=0.28)
    b.shape(rx + 0.44, 3.32, 10.48, 0.56, text="THE CAPACITY PARADOX", font=FONT_BODY, size=10.5, color=C_PURPLE, bold=True, align="left", valign="middle", margin="0.02cm")
    b.shape(rx + 0.44, 3.92, 10.48, 1.15, text="27.2 > 23.2 / min", font=FONT_HEAD, size=26, color=C_PURPLE, bold=True, align="left", valign="middle", margin="0.02cm")
    b.shape(rx + 0.44, 5.14, 10.48, 2.30,
            text="Mid + Right combined beats Sunday's peak wave—but Middle alone handles 15.0 / min, below the 15.85 / min average.",
            font=FONT_BODY, size=12, color=C_INK, align="left", valign="middle", line_spacing="1.20x", margin="0.02cm")

    b.card(rx, 8.05, rw, 4.62, fill=C_TEAL_SOFT, line=f"{C_TEAL_BDR}:0.75", r_cm=0.28)
    b.shape(rx + 0.44, 8.32, 10.48, 0.56, text="CALIBRATION & SATURDAY CHECK", font=FONT_BODY, size=10.5, color=C_TEAL, bold=True, align="left", valign="middle", margin="0.02cm")
    b.shape(rx + 0.44, 8.92, 10.48, 1.15, text="70% bias · 4.44 MAE", font=FONT_HEAD, size=24, color=C_TEAL, bold=True, align="left", valign="middle", margin="0.02cm")
    b.shape(rx + 0.44, 10.14, 10.48, 2.30,
            text="70% mid-only bias gives lowest Sunday error across 11 levels, and cuts Saturday MAE from 5.46 to 4.44 people.",
            font=FONT_BODY, size=12, color=C_INK, align="left", valign="middle", line_spacing="1.20x", margin="0.02cm")

    b.card(rx, 13.05, rw, 4.62, fill=C_RUST_SOFT, line=f"{C_RUST_BDR}:0.75", r_cm=0.28)
    b.shape(rx + 0.44, 13.30, 10.48, 0.56, text="VERIFIED & ONE HONEST GAP", font=FONT_BODY, size=10.5, color=C_RUST, bold=True, align="left", valign="middle", margin="0.02cm")
    b.shape(rx + 0.44, 13.92, 10.48, 3.50,
            text="• 100% flow conservation in all 930 runs (45 active + 3,500-slot FIFO array for 150-entity limit).\n• Honest gap: 13:22–13:33 rapid drop (~33/min) stays open—no fake speedups.",
            font=FONT_BODY, size=12, color=C_INK, align="left", valign="middle", line_spacing="1.22x", margin="0.02cm")

    b.notes(
        "[Speaker A → 交接给 Speaker B | 3:10–4:15 | ~119 words]\n"
        "【中文提醒】讲完 S0 瓶颈与验证后，自然把话筒/翻页笔交给 Speaker B 讲后半场优化！\n\n"
        "Here is the surprise: on paper, Middle and Right together process 27 people per minute—more than Sunday's 23-person peak. West Gate is not short on gates.\n"
        "The real bottleneck is lane skew: because visitors stick to Middle, it hits 90.6% busy while Right sits at 40%.\n"
        "Across eleven bias levels, 70% fits Sunday best and cuts our independent Saturday check from 5.46 down to 4.44 people. All 930 runs keep 100% flow conservation via a 3,500-slot FIFO array for Arena's 150-entity limit. Honestly, our model misses the 1:22 to 1:33 drop, and we kept that open instead of faking speedups.\n"
        "Now my teammate will show how we fix this with zero construction."
    )

    # =========================================================================
    # SLIDE 6 — 05 · OPTIMIZATION DIRECTIONS (2x2 Balanced Cards — Speaker B!)
    # =========================================================================
    b.add_slide(name="Optimization_Directions")
    b.add_header("05 · OPTIMIZATION DIRECTIONS (PROCESS ANALYZER)",
                 "Four zero-construction levers in one model",
                 "06 / 10", footer_links=[("A4 All Policies", "slide[14]"), ("A5 Thresholds", "slide[15]")])

    gw, gh = 15.10, 6.05
    gx1, gx2 = 1.45, 17.30
    gy1, gy2 = 3.15, 9.75

    cards_s6 = [
        (gx1, gy1, C_WHITE, C_CARD_BDR, "S1", C_PURPLE_MID, C_WHITE, C_PURPLE,
         "Early ID Reminder", "Faster scans before reaching the gate",
         "• App notice 30 min prior + queue audio cue (ID ready, mask off).\n• Modeled as −10% normal scan time (~0.5 s saved per check).\n• Tested honestly across 5%, 10%, 15%, and 20% compliance levels."),
        (gx2, gy1, C_TEAL_SOFT, C_TEAL_BDR, "S2", C_TEAL, C_WHITE, C_TEAL,
         "Front-of-Line Lane Guidance", "Zero cost · Zero campus impact · Core fix",
         "• Floor arrows and one marshal direct visitors to the shorter gate.\n• Removes 70% middle bias → strict shorter-line choice (50/50 tie).\n• Unlocks idle Right-gate capacity before borrowing any campus lane."),
        (gx1, gy2, C_RUST_SOFT, C_RUST_BDR, "S3/S4", C_RUST, C_WHITE, C_RUST,
         "Guarded Campus Lane 2 Sharing", "Full-time (S3) vs. 18 dynamic rules (S4)",
         "• Campus Fixed stays 100% campus-only; Lane 2 absorbs peak overflow.\n• Guardrails: Mid & Right ≥ 2 each; shared en-route + waiting < 3.\n• Campus users always go next (non-preemptive priority, never cut in)."),
        (gx2, gy2, C_PURPLE_SOFT, C_PURPLE, "ALL", C_PURPLE, C_WHITE, C_PURPLE,
         "Combined: Full vs. Dynamic", "S1 + S2 + Sharing + Unified Host Booking",
         "• Full (0/0): always eligible under guardrails—zero manual sign-flipping.\n• Dynamic (10/5): turns sharing on at Q ≥ 10 and off at Q ≤ 5.\n• Visitor gates verify valid host bookings directly (~25 fewer reroutes)."),
    ]
    for cx, cy, bg, bdr, tag, tbg, tfg, sub_c, title, sub, body in cards_s6:
        b.card(cx, cy, gw, gh, fill=bg, line=f"{bdr}:0.9", r_cm=0.28)
        tw = 1.85 if len(tag) > 2 else 1.32
        b.badge(cx + 0.48, cy + 0.48, tw, 0.94, tag, fill=tbg, color=tfg, size=12.5, font=FONT_HEAD, r_cm=0.20)
        tx = cx + 0.48 + tw + 0.34
        b.shape(tx, cy + 0.38, gw - (tx - cx) - 0.44, 0.82, text=title, font=FONT_HEAD, size=18.5, color=C_INK, bold=True, align="left", valign="middle", margin="0.02cm")
        b.shape(tx, cy + 1.18, gw - (tx - cx) - 0.44, 0.60, text=sub, font=FONT_BODY, size=11.5, color=sub_c, bold=True, align="left", valign="middle", margin="0.02cm")
        b.shape(cx + 0.48, cy + 1.82, gw - 0.96, 4.10, text=body, font=FONT_BODY, size=12.5, color=C_INK, align="left", valign="middle", line_spacing="1.18x", margin="0.02cm")

    # Crisp subtle rounded banner (r=0.22cm, NOT stadium pill!) + crystal-clear scenario breakdown
    b.card(1.45, 16.32, 30.95, 1.30, fill=C_WHITE, line=f"{C_CARD_BDR}:0.85", r_cm=0.22)
    b.shape(1.85, 16.40, 30.15, 1.14,
            text="Process Analyzer Control Matrix: 8 main (incl. S4) + 17 other dynamic thresholds + 6 sensitivity checks = 31 scenarios × 30 runs (930 runs).",
            font=FONT_BODY, size=11.8, color=C_SUB, bold=True, align="center", valign="middle", margin="0.02cm")

    b.notes(
        "[Speaker B 接棒 | 4:15–5:10 | ~106 words]\n"
        "【中文提醒】Speaker B 接棒！按 S1 → S2 → S3/S4 → ALL 四张卡片用大白话讲清四招，不念代码变量名。\n\n"
        "Thanks! To fix West Gate with zero construction, we tested four levers in one Arena model using Process Analyzer controls—31 scenarios, 30 runs each.\n"
        "First, S1 sends early ID reminders—assumed 10% faster, also tested at 5 to 20%.\n"
        "Second, S2 uses floor arrows and a marshal to split Middle and Right evenly—zero cost, zero campus impact.\n"
        "Third, S3 and S4 open Campus Lane 2 only when Middle and Right hold at least two people each and under three wait at Shared—while campus users always go next.\n"
        "Fourth, Full and Dynamic combine all three levers plus letting visitor gates read valid host bookings."
    )

    # =========================================================================
    # SLIDE 7 — 06 · LIVE DEMO 2 · OPTIMIZED MODEL (REAL 2K LIVE RUNNING ARENA CAPTURE!)
    # =========================================================================
    b.add_slide(name="LiveDemo_Optimized")
    b.add_header("06 · LIVE ARENA DEMO · OPTIMIZED (FULL)",
                 "Optimized demo: balanced lanes & guarded sharing",
                 "07 / 10", badge_bg=C_TEAL_SOFT, badge_fg=C_TEAL)

    # Left: Real 2K live capture of WestGate_Optimized.doe running at 13:06:19 (150 in line vs 250 in S0!)
    b.card(1.45, 3.05, 20.30, 11.45, fill=C_WHITE, line=f"{C_CARD_BDR}:0.85", r_cm=0.28)
    b.pic(ASSETS / "v2_opt_live_map.png", 1.75, 3.26, 19.70, 9.65,
          "Live Arena 2D animation of WestGate_Optimized.doe running at 13:06:19 with 150 in queue, balanced Mid/Right, and active purple shared lane")
    b.shape(1.85, 13.02, 19.50, 1.38,
            text="Live Arena 2D capture at 13:06:19: queue already cut to 150 (vs. 250 in S0 at 13:06:14), Mid & Right balanced, orange sharing bar lit, purple overflow active.",
            font=FONT_BODY, size=10.8, color=C_SUB, align="left", valign="middle", line_spacing="1.14x", margin="0.02cm")

    rx, rw = 22.45, 9.95
    watch_items = [
        ("01", C_TEAL, C_TEAL_SOFT, C_TEAL_BDR,
         "Balanced Mid & Right",
         "Visitors split evenly across both gates; the 266-person line clears around 13:12."),
        ("02", C_PURPLE, C_PURPLE_SOFT, C_PURPLE_BDR,
         "Guarded Purple Path",
         "Overflow crosses only when Mid & Right ≥ 2 and Shared < 3; campus goes next."),
        ("03", C_RUST, C_RUST_SOFT, C_RUST_BDR,
         "No Double-Queueing",
         "Host-booked guests pass at visitor gates; yellow ducks exit only (no booking)."),
    ]
    wy = 3.05
    for num, c_main, c_bg, c_bdr, head, body in watch_items:
        b.card(rx, wy, rw, 3.56, fill=c_bg, line=f"{c_bdr}:0.75", r_cm=0.28)
        b.badge(rx + 0.36, wy + 0.42, 1.05, 0.78, num, fill=c_main, color=C_WHITE, size=11.5, font=FONT_HEAD, r_cm=0.18)
        b.shape(rx + 1.58, wy + 0.40, 8.00, 0.80, text=head, font=FONT_HEAD, size=16, color=C_INK, bold=True, align="left", valign="middle", margin="0.02cm")
        b.shape(rx + 0.38, wy + 1.32, 9.18, 2.02, text=body, font=FONT_BODY, size=12, color=C_SUB, align="left", valign="middle", line_spacing="1.20x", margin="0.02cm")
        wy += 3.94

    b.card(1.45, 14.88, 30.95, 2.78, fill=C_PURPLE_SOFT, line=f"{C_PURPLE_BDR}:0.85", r_cm=0.28)
    b.shape(1.90, 15.02, 13.80, 0.70,
            text="LIVE DEMO · WestGate_Optimized.doe (~60 sec)",
            font=FONT_BODY, size=12, color=C_PURPLE, bold=True, align="left", valign="middle", margin="0.02cm")
    b.shape(15.60, 15.02, 16.35, 0.70,
            text="Pace: Fast-forward ( > ) on Key 1 & 2, then slow down ( < ) on Key 5",
            font=FONT_BODY, size=11.5, color=C_TEAL, bold=True, align="right", valign="middle", margin="0.02cm")
    hx = 1.90
    for k, desc in hotkeys:
        b.badge(hx, 15.88, 5.75, 1.48, f"{k}  ·  {desc}", fill=C_WHITE, color=C_INK,
                line=f"{C_PURPLE_BDR}:0.85", size=13, r_cm=0.22)
        hx += 6.08

    b.notes(
        "[Speaker B | 5:10–6:20 | ~77 words | 实机演示 ~60 秒]\n"
        "【中文演示提醒】切到 WestGate_Optimized.doe → 点画布获焦 → 按 F5/Go。\n"
        "①【先快】按 > 加速，按热键 1 和 2 看 266 人长队在 13:12 左右断崖清零，紫色仪表盘 SHARING 灯条、En route、In line 实时跳动；\n"
        "②【后慢】按 < 放慢，按热键 5（或 3 同屏）看中右道均衡、紫线严格遵守 3 人上限、师生来了立刻排最前、可达鸭只走红线离场；\n"
        "③ 按 Pause 回 PPT 第 8 页！\n\n"
        "Now let's run WestGate_Optimized.doe on the exact same Sunday crowd.\n"
        "[Go → Fast > → Key 1 & 2] Running fast on Keys 1 and 2, watch the 266-person line clear out by around 1:12, while the purple dashboard tracks waits plus visitors en route and in line at Shared.\n"
        "[Slow < → Key 5] Slowing down on Key 5: Middle and Right stay balanced, the purple path obeys our 3-person cap, campus users always go next, and yellow ducks now exit only. Let's check our 30-run numbers."
    )

    # =========================================================================
    # SLIDE 8 — 07 · OPTIMIZATION RESULTS & ARENA OUTPUT ANALYZER
    # =========================================================================
    b.add_slide(name="Results_OutputAnalyzer")
    b.add_header("07 · OPTIMIZATION RESULTS & OUTPUT ANALYZER",
                 "Full sharing cuts visitor wait by 76.5%",
                 "08 / 10", footer_links=[("A2 Output Analyzer", "slide[12]"), ("A4 All Policies", "slide[14]")])

    b.card(1.45, 3.05, 17.55, 14.62, fill=C_WHITE, line=f"{C_CARD_BDR}:0.85", r_cm=0.28)
    b.pic(ASSETS / "v2_policy_bars.png", 1.72, 3.30, 17.00, 11.20,
          "Bar chart comparing mean visitor sidewalk wait across 8 main policies over 30 runs")
    b.shape(1.86, 14.65, 16.72, 2.85,
            text="• S2 Guidance alone (1.42 min) beats S3 Sharing alone (1.75 min)—fix skew first.\n• Full cuts end queue 35.4 → 2.4 people and total time 85.7 → 24.9 person-hr (−71%).",
            font=FONT_BODY, size=12, color=C_INK, align="left", valign="middle", line_spacing="1.18x", margin="0.02cm")

    rx = 19.70
    b.card(rx, 3.05, 6.20, 4.78, fill=C_PURPLE, line="none", r_cm=0.28)
    b.shape(rx + 0.36, 3.22, 5.48, 0.52, text="VISITOR WAIT SAVING", font=FONT_BODY, size=9.5, color=C_GOLD_LIGHT, bold=True, align="left", valign="middle", margin="0.02cm")
    b.shape(rx + 0.36, 3.74, 5.48, 1.58, text="−76.5%", font=FONT_HEAD, size=34, color=C_WHITE, bold=True, align="left", valign="middle", margin="0.02cm")
    b.shape(rx + 0.36, 5.36, 5.48, 2.30, text="2.96 → 0.70 min\nSaves 2.27 min/visitor\nEarly: 10.9 → 4.0 min", font=FONT_BODY, size=11.2, color=C_LAVENDER_TXT, align="left", valign="middle", line_spacing="1.18x", margin="0.02cm")

    b.card(rx + 6.55, 3.05, 6.15, 4.78, fill=C_TEAL_SOFT, line=f"{C_TEAL_BDR}:0.85", r_cm=0.28)
    b.shape(rx + 6.91, 3.22, 5.43, 0.52, text="CAMPUS IMPACT (FULL)", font=FONT_BODY, size=9.5, color=C_TEAL, bold=True, align="left", valign="middle", margin="0.02cm")
    b.shape(rx + 6.91, 3.74, 5.43, 1.58, text="3.30 s", font=FONT_HEAD, size=34, color=C_TEAL, bold=True, align="left", valign="middle", margin="0.02cm")
    b.shape(rx + 6.91, 5.36, 5.43, 2.30, text="+1.13 s vs. S0 (2.17 s)\n1.17% > 30 s (< 3%)\n29/30 ideal · 30/30 pass", font=FONT_BODY, size=11.2, color=C_INK, align="left", valign="middle", line_spacing="1.18x", margin="0.02cm")

    # Right Bottom: Full-width enlarged native Arena Output Analyzer window (eliminates wasted side margins!)
    b.card(rx, 8.15, 12.70, 9.52, fill=C_WHITE, line=f"{C_CARD_BDR}:0.85", r_cm=0.28)
    b.shape(rx + 0.34, 8.32, 12.02, 0.52,
            text="ARENA OUTPUT ANALYZER · PAIRED-T (S0 − FULL)",
            font=FONT_BODY, size=10.5, color=C_PURPLE, bold=True, align="left", valign="middle", margin="0.02cm")
    b.pic(PROC / "output_analyzer_S0_Full.png", rx + 0.28, 8.88, 12.14, 7.30,
          "Native Arena Output Analyzer paired-t test showing 2.27 min saving with 95% CI 2.13 to 2.40 min")
    b.shape(rx + 0.34, 16.25, 12.02, 1.30,
            text="95% CI [2.13, 2.40] min · REJECT H0 · S0 fastest (2.40 min) is 3× slower than Full's slowest (0.81 min).",
            font=FONT_BODY, size=10.5, color=C_PURPLE, bold=True, align="left", valign="middle", line_spacing="1.14x", margin="0.02cm")

    b.notes(
        "[Speaker B | 6:20–7:35 | ~119 words]\n"
        "【中文提醒】先扫左侧 8 方案柱状图，强调反直觉结论“S2 单独均衡就砍半等待，强于单独借道 S3”；再指右上两大数和右下放大清晰的原生 Arena Output Analyzer 窗口！\n\n"
        "Here are our 30-run results across all eight main policies.\n"
        "Look left: balancing Middle and Right alone in S2 cuts wait in half—from 2.96 to 1.42 minutes—with zero campus impact. That beats borrowing a campus lane alone in S3: fix internal skew first.\n"
        "Combining all levers in Full drops wait to 0.70 minutes—a 76.5% cut, saving 2.27 minutes per visitor, with ending queue down from 35 to just 2.\n"
        "Bottom right is the native Arena Output Analyzer paired t-test: 95% CI is 2.13 to 2.40 minutes, strongly rejecting zero. Top right: campus wait rises just 1.13 seconds to 3.30 seconds, with 29 of 30 runs hitting ideal."
    )

    # =========================================================================
    # SLIDE 9 — 08 · STRESS BOUNDARIES & ZERO-CONSTRUCTION ROLLOUT
    # =========================================================================
    b.add_slide(name="Stress_Rollout")
    b.add_header("08 · STRESS BOUNDARIES & ROLLOUT PLAN",
                 "Clear operating limits and a three-step rollout",
                 "09 / 10", footer_links=[("A5 Thresholds", "slide[15]"), ("A6 Sensitivity", "slide[16]")])

    b.card(1.45, 3.05, 17.65, 14.62, fill=C_WHITE, line=f"{C_CARD_BDR}:0.85", r_cm=0.28)
    b.pic(ASSETS / "v2_stress_boundaries.png", 1.72, 3.25, 17.10, 14.22,
          "Stress tests across 1.0x to 2.2x campus commute surge and up to +30% visitor demand surge")

    rx, rw = 19.80, 12.60
    b.shape(rx, 3.05, rw, 0.56, text="PHASED ZERO-CONSTRUCTION ROLLOUT", font=FONT_BODY, size=11, color=C_PURPLE, bold=True, align="left", valign="middle", margin="0.02cm")

    steps = [
        ("01", C_TEAL, C_TEAL_SOFT, C_TEAL_BDR, 3.22,
         "Balance Middle & Right First",
         "Arrows + marshal + ID reminders (Both: 2.96 → 1.19 min, −59.8%, zero campus impact)."),
        ("02", C_PURPLE, C_PURPLE_SOFT, C_PURPLE_BDR, 3.72,
         "Share Lane 2 by Campus Load",
         "Full (0/0, zero sign-flipping) up to 1.5× campus flow; Dynamic 10/5 at 1.5×–1.8×; pause >1.8×."),
        ("03", C_RUST, C_WHITE, C_CARD_BDR, 3.22,
         "Unify Host Bookings (Optional)",
         "Separate already hits 0.72 min vs. 0.70 min in Full; unifying spares ~25 valid guests from double lines."),
    ]
    sy = 3.70
    for num, c_m, c_bg, c_bdr, ch, head, body in steps:
        b.card(rx, sy, rw, ch, fill=c_bg, line=f"{c_bdr}:0.8", r_cm=0.28)
        b.badge(rx + 0.36, sy + 0.38, 1.05, 0.78, num, fill=c_m, color=C_WHITE, size=11.5, font=FONT_HEAD, r_cm=0.18)
        b.shape(rx + 1.60, sy + 0.36, 10.65, 0.80, text=head, font=FONT_HEAD, size=16, color=C_INK, bold=True, align="left", valign="middle", margin="0.02cm")
        b.shape(rx + 1.60, sy + 1.12, 10.65, ch - 1.20, text=body, font=FONT_BODY, size=11.8, color=C_SUB, align="left", valign="middle", line_spacing="1.16x", margin="0.02cm")
        sy += ch + 0.30

    b.card(rx, 14.78, rw, 2.89, fill=C_RUST_SOFT, line=f"{C_RUST_BDR}:0.85", r_cm=0.28)
    b.shape(rx + 0.40, 15.02, 11.80, 0.54, text="HONEST LIMITS BEFORE ROLLOUT", font=FONT_BODY, size=10.5, color=C_RUST, bold=True, align="left", valign="middle", margin="0.02cm")
    b.shape(rx + 0.40, 15.58, 11.80, 1.90,
            text="Collect one fresh weekend (13:15–13:35), confirm Lane 2 scanner & bike-ped safety, and field-test real 10% gain and 70% bias.",
            font=FONT_BODY, size=11.5, color=C_INK, align="left", valign="middle", line_spacing="1.18x", margin="0.02cm")

    b.notes(
        "[Speaker B | 7:35–8:50 | ~125 words]\n"
        "【中文提醒】先指左下（游客 +30% Full 照样稳在 1.11 分钟），再指左上（师生客流 1.5–1.8× 切 Dynamic 10/5，>1.8× 暂停借道），最后走右侧 01 → 02 → 03 与诚实局限。\n\n"
        "We also ran 780 extra stress-test runs to see where our plan breaks.\n"
        "Bottom left: even if visitor demand surges 30% under random arrivals, Baseline collapses to 12 minutes while Full holds at 1.11 minutes.\n"
        "Top left: campus load sets the real limit. Up to 1.5 times normal campus traffic, Full stays safe with zero sign-flipping. From 1.5 to 1.8 times—like graduation or peak class changes—Dynamic 10/5 protects campus wait better. Above 1.8 times, pause sharing.\n"
        "So we recommend a zero-construction three-step rollout: first balance Middle and Right with arrows and reminders; second add Lane 2 sharing matched to campus load; third unify host-booking checks—after checking scanner support, bike-pedestrian safety, and one more weekend of counts."
    )

    # =========================================================================
    # SLIDE 10 — SUMMARY & Q&A HUB (Velvety Purple + Harmonious Zero-Blue Pill Buttons!)
    # =========================================================================
    b.add_slide(background=f"{C_DARK_BG1}-{C_DARK_BG2}-135", name="Summary_QA")
    b.pic(ASSETS / "tsinghua_logo_white.png", 1.85, 1.12, 5.50, 1.66, "Tsinghua University white logo")

    b.badge(1.85, 3.22, 8.60, 0.74, "END OF PRESENTATION · 5-MINUTE Q&A",
            fill=C_DARK_PILL, color=C_GOLD_LIGHT, line=f"{C_DARK_BDR}:0.7", size=10)

    b.shape(1.85, 4.10, 18.00, 2.05, text="Thank you", font=FONT_HEAD, size=44, color=C_WHITE, bold=True, align="left", valign="middle", margin="0.02cm")
    b.shape(1.85, 6.12, 18.00, 0.85, text="Questions & live Arena discussion", font=FONT_BODY, size=18, color=C_LAVENDER_TXT, align="left", valign="middle", margin="0.02cm")

    # Tighter, balanced takeaway card (no awkward huge top/bottom void!)
    b.card(1.85, 7.45, 18.60, 4.65, fill=C_DARK_CARD, line=f"{C_DARK_BDR}:0.85", r_cm=0.32)
    b.shape(2.35, 7.72, 17.60, 4.12,
            text="• Zero new gates · Full cuts visitor wait 76.5% (2.96 → 0.70 min)\n• Campus wait rises +1.13 s (to 3.30 s; 29/30 ideal, 30/30 pass)\n• Holds +30% visitor surge · Dynamic 10/5 at 1.5×–1.8× campus\n• Live Models Ready · Keys: 1 Stage | 2 Dash | 3 Split | 4 Flow | 5 Gates",
            font=FONT_BODY, size=12.5, color=C_WHITE, align="left", valign="middle", line_spacing="1.30x", margin="0.02cm")

    b.card(21.55, 2.80, 10.55, 9.30, fill=C_DARK_CARD, line=f"{C_DARK_BDR}:0.85", r_cm=0.35)
    b.pic(ICONS / "icon_tsinghua_westgate_hd.png", 22.30, 3.40, 9.05, 8.10,
          "Tsinghua University West Gate architectural illustration")

    b.shape(1.85, 12.95, 30.25, 0.62,
            text="HIDDEN Q&A APPENDICES — CLICK ANY BUTTON TO JUMP (USE BACK OR Q&A HUB TO RETURN)",
            font=FONT_BODY, size=10, color=C_GOLD_LIGHT, bold=True, align="left", valign="middle", margin="0.02cm")

    # Velvety soft-purple rounded buttons with crisp pure-white text & invisible click overlay (ZERO electric blue!)
    app_buttons = [
        ("A1 · Input Analyzer & Fits", "slide[11]"),
        ("A2 · Output Analyzer & Time", "slide[12]"),
        ("A3 · Bias Calibration & Sat", "slide[13]"),
        ("A4 · Complete Policy Table", "slide[14]"),
        ("A5 · 18-Pair PAN Thresholds", "slide[15]"),
        ("A6 · Sensitivity & Stress", "slide[16]"),
    ]
    bw_btn, bh_btn = 9.75, 1.24
    for idx, (lbl, target) in enumerate(app_buttons):
        col = idx % 3
        row = idx // 3
        bx = 1.85 + col * (bw_btn + 0.50)
        by = 13.88 + row * (bh_btn + 0.44)
        b.link_badge(bx, by, bw_btn, bh_btn, lbl, target,
                     fill=C_DARK_PILL, color=C_WHITE, line=f"{C_DARK_BTN_BDR}:0.9",
                     size=12.5, r_cm=0.28, tooltip=f"Jump to {lbl}")

    b.notes(
        "[Speaker B (+ Speaker A 共同答疑) | 8:50–9:30 | ~55 words]\n"
        "【中文提醒】收尾干净利落，停在 Slide 10 进入 5 分钟 Q&A！按需点击下方 6 枚柔紫圆角按钮跳至 A1–A6，点 Back / Q&A Hub 回来。\n\n"
        "To wrap up: without building any new gate, Full Sharing cuts visitor wait by over three-quarters—saving more than two minutes per person—for just over one extra second for campus users, with clear rules for heavier commute peaks.\n"
        "Both Arena models and six backup slides are ready. Thank you—our team welcomes your questions!"
    )

    # =========================================================================
    # SLIDE 11 — APPENDIX A1 · ARENA INPUT ANALYZER & ALL 8 FITS (HIDDEN)
    # =========================================================================
    b.add_slide(hidden=True, name="Appendix_A1_InputAnalyzer")
    b.add_header("APPENDIX · INPUT ANALYZER",
                 "Campus card checks follow a shifted lognormal",
                 "A1", is_appendix=True, app_code="A1")

    b.card(1.45, 3.05, 13.55, 14.62, fill=C_WHITE, line=f"{C_CARD_BDR}:0.85", r_cm=0.28)
    b.pic(FIG / "fig05_input_analyzer.png", 1.80, 3.35, 12.85, 14.00,
          "Full native Arena Input Analyzer output for 117 Saturday campus card checks")

    b.card(15.70, 3.05, 16.70, 3.52, fill=C_TEAL_SOFT, line=f"{C_TEAL_BDR}:0.8", r_cm=0.28)
    b.shape(16.12, 3.12, 15.86, 3.38,
            text="Cross-Tool Consistency Check (117 Saturday Campus Scans)\n• Python MLE in Arena: 1.33 + LOGN(5.381, 5.280) → fitted mean 6.71 s (K–S p = 0.94)\n• Input Analyzer: 1 + LOGN(5.6, 4.7) → fitted mean 6.60 s (SqErr 0.0021, Chi-Sq p > 0.75)",
            font=FONT_BODY, size=11.2, color=C_INK, align="left", valign="middle", line_spacing="1.16x", margin="0.02cm")

    b.add_table(
        15.70, 6.88, 16.70, 10.78,
        headers=["Service Process", "n", "Sample Mean (s)", "Raw Arena Expression (s)", "K–S p"],
        rows=[
            ["Middle Normal (Sun)", "92", "4.58", "GAMM(0.940, 4.871)", "0.38"],
            ["Right Normal (Sun)", "95", "6.00", "LOGN(5.958, 3.632)", "0.55"],
            ["Wide Card (Sun)", "15", "6.23", "WEIB(6.881, 1.644)", "0.78"],
            ["Wide Manual (Sun)", "8", "16.92", "LOGN(17.181, 14.255)", "0.97"],
            ["Failed Scan → Wide", "7", "10.43", "WEIB(11.521, 4.203)", "0.89"],
            ["Booking Rejection (batch)", "25", "9.98", "GAMM(4.396, 2.269)", "0.89"],
            ["Campus Card (Sat)", "117", "6.59", "1.33 + LOGN(5.381, 5.280)", "0.94"],
            ["North Photo (Sat, s9)", "19", "7.20", "WEIB(7.990, 3.811)", "0.71"],
        ],
        col_widths=[4.45, 1.15, 3.30, 6.10, 1.70],
        font_size=11.3, header_size=11.0, name="TblAllFitsA1",
        col_aligns=["left", "center", "center", "center", "center"],
    )
    b.notes("Appendix A1: Native Arena Input Analyzer screenshot + all 8 raw fitted service-time distributions.")

    # =========================================================================
    # SLIDE 12 — APPENDIX A2 · OUTPUT ANALYZER & TIME CONSERVATION (HIDDEN)
    # =========================================================================
    b.add_slide(hidden=True, name="Appendix_A2_OutputAnalyzer")
    b.add_header("APPENDIX · OUTPUT ANALYZER & CONSERVATION",
                 "Paired t-test confirms 2.27-min wait reduction",
                 "A2", is_appendix=True, app_code="A2")

    b.card(1.45, 3.05, 16.55, 14.62, fill=C_WHITE, line=f"{C_CARD_BDR}:0.85", r_cm=0.28)
    b.pic(PROC / "output_analyzer_S0_Full.png", 1.75, 3.45, 15.95, 11.40,
          "Full native Arena Output Analyzer paired-t test comparing S0_vis_wait.dat and Full_vis_wait.dat")
    b.shape(1.85, 14.95, 15.75, 2.55,
            text="Setup: Compare Means → S0_vis_wait.dat vs. Full_vis_wait.dat · Lumped · Paired-t · 95% CI.\nMean diff = 2.27 min (SD 0.369, CI [2.13, 2.40]) · S0 [2.40, 4.07] vs. Full [0.59, 0.81] min.",
            font=FONT_BODY, size=10.8, color=C_SUB, align="left", valign="middle", line_spacing="1.15x", margin="0.02cm")

    b.card(18.70, 3.05, 13.70, 8.75, fill=C_WHITE, line=f"{C_CARD_BDR}:0.85", r_cm=0.28)
    b.pic(ASSETS / "v2_app_person_hours.png", 18.95, 3.25, 13.20, 8.35,
          "Stacked bar chart of cumulative visitor person-hours in sidewalk queue and turnstile check zone")

    b.card(18.70, 12.15, 13.70, 5.52, fill=C_PURPLE_SOFT, line=f"{C_PURPLE_BDR}:0.8", r_cm=0.28)
    b.shape(19.12, 12.48, 12.86, 0.56, text="DOES SHARING JUST SHIFT THE LINE FORWARD?", font=FONT_BODY, size=10.5, color=C_PURPLE, bold=True, align="left", valign="middle", margin="0.02cm")
    b.shape(19.12, 13.10, 12.86, 4.25,
            text="No. Integrating exact presence across the 87.5-min window (including unfinished visitors at 14:30):\n• Sidewalk queue: 80.16 → 19.14 person-hr\n• Turnstile check zone: 5.51 → 5.72 (+0.21 only)\n• Net real saving: −60.81 person-hr (−71.0%)",
            font=FONT_BODY, size=12, color=C_INK, align="left", valign="middle", line_spacing="1.22x", margin="0.02cm")
    b.notes("Appendix A2: Full Arena Output Analyzer paired-t window + system time conservation proving savings are real throughput gains.")

    # =========================================================================
    # SLIDE 13 — APPENDIX A3 · CALIBRATION & SATURDAY CROSS-DAY CHECK (HIDDEN)
    # =========================================================================
    b.add_slide(hidden=True, name="Appendix_A3_Calibration")
    b.add_header("APPENDIX · CALIBRATION & CROSS-DAY CHECK",
                 "70% mid-only bias fits Sunday and Saturday",
                 "A3", is_appendix=True, app_code="A3")

    b.card(1.45, 3.05, 30.95, 10.05, fill=C_WHITE, line=f"{C_CARD_BDR}:0.85", r_cm=0.28)
    b.pic(ASSETS / "v2_app_calibration_sat.png", 1.75, 3.25, 30.35, 9.65,
          "Left: 11-level middle-lane preference calibration curve; Right: Saturday out-of-sample queue check")

    cw = 9.95
    cards_a3 = [
        (C_PURPLE_SOFT, C_PURPLE_BDR, C_PURPLE, "WHY 70% MID-ONLY BIAS?",
         "Observers repeatedly saw visitors wait for Middle while Right stood open. At 70%, Sunday error bottoms out (0.352); at 80%, Middle hits 99.0%."),
        (C_TEAL_SOFT, C_TEAL_BDR, C_TEAL, "OUT-OF-SAMPLE SATURDAY CHECK",
         "Freezing all Sunday parameters and swapping only arrivals (Sat 14:28–15:57: 35 init + 1,282 new), 70% bias cuts 17-pt MAE from 5.46 to 4.44."),
        (C_RUST_SOFT, C_RUST_BDR, C_RUST, "13:22–13:33 MASS BALANCE",
         "Field counts fall 236 → 11 in 10.3 min (~33.2/min leaving), above the 27.2/min dual-gate ceiling—pointing to long-line overestimate or brief speedup."),
    ]
    cx = 1.45
    for bg, bdr, col, title, body in cards_a3:
        b.card(cx, 13.45, cw, 4.22, fill=bg, line=f"{bdr}:0.75", r_cm=0.28)
        b.shape(cx + 0.40, 13.78, cw - 0.80, 0.56, text=title, font=FONT_BODY, size=10.5, color=col, bold=True, align="left", valign="middle", margin="0.02cm")
        b.shape(cx + 0.40, 14.38, cw - 0.80, 2.95, text=body, font=FONT_BODY, size=11.8, color=C_INK, align="left", valign="middle", line_spacing="1.22x", margin="0.02cm")
        cx += cw + 0.55
    b.notes("Appendix A3: 11-level bias calibration, saturation cliff at 80%, Saturday cross-day MAE drop, and 13:22 mass-balance check.")

    # =========================================================================
    # SLIDE 14 — APPENDIX A4 · COMPLETE POLICY TABLE & ARENA ARCHITECTURE (HIDDEN)
    # =========================================================================
    b.add_slide(hidden=True, name="Appendix_A4_AllPolicies")
    b.add_header("APPENDIX · COMPLETE POLICY TABLE & ARCHITECTURE",
                 "All 8 main policies, Separate, & model structure",
                 "A4", is_appendix=True, app_code="A4")

    b.add_table(
        1.45, 3.08, 30.95, 10.25,
        headers=["Policy", "Visitor (min)", "Early Peak (min)", "Campus (s)", "> 30 s", "Total p-hr", "End Q", "Share Active", "Ideal / Acc"],
        rows=[
            ["S0 Baseline", "2.96 ± 0.14", "10.90", "2.17 ± 0.14", "0.59%", "85.67", "35.4", "0%", "30 / 30"],
            ["S1 Reminder (−10%)", "2.32 ± 0.08", "9.77", "2.34 ± 0.13", "0.66%", "67.98", "33.2", "0%", "30 / 30"],
            ["S2 Guidance (50/50)", "1.42 ± 0.05", "7.39", "2.25 ± 0.14", "0.67%", "44.47", "22.1", "0%", "30 / 30"],
            ["S3 Full-Time Share", "1.75 ± 0.09", "8.22", "3.06 ± 0.23", "0.99%", "53.83", "28.7", "100%", "29 / 30"],
            ["S4 Dynamic (T10/5)", "1.82 ± 0.09", "8.30", "2.99 ± 0.27", "1.00%", "55.49", "30.4", "41.6%", "29 / 30"],
            ["Both (S1 + S2)", "1.19 ± 0.04", "6.52", "2.19 ± 0.13", "0.58%", "37.68", "18.4", "0%", "30 / 30"],
            ["Dynamic (All + 10/5)", "0.76 ± 0.02", "4.13", "2.61 ± 0.17", "0.92%", "26.31", "7.3", "12.5%", "30 / 30"],
            ["Full (Recommended)", "0.70 ± 0.02", "3.99", "3.30 ± 0.24", "1.17%", "24.86", "2.4", "100%", "29 / 30"],
            ["Separate (No Unify)*", "0.72 ± 0.02", "4.13", "3.42 ± 0.26", "1.13%", "25.46", "3.0", "100%", "29 / 30"],
        ],
        col_widths=[5.45, 3.25, 3.45, 3.25, 2.40, 2.85, 2.40, 3.40, 4.50],
        highlight_row=7, font_size=11.5, header_size=11.2, name="TblAllPoliciesA4",
        col_aligns=["left", "center", "center", "center", "center", "center", "center", "center", "center"],
    )

    b.card(1.45, 13.68, 30.95, 3.98, fill=C_WHITE, line=f"{C_CARD_BDR}:0.85", r_cm=0.28)
    b.shape(1.90, 14.00, 30.05, 0.54, text="ARENA 16.20 ARCHITECTURE & CONSERVATION AUDIT", font=FONT_BODY, size=10.5, color=C_PURPLE, bold=True, align="left", valign="middle", margin="0.02cm")
    b.shape(1.90, 14.58, 30.05, 2.82,
            text="• 3 Submodels: Sub1_Sidewalk_FIFO (45 active + 3,500-slot array → zero truncation under 150-entity limit), Sub2_Exit_Routes_and_KPI (pure queue wait & .dat), Sub3_Tidal_Controller (30 s check).\n• 10 isolated RNG streams (s9 photo, s10 side exit). *Separate leaves bookings unlinked (25.03 reroutes/run). 30-run balance: 42,163 + 7,046 + 279 + 72 = 49,560 exact.",
            font=FONT_BODY, size=11.5, color=C_INK, align="left", valign="middle", line_spacing="1.24x", margin="0.02cm")
    b.notes("Appendix A4: Full 30-run KPI table for all 8 main policies + Separate control, plus 3-submodel architecture and 100% conservation audit.")

    # =========================================================================
    # SLIDE 15 — APPENDIX A5 · 18-PAIR PROCESS ANALYZER MATRIX (HIDDEN)
    # =========================================================================
    b.add_slide(hidden=True, name="Appendix_A5_Thresholds")
    b.add_header("APPENDIX · PROCESS ANALYZER THRESHOLDS",
                 "Full-time sharing beats all 18 dynamic pairs",
                 "A5", is_appendix=True, app_code="A5")

    b.card(1.45, 3.05, 30.95, 9.75, fill=C_WHITE, line=f"{C_CARD_BDR}:0.85", r_cm=0.28)
    b.pic(ASSETS / "v2_app_threshold_heatmap.png", 1.75, 3.25, 30.35, 9.35,
          "Heatmaps of visitor wait and campus wait across 18 dynamic sharing open/close threshold pairs")

    b.add_table(
        1.45, 13.15, 18.80, 4.50,
        headers=["Combined Mode (S1+S2+Share)", "Visitor", "Campus", "End Q", "Active %", "Openings"],
        rows=[
            ["Full (0 / 0) — Recommended", "0.70 min", "3.30 s", "2.4", "100.0%", "1.0"],
            ["Dynamic (10 / 5)", "0.76 min", "2.61 s", "7.3", "12.5%", "4.7"],
            ["Dynamic (20 / 5)", "0.77 min", "2.55 s", "14.0", "10.5%", "1.6"],
            ["Dynamic (40 / 15)", "0.77 min", "2.54 s", "15.6", "9.8%", "1.0"],
        ],
        col_widths=[6.40, 2.55, 2.35, 2.25, 2.65, 2.60],
        highlight_row=0, font_size=11.5, header_size=11.5, name="TblCombThreshA5",
        col_aligns=["left", "center", "center", "center", "center", "center"],
    )

    b.card(20.90, 13.15, 11.50, 4.50, fill=C_PURPLE_SOFT, line=f"{C_PURPLE_BDR}:0.8", r_cm=0.28)
    b.shape(21.32, 13.48, 10.66, 0.54, text="PROCESS ANALYZER EXECUTION", font=FONT_BODY, size=10.5, color=C_PURPLE, bold=True, align="left", valign="middle", margin="0.02cm")
    b.shape(21.32, 14.08, 10.66, 3.25,
            text="Standalone Pan.exe hit Arena Student Edition's element limit (19156:BBLORK), so we ran the exact same 18-pair control matrix via Arena COM automation (30 runs each). Full (0/0) beats all dynamic pairs with zero sign-flipping.",
            font=FONT_BODY, size=11.5, color=C_INK, align="left", valign="middle", line_spacing="1.22x", margin="0.02cm")
    b.notes("Appendix A5: 18-pair dynamic threshold heatmap + combined-policy threshold comparison + PAN COM note.")

    # =========================================================================
    # SLIDE 16 — APPENDIX A6 · SENSITIVITY & STRESS SUMMARY (HIDDEN)
    # =========================================================================
    b.add_slide(hidden=True, name="Appendix_A6_Sensitivity")
    b.add_header("APPENDIX · ASSUMPTIONS & DATA SENSITIVITY",
                 "Which assumptions or data shift our conclusions?",
                 "A6", is_appendix=True, app_code="A6")

    b.add_table(
        1.45, 3.08, 30.95, 10.70,
        headers=["Assumption / Data Shift", "Tested Range", "Visitor Wait", "Campus Wait (>30 s)", "Impact on Conclusion"],
        rows=[
            ["Baseline Mid Bias (S0)", "60% / 70% / 80%", "2.22 / 2.96 / 5.40 min", "2.15–2.34 s (<0.8%)", "Saving size shifts; policy ranking stays identical"],
            ["S1 Reminder Gain", "5% / 10% / 15% / 20%", "2.61 / 2.32 / 2.08 / 1.88 min", "2.15–2.34 s (<0.7%)", "No — steady benefit even at conservative 5%"],
            ["Unified Host Booking", "Separate vs. Full", "0.718 vs. 0.696 min (+1.3 s)", "3.42 vs. 3.30 s", "No — S1 + S2 + sharing deliver ~99% of savings"],
            ["Visitor Surge (NHPP)", "1.0× / 1.2× / 1.3×", "Full: 0.73 → 1.11 min (S0: 11.9)", "3.12 → 3.83 s (≤1.3%)", "No — Full holds under +30% random surge"],
            ["Campus Commute Surge", "1.5× / 1.8× / 2.0× / 2.2×", "Full: 0.76→0.97 min\nDyn: 0.81→0.98 min", "Full: 6.7→35.3 s\nDyn: 5.8→29.7 s", "YES (Mode Switch) — Full ≤1.5×; Dyn 1.5–1.8×; Pause >1.8×"],
            ["Campus If-Queued Wait", "S0 vs. Full (queued only)", "—", "7.14 → 7.90 s (+0.76 s)", "Non-preemptive cap holds extra delay under 1 s"],
        ],
        col_widths=[5.25, 4.85, 6.15, 5.65, 9.05],
        highlight_row=4, highlight_bg=C_RUST_SOFT, highlight_fg=C_RUST,
        font_size=11.3, header_size=11.3, name="TblSensA6",
        col_aligns=["left", "center", "center", "center", "left"],
    )

    b.card(1.45, 14.12, 30.95, 3.55, fill=C_TEAL_SOFT, line=f"{C_TEAL_BDR}:0.8", r_cm=0.28)
    b.shape(1.90, 14.42, 30.05, 0.54, text="DIRECT Q&A TAKEAWAY ON ASSUMPTIONS & DATA", font=FONT_BODY, size=10.5, color=C_TEAL, bold=True, align="left", valign="middle", margin="0.02cm")
    b.shape(1.90, 15.00, 30.05, 2.45,
            text="• Robust (does NOT flip ranking): reminder size (5–20%), unlinked bookings (+1.3 s only), random arrivals, or +30% visitor waves.\n• Sensitive (DOES shift numbers or mode): (1) baseline lane skew scales absolute savings; (2) campus load >1.5× switches to Dynamic 10/5, >1.8× pauses sharing; (3) 10% baseline reroute is a Saturday-matched estimate (9.8–11.7%).",
            font=FONT_BODY, size=11.5, color=C_INK, align="left", valign="middle", line_spacing="1.22x", margin="0.02cm")
    b.notes("Appendix A6: Sensitivity & stress-test summary answering which assumptions and data shifts alter conclusions.")

    b.finalize_links()
    return b.cmds


def run_cmd(args, check=True):
    proc = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and proc.returncode != 0:
        print("CMD FAILED:", " ".join(args))
        print("STDOUT:", proc.stdout)
        print("STDERR:", proc.stderr)
        sys.exit(proc.returncode)
    return proc


def main():
    subprocess.run(["officecli", "close", str(OUT_PPTX)], capture_output=True)
    if OUT_PPTX.exists():
        OUT_PPTX.unlink()

    print("Creating blank PPTX via officecli...")
    run_cmd(["officecli", "create", str(OUT_PPTX)])
    run_cmd(["officecli", "open", str(OUT_PPTX)])

    cmds = build_all_slides()
    TMP_BATCH.write_text(json.dumps(cmds, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Executing atomic officecli batch ({len(cmds)} commands)...")
    res = run_cmd(["officecli", "batch", str(OUT_PPTX), "--input", str(TMP_BATCH), "--json"])
    summary = json.loads(res.stdout)
    if not summary.get("success", False):
        print("Batch reported failure:", json.dumps(summary, indent=2)[:4000])
        sys.exit(1)

    # Single close flushes and releases cleanly without Windows double-flush contention
    run_cmd(["officecli", "close", str(OUT_PPTX)])

    print("\n--- officecli validate ---")
    print(run_cmd(["officecli", "validate", str(OUT_PPTX)]).stdout.strip())

    print("\n--- officecli view issues ---")
    print(run_cmd(["officecli", "view", str(OUT_PPTX), "issues"]).stdout.strip())

    print("\n--- officecli view stats ---")
    print(run_cmd(["officecli", "view", str(OUT_PPTX), "stats"]).stdout.strip())


if __name__ == "__main__":
    main()
