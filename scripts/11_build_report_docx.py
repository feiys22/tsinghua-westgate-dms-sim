# -*- coding: utf-8 -*-
"""Build formatted Chinese Word (.docx) final report from the Markdown source."""

import re
from pathlib import Path

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.shared import Cm, Pt, RGBColor
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "report"
MD_PATH = REPORT_DIR / "清华大学西门周末排队系统仿真与优化研究报告.md"
DOCX_PATH = REPORT_DIR / "清华大学西门周末排队系统仿真与优化研究报告.docx"

PURPLE = RGBColor(0x56, 0x21, 0x7C)
INK = RGBColor(0x18, 0x3A, 0x39)
BODY_COLOR = RGBColor(0x22, 0x28, 0x2A)
MUTED = RGBColor(0x5F, 0x6C, 0x6A)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)


def set_run_font(run, cn_font="微软雅黑", en_font="Segoe UI", size=10.5, bold=False, italic=False, color=BODY_COLOR):
    run.font.name = en_font
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    run.font.color.rgb = color
    rpr = run._r.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    rfonts.set(qn("w:ascii"), en_font)
    rfonts.set(qn("w:hAnsi"), en_font)
    rfonts.set(qn("w:eastAsia"), cn_font)


def set_cell_shading(cell, fill_hex):
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="{fill_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def set_cell_margins(cell, top=80, bottom=80, left=110, right=110):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    # Strict OOXML CT_TcMar order: top, left, bottom, right
    for side, val in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def insert_in_order(parent, elem, after_tags):
    """Insert elem right after the last child whose local tag is in after_tags (or at index 0)."""
    idx = 0
    for i, child in enumerate(parent):
        local = child.tag.split("}")[-1]
        if local in after_tags:
            idx = i + 1
    parent.insert(idx, elem)


def set_table_borders(table, border_color="D2D7D5"):
    tblPr = table._tbl.tblPr
    # Strict OOXML CT_TblBorders order: top, left, bottom, right, insideH, insideV
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'  <w:top w:val="single" w:sz="8" w:space="0" w:color="56217C"/>'
        f'  <w:left w:val="none"/>'
        f'  <w:bottom w:val="single" w:sz="8" w:space="0" w:color="56217C"/>'
        f'  <w:right w:val="none"/>'
        f'  <w:insideH w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
        f'  <w:insideV w:val="none"/>'
        f'</w:tblBorders>'
    )
    insert_in_order(tblPr, borders, {"tblStyle", "tblpPr", "tblOverlap", "bidiVisual", "tblStyleRowBandSize",
                                     "tblStyleColBandSize", "tblW", "jc", "tblCellSpacing", "tblInd"})


def set_row_cant_split(row):
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:cantSplit"))


def set_row_header(row):
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))


def add_page_number_field(run_container_p):
    r1 = run_container_p.add_run("第 ")
    set_run_font(r1, size=8.5, color=MUTED)
    for field_name, suffix in (("PAGE", " 页 / 共 "), ("NUMPAGES", " 页")):
        fld = OxmlElement("w:fldSimple")
        fld.set(qn("w:instr"), field_name)
        run_container_p._p.append(fld)
        rs = run_container_p.add_run(suffix)
        set_run_font(rs, size=8.5, color=MUTED)


def clean_inline_math(text):
    """Convert light LaTeX math snippets in the Markdown to clean Unicode typography."""
    repl = [
        (r"\$M/M/c\$", "M/M/c"),
        (r"\$G/G/c\$", "G/G/c"),
        (r"\$Q \\ge 40\$", "Q ≥ 40"),
        (r"\$Q \\le 15\$", "Q ≤ 15"),
        (r"\$Q \\ge \\text\{Ctrl\\_TidalOpen\}\$", "Q ≥ Ctrl_TidalOpen"),
        (r"\$Q \\le \\text\{Ctrl\\_TidalClose\}\$", "Q ≤ Ctrl_TidalClose"),
        (r"\$Q\$", "Q"),
        (r"\$n\$", "n"),
        (r"\$p\$", "p"),
        (r"\$t\$", "t"),
        (r"\$p > 0\.75\$", "p > 0.75"),
        (r"\$p > 0\.15\$", "p > 0.15"),
        (r"\$7/194 \\approx 3\.61\\%\$", "7/194 ≈ 3.61%"),
        (r"\$\(62 - 50\.06\)/\(172 - 50\.06\) \\approx 9\.8\\%\$", "(62 − 50.06) / (172 − 50.06) ≈ 9.8%"),
        (r"\$t = 54\.05, p = 1\.15 \\times 10\^\{-30\}\$", "t = 54.05, p = 1.15 × 10⁻³⁰"),
        (r"\$t = 10\.90\$", "t = 10.90"),
    ]
    for pat, target in repl:
        text = re.sub(pat, target, text)
    return text


def add_formatted_runs(p, text, size=10.5, base_color=BODY_COLOR, base_bold=False, base_italic=False):
    """Parse **bold**, *italic*, and `code` spans cleanly."""
    link = re.search(r"\[([^\]]+)\]\((https://[^)]+)\)", text)
    if link:
        add_formatted_runs(p, text[:link.start()], size, base_color, base_bold, base_italic)
        dest = OxmlElement("w:hyperlink")
        dest.set(qn("r:id"), p.part.relate_to(link[2], RT.HYPERLINK, is_external=True))
        run = p.add_run(link[1])
        set_run_font(run, size=size, color=INK)
        run.underline = True
        dest.append(run._r)
        p._p.append(dest)
        add_formatted_runs(p, text[link.end():], size, base_color, base_bold, base_italic)
        return
    text = clean_inline_math(text)
    token_re = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)")
    pos = 0
    for m in token_re.finditer(text):
        if m.start() > pos:
            r = p.add_run(text[pos:m.start()])
            set_run_font(r, size=size, bold=base_bold, italic=base_italic, color=base_color)
        tok = m.group(0)
        if tok.startswith("**") and tok.endswith("**"):
            inner = tok[2:-2].replace("`", "")
            r = p.add_run(inner)
            set_run_font(r, size=size, bold=True, italic=base_italic, color=INK if base_color == BODY_COLOR else base_color)
        elif tok.startswith("`") and tok.endswith("`"):
            r = p.add_run(tok[1:-1])
            set_run_font(r, cn_font="微软雅黑", en_font="Consolas", size=max(size - 0.8, 8.5),
                         bold=base_bold, color=PURPLE if base_color == BODY_COLOR else base_color)
        elif tok.startswith("*") and tok.endswith("*"):
            r = p.add_run(tok[1:-1])
            set_run_font(r, size=size, bold=base_bold, italic=True, color=base_color)
        pos = m.end()
    if pos < len(text):
        r = p.add_run(text[pos:])
        set_run_font(r, size=size, bold=base_bold, italic=base_italic, color=base_color)


def add_paragraph_border_bottom(p, color_hex="56217C", sz="12"):
    pPr = p._p.get_or_add_pPr()
    pBdr = parse_xml(
        f'<w:pBdr {nsdecls("w")}>'
        f'  <w:bottom w:val="single" w:sz="{sz}" w:space="6" w:color="{color_hex}"/>'
        f'</w:pBdr>'
    )
    insert_in_order(pPr, pBdr, {"pStyle", "keepNext", "keepLines", "pageBreakBefore", "framePr",
                                "widowControl", "numPr", "suppressLineNumbers"})


def add_callout_box(doc, lines):
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    cell = tbl.cell(0, 0)
    cell.width = Cm(16.0)
    tcPr = cell._tc.get_or_add_tcPr()
    # Strict OOXML CT_TcBorders order: top, left, bottom, right
    borders = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'  <w:top w:val="single" w:sz="4" w:space="0" w:color="DFD4EC"/>'
        f'  <w:left w:val="single" w:sz="24" w:space="0" w:color="56217C"/>'
        f'  <w:bottom w:val="single" w:sz="4" w:space="0" w:color="DFD4EC"/>'
        f'  <w:right w:val="single" w:sz="4" w:space="0" w:color="DFD4EC"/>'
        f'</w:tcBorders>'
    )
    tcPr.append(borders)
    set_cell_shading(cell, "F5F1FA")
    set_cell_margins(cell, top=120, bottom=120, left=180, right=160)
    set_row_cant_split(tbl.rows[0])
    for idx, line in enumerate(lines):
        p = cell.paragraphs[0] if idx == 0 else cell.add_paragraph()
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.25
        add_formatted_runs(p, line, size=9.8, base_color=INK)


def add_image_block(doc, img_rel_path, max_width_cm=14.8, max_height_cm=10.5):
    img_path = REPORT_DIR / img_rel_path
    with Image.open(img_path) as im:
        w_px, h_px = im.size
    ratio = w_px / h_px
    width_cm = min(max_width_cm, max_height_cm * ratio)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    run = p.add_run()
    run.add_picture(str(img_path), width=Cm(width_cm))


def add_image_pair_table(doc, header_cells, img_cells):
    tbl = doc.add_table(rows=2, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    for row in tbl.rows:
        set_row_cant_split(row)
    for col_idx in range(2):
        # Caption row on top
        c0 = tbl.cell(0, col_idx)
        c0.width = Cm(7.9)
        set_cell_shading(c0, "F5F1FA")
        set_cell_margins(c0, top=60, bottom=60, left=80, right=80)
        p0 = c0.paragraphs[0]
        p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p0.paragraph_format.space_before = Pt(0)
        p0.paragraph_format.space_after = Pt(0)
        add_formatted_runs(p0, header_cells[col_idx], size=9.0, base_color=PURPLE, base_bold=True)

        # Image row below
        c1 = tbl.cell(1, col_idx)
        c1.width = Cm(7.9)
        set_cell_margins(c1, top=50, bottom=60, left=60, right=60)
        p1 = c1.paragraphs[0]
        p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p1.paragraph_format.space_before = Pt(0)
        p1.paragraph_format.space_after = Pt(0)
        m = re.search(r"!\[[^\]]*\]\(([^)]+)\)", img_cells[col_idx])
        if m:
            img_path = REPORT_DIR / m.group(1)
            p1.add_run().add_picture(str(img_path), width=Cm(7.55))
    # Subtle outer border (strict OOXML order: top, left, bottom, right, insideH, insideV)
    tblPr = tbl._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'  <w:top w:val="single" w:sz="4" w:space="0" w:color="D8D0E4"/>'
        f'  <w:left w:val="single" w:sz="4" w:space="0" w:color="D8D0E4"/>'
        f'  <w:bottom w:val="single" w:sz="4" w:space="0" w:color="D8D0E4"/>'
        f'  <w:right w:val="single" w:sz="4" w:space="0" w:color="D8D0E4"/>'
        f'  <w:insideH w:val="single" w:sz="4" w:space="0" w:color="E5E0EE"/>'
        f'  <w:insideV w:val="single" w:sz="4" w:space="0" w:color="E5E0EE"/>'
        f'</w:tblBorders>'
    )
    insert_in_order(tblPr, borders, {"tblStyle", "tblpPr", "tblOverlap", "bidiVisual", "tblStyleRowBandSize",
                                     "tblStyleColBandSize", "tblW", "jc", "tblCellSpacing", "tblInd"})


def add_data_table(doc, rows_text, alignments):
    ncols = len(rows_text[0])
    # Check if this is an image-grid table
    if len(rows_text) == 2 and ncols == 2 and any("![" in c for c in rows_text[1]):
        add_image_pair_table(doc, rows_text[0], rows_text[1])
        sp = doc.add_paragraph()
        sp.paragraph_format.space_before = Pt(0)
        sp.paragraph_format.space_after = Pt(4)
        return

    tbl = doc.add_table(rows=len(rows_text), cols=ncols)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = True
    set_table_borders(tbl)

    # Smart column width hints (total ~16.0 cm)
    total_w = 16.0
    col_lens = [max(len(re.sub(r"[*`]", "", r[c])) for r in rows_text) for c in range(ncols)]
    # Cap extremes and protect narrow first/label columns from single-char wrapping
    min_w = 9 if ncols <= 4 else 6
    weights = [max(min(L, 26), min_w) for L in col_lens]
    w_sum = sum(weights)
    col_widths = [total_w * w / w_sum for w in weights]

    font_size = 8.4 if ncols >= 7 else (8.8 if ncols >= 5 else 9.2)

    for r_idx, row_vals in enumerate(rows_text):
        row = tbl.rows[r_idx]
        set_row_cant_split(row)
        if r_idx == 0:
            set_row_header(row)
        for c_idx, cell_text in enumerate(row_vals):
            cell = row.cells[c_idx]
            # Strict OOXML CT_TcPr order: tcW -> shd -> tcMar -> vAlign
            cell.width = Cm(col_widths[c_idx])
            if r_idx == 0:
                set_cell_shading(cell, "56217C")
            elif r_idx % 2 == 0:
                set_cell_shading(cell, "F7F5FA")
            set_cell_margins(cell, top=65, bottom=65, left=75, right=75)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.15
            align = alignments[c_idx] if c_idx < len(alignments) else "left"
            if align == "right":
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            elif align == "center":
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            else:
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT

            if r_idx == 0:
                add_formatted_runs(p, cell_text, size=font_size, base_color=WHITE, base_bold=True)
            else:
                add_formatted_runs(p, cell_text, size=font_size, base_color=BODY_COLOR)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(4)


def parse_alignments(sep_line):
    cells = [c.strip() for c in sep_line.strip().strip("|").split("|")]
    out = []
    for c in cells:
        if c.startswith(":") and c.endswith(":"):
            out.append("center")
        elif c.endswith(":"):
            out.append("right")
        else:
            out.append("left")
    return out


def build_docx():
    lines = MD_PATH.read_text(encoding="utf-8").splitlines()
    doc = Document()

    # Configure A4 page setup
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.1)
    sec.bottom_margin = Cm(2.1)
    sec.left_margin = Cm(2.3)
    sec.right_margin = Cm(2.3)
    sec.different_first_page_header_footer = False

    # Configure Normal style
    normal = doc.styles["Normal"]
    normal.font.name = "Segoe UI"
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = BODY_COLOR
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")

    # Running Header & Footer (pages 2+)
    hp = sec.header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hrun = hp.add_run("数据建模与仿真分析    /    2026 秋                                     清华大学西门周末入校仿真")
    set_run_font(hrun, size=8.5, color=MUTED)
    add_paragraph_border_bottom(hp, color_hex="D2D7D5", sz="4")

    fp = sec.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_page_number_field(fp)

    i = 0
    n = len(lines)
    while i < n:
        line = lines[i].rstrip()

        # Skip blank lines and horizontal rules
        if not line.strip() or line.strip() == "---":
            i += 1
            continue

        # Title (# )
        if line.startswith("# "):
            p = doc.add_paragraph(style="Title")
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(8)
            p.paragraph_format.line_spacing = 1.25
            r = p.add_run(line[2:].strip())
            set_run_font(r, cn_font="微软雅黑", en_font="Georgia", size=17.5, bold=True, color=RGBColor(0,0,0))
            sty=doc.styles["Title"].element
            for node in sty.xpath(".//w:pBdr"):
                node.getparent().remove(node)
            i += 1
            continue

        # Blockquote metadata block (> ...)
        if line.startswith("> "):
            qlines = []
            while i < n and lines[i].strip().startswith("> "):
                qlines.append(lines[i].strip()[2:].strip())
                i += 1
            add_callout_box(doc, qlines)
            sp = doc.add_paragraph()
            sp.paragraph_format.space_before = Pt(0)
            sp.paragraph_format.space_after = Pt(6)
            continue

        # Heading 2 (## )
        if line.startswith("## "):
            p = doc.add_heading(level=1)
            p.paragraph_format.page_break_before = line.strip() != "## 摘要"
            p.paragraph_format.space_before = Pt(5)
            p.paragraph_format.space_after = Pt(6)
            p.paragraph_format.keep_with_next = True
            r = p.add_run(line[3:].strip())
            set_run_font(r, cn_font="微软雅黑", en_font="Segoe UI", size=15, bold=True, color=PURPLE)
            i += 1
            continue

        # Heading 3 (### )
        if line.startswith("### "):
            p = doc.add_heading(level=2)
            p.paragraph_format.space_before = Pt(10)
            p.paragraph_format.space_after = Pt(4)
            p.paragraph_format.keep_with_next = True
            r = p.add_run(line[4:].strip())
            set_run_font(r, cn_font="微软雅黑", en_font="Segoe UI", size=11.5, bold=True, color=INK)
            i += 1
            continue

        # Standalone image ![alt](path)
        m_img = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", line.strip())
        if m_img:
            rel_path = m_img.group(2)
            # Taller aspect for Input Analyzer screenshot
            max_h = 10.4 if "input_analyzer" in rel_path else 10.1
            if "field_timer" in rel_path:
                max_h = 7.9
            max_w = 10.2 if "input_analyzer" in rel_path else 16.1
            add_image_block(doc, rel_path, max_width_cm=max_w, max_height_cm=max_h)
            i += 1
            continue

        # Figure caption (*图 ...*)
        if line.strip().startswith("*图") and line.strip().endswith("*"):
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(9)
            p.paragraph_format.line_spacing = 1.2
            add_formatted_runs(p, line.strip()[1:-1], size=8.8, base_color=MUTED, base_italic=True)
            i += 1
            continue

        # Markdown Table
        if line.strip().startswith("|") and i + 1 < n and re.match(r"^\|[\s:\-|]+\|$", lines[i + 1].strip()):
            header = [c.strip() for c in line.strip().strip("|").split("|")]
            aligns = parse_alignments(lines[i + 1])
            rows = [header]
            i += 2
            while i < n and lines[i].strip().startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            add_data_table(doc, rows, aligns)
            continue

        # Bullet list (- ) or sub-bullet (  - )
        m_bul = re.match(r"^(\s*)-\s+(.*)$", line)
        if m_bul:
            indent_level = len(m_bul.group(1)) // 2
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.65 + 0.5 * indent_level)
            p.paragraph_format.first_line_indent = Cm(-0.35)
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(3)
            p.paragraph_format.line_spacing = 1.32
            bullet_char = "▪ " if indent_level > 0 else "• "
            rb = p.add_run(bullet_char)
            set_run_font(rb, size=10.0, bold=True, color=PURPLE)
            add_formatted_runs(p, m_bul.group(2).strip(), size=10.2)
            i += 1
            continue

        # Numbered list (1. )
        m_num = re.match(r"^(\d+)\.\s+(.*)$", line.strip())
        if m_num:
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.70)
            p.paragraph_format.first_line_indent = Cm(-0.45)
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(3.5)
            p.paragraph_format.line_spacing = 1.35
            rn = p.add_run(f"{m_num.group(1)}. ")
            set_run_font(rn, size=10.2, bold=True, color=PURPLE)
            add_formatted_runs(p, m_num.group(2).strip(), size=10.2)
            i += 1
            continue

        # Standard paragraph (use LEFT when long file paths appear to avoid wide CJK stretching)
        p = doc.add_paragraph()
        has_long_token = bool(re.search(r"[A-Za-z0-9_./\\-]{22,}", line))
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT if has_long_token else WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(5.5)
        p.paragraph_format.line_spacing = 1.38
        add_formatted_runs(p, line.strip(), size=10.3)
        i += 1

    doc.save(str(DOCX_PATH))
    print("Built DOCX report:", DOCX_PATH)


if __name__ == "__main__":
    build_docx()
