# -*- coding: utf-8 -*-
"""Build formal Tsinghua-standard Chinese academic Word (.docx) report from Markdown."""

import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "report"
MD_PATH = REPORT_DIR / "清华大学西门周末排队系统仿真与优化研究报告.md"
DOCX_PATH = REPORT_DIR / "清华大学西门周末排队系统仿真与优化研究报告.docx"

BLACK = RGBColor(0x00, 0x00, 0x00)
DARK_GRAY = RGBColor(0x33, 0x33, 0x33)
HEADER_GRAY = RGBColor(0x55, 0x55, 0x55)

TEXT_WIDTH_CM = 15.8  # A4 21.0 - 2.7 (left) - 2.5 (right)
MATH_NS = 'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math" xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def set_run_font(run, cn_font="宋体", en_font="Times New Roman", size=11.0,
                 bold=False, italic=False, color=BLACK):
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
    rfonts.set(qn("w:cs"), en_font)


def insert_in_order(parent, elem, after_tags):
    idx = 0
    for i, child in enumerate(parent):
        local = child.tag.split("}")[-1]
        if local in after_tags:
            idx = i + 1
    parent.insert(idx, elem)


def set_first_line_indent_2chars(p, pt_val=22.0):
    pPr = p._p.get_or_add_pPr()
    ind = pPr.find(qn("w:ind"))
    if ind is None:
        ind = OxmlElement("w:ind")
        insert_in_order(pPr, ind, {
            "pStyle", "keepNext", "keepLines", "pageBreakBefore", "framePr",
            "widowControl", "numPr", "suppressLineNumbers", "pBdr", "shd",
            "tabs", "suppressAutoHyphens", "kinsoku", "wordWrap",
            "overflowPunct", "topLinePunct", "autoSpaceDE", "autoSpaceDN",
            "bidi", "adjustRightInd", "snapToGrid", "spacing"
        })
    ind.set(qn("w:firstLine"), str(int(round(pt_val * 20))))
    ind.set(qn("w:firstLineChars"), "200")


def set_hanging_indent(p, left_cm=0.75):
    p.paragraph_format.left_indent = Cm(left_cm)
    p.paragraph_format.first_line_indent = Cm(-left_cm)


def set_paragraph_border(p, top=None, bottom=None):
    pPr = p._p.get_or_add_pPr()
    parts = [f'<w:pBdr {nsdecls("w")}>']
    if top:
        val, sz, color, space = top
        parts.append(f'<w:top w:val="{val}" w:sz="{sz}" w:space="{space}" w:color="{color}"/>')
    if bottom:
        val, sz, color, space = bottom
        parts.append(f'<w:bottom w:val="{val}" w:sz="{sz}" w:space="{space}" w:color="{color}"/>')
    parts.append("</w:pBdr>")
    pBdr = parse_xml("".join(parts))
    insert_in_order(pPr, pBdr, {
        "pStyle", "keepNext", "keepLines", "pageBreakBefore", "framePr",
        "widowControl", "numPr", "suppressLineNumbers"
    })


def set_cell_margins(cell, top=55, bottom=55, left=85, right=85):
    tcPr = cell._tc.get_or_add_tcPr()
    existing = tcPr.find(qn("w:tcMar"))
    if existing is not None:
        tcPr.remove(existing)
    tcMar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def set_cell_width_dxa(cell, width_cm):
    dxa = int(round(width_cm * 567.0))
    tcPr = cell._tc.get_or_add_tcPr()
    existing = tcPr.find(qn("w:tcW"))
    if existing is not None:
        tcPr.remove(existing)
    tcW = OxmlElement("w:tcW")
    tcW.set(qn("w:w"), str(dxa))
    tcW.set(qn("w:type"), "dxa")
    insert_in_order(tcPr, tcW, {"cnfStyle"})


def set_cell_borders(cell, top="none", bottom="none", left="none", right="none"):
    tcPr = cell._tc.get_or_add_tcPr()
    existing = tcPr.find(qn("w:tcBorders"))
    if existing is not None:
        tcPr.remove(existing)
    def fmt(side, spec):
        if spec == "none":
            return f'<w:{side} w:val="none"/>'
        val, sz, color = spec
        return f'<w:{side} w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
    borders = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'{fmt("top", top)}{fmt("left", left)}{fmt("bottom", bottom)}{fmt("right", right)}'
        f'</w:tcBorders>'
    )
    insert_in_order(tcPr, borders, {"cnfStyle", "tcW", "gridSpan", "hMerge", "vMerge"})


def set_table_fixed_layout(table, col_widths_cm):
    tblPr = table._tbl.tblPr
    # Total width
    total_dxa = int(round(sum(col_widths_cm) * 567.0))
    existing_w = tblPr.find(qn("w:tblW"))
    if existing_w is not None:
        tblPr.remove(existing_w)
    tblW = OxmlElement("w:tblW")
    tblW.set(qn("w:w"), str(total_dxa))
    tblW.set(qn("w:type"), "dxa")
    insert_in_order(tblPr, tblW, {"tblStyle", "tblpPr", "tblOverlap", "bidiVisual", "tblStyleRowBandSize", "tblStyleColBandSize"})

    existing_lay = tblPr.find(qn("w:tblLayout"))
    if existing_lay is not None:
        tblPr.remove(existing_lay)
    lay = OxmlElement("w:tblLayout")
    lay.set(qn("w:type"), "fixed")
    insert_in_order(tblPr, lay, {
        "tblStyle", "tblpPr", "tblOverlap", "bidiVisual", "tblStyleRowBandSize",
        "tblStyleColBandSize", "tblW", "jc", "tblCellSpacing", "tblInd", "tblBorders", "shd"
    })

    # Rebuild tblGrid explicitly
    old_grid = table._tbl.find(qn("w:tblGrid"))
    if old_grid is not None:
        table._tbl.remove(old_grid)
    grid = OxmlElement("w:tblGrid")
    for w_cm in col_widths_cm:
        gc = OxmlElement("w:gridCol")
        gc.set(qn("w:w"), str(int(round(w_cm * 567.0))))
        grid.append(gc)
    table._tbl.insert(1, grid)


def set_three_line_table_borders(table):
    tblPr = table._tbl.tblPr
    existing = tblPr.find(qn("w:tblBorders"))
    if existing is not None:
        tblPr.remove(existing)
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'  <w:top w:val="single" w:sz="12" w:space="0" w:color="000000"/>'
        f'  <w:left w:val="none"/>'
        f'  <w:bottom w:val="single" w:sz="12" w:space="0" w:color="000000"/>'
        f'  <w:right w:val="none"/>'
        f'  <w:insideH w:val="none"/>'
        f'  <w:insideV w:val="none"/>'
        f'</w:tblBorders>'
    )
    insert_in_order(tblPr, borders, {
        "tblStyle", "tblpPr", "tblOverlap", "bidiVisual", "tblStyleRowBandSize",
        "tblStyleColBandSize", "tblW", "jc", "tblCellSpacing", "tblInd"
    })
    nrows = len(table.rows)
    if nrows >= 1:
        for cell in table.rows[0].cells:
            set_cell_borders(
                cell,
                top=("single", "12", "000000"),
                bottom=("single", "6" if nrows > 1 else "12", "000000"),
            )
    if nrows >= 2:
        for cell in table.rows[-1].cells:
            set_cell_borders(cell, bottom=("single", "12", "000000"))


def set_row_cant_split(row):
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:cantSplit"))


def set_row_header(row):
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))


def add_field(p, instr, size=9.5, en_font="Times New Roman", cn_font="宋体", color=BLACK):
    r_beg = p.add_run()
    set_run_font(r_beg, cn_font=cn_font, en_font=en_font, size=size, color=color)
    fc_beg = OxmlElement("w:fldChar")
    fc_beg.set(qn("w:fldCharType"), "begin")
    r_beg._r.append(fc_beg)

    r_ins = p.add_run()
    set_run_font(r_ins, cn_font=cn_font, en_font=en_font, size=size, color=color)
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = f" {instr} "
    r_ins._r.append(it)

    r_sep = p.add_run()
    set_run_font(r_sep, cn_font=cn_font, en_font=en_font, size=size, color=color)
    fc_sep = OxmlElement("w:fldChar")
    fc_sep.set(qn("w:fldCharType"), "separate")
    r_sep._r.append(fc_sep)

    r_val = p.add_run("1")
    set_run_font(r_val, cn_font=cn_font, en_font=en_font, size=size, color=color)

    r_end = p.add_run()
    set_run_font(r_end, cn_font=cn_font, en_font=en_font, size=size, color=color)
    fc_end = OxmlElement("w:fldChar")
    fc_end.set(qn("w:fldCharType"), "end")
    r_end._r.append(fc_end)


def set_section_page_num(section, fmt="decimal", start=None):
    sectPr = section._sectPr
    pgNumType = sectPr.find(qn("w:pgNumType"))
    if pgNumType is None:
        pgNumType = OxmlElement("w:pgNumType")
        sectPr.append(pgNumType)
    pgNumType.set(qn("w:fmt"), fmt)
    if start is not None:
        pgNumType.set(qn("w:start"), str(start))


def enable_update_fields_on_open(doc):
    settings = doc.settings.element
    if settings.find(qn("w:updateFields")) is None:
        uf = OxmlElement("w:updateFields")
        uf.set(qn("w:val"), "true")
        settings.append(uf)


def configure_page_margins(sec):
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.54)
    sec.bottom_margin = Cm(2.54)
    sec.left_margin = Cm(2.70)
    sec.right_margin = Cm(2.50)
    sec.header_distance = Cm(1.50)
    sec.footer_distance = Cm(1.60)


def setup_header_footer(sec, running_title):
    sec.header.is_linked_to_previous = False
    sec.footer.is_linked_to_previous = False
    hp = sec.header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    hp.paragraph_format.space_before = Pt(0)
    hp.paragraph_format.space_after = Pt(2)
    hrun = hp.add_run(running_title)
    set_run_font(hrun, cn_font="宋体", en_font="Times New Roman", size=8.5, color=HEADER_GRAY)
    set_paragraph_border(hp, bottom=("single", "4", "888888", "3"))

    fp = sec.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fp.paragraph_format.space_before = Pt(2)
    fp.paragraph_format.space_after = Pt(0)
    add_field(fp, "PAGE", size=9.5, color=BLACK)


def ensure_custom_style(doc, name, cn_font="宋体", en_font="Times New Roman", size=9.5,
                        bold=False, color=BLACK, align=WD_ALIGN_PARAGRAPH.LEFT):
    try:
        st = doc.styles[name]
    except KeyError:
        st = doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
    st.font.name = en_font
    st.font.size = Pt(size)
    st.font.bold = bold
    st.font.color.rgb = color
    st.paragraph_format.alignment = align
    st.paragraph_format.first_line_indent = Pt(0)
    rpr = st._element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts")
        rpr.insert(0, rf)
    rf.set(qn("w:ascii"), en_font)
    rf.set(qn("w:hAnsi"), en_font)
    rf.set(qn("w:eastAsia"), cn_font)
    return st


def configure_styles(doc):
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(11)
    normal.font.color.rgb = BLACK
    rpr = normal._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    rfonts.set(qn("w:ascii"), "Times New Roman")
    rfonts.set(qn("w:hAnsi"), "Times New Roman")
    rfonts.set(qn("w:eastAsia"), "宋体")

    for lvl, sz, sb, sa in (
        ("Heading 1", 15.0, 15, 7),
        ("Heading 2", 12.5, 11, 5),
        ("Heading 3", 11.0, 8, 3),
    ):
        st = doc.styles[lvl]
        st.font.name = "Times New Roman"
        st.font.size = Pt(sz)
        st.font.bold = True
        st.font.color.rgb = BLACK
        st.paragraph_format.space_before = Pt(sb)
        st.paragraph_format.space_after = Pt(sa)
        st.paragraph_format.keep_with_next = True
        st.paragraph_format.first_line_indent = Pt(0)
        st_rpr = st._element.get_or_add_rPr()
        st_rf = st_rpr.find(qn("w:rFonts"))
        if st_rf is None:
            st_rf = OxmlElement("w:rFonts")
            st_rpr.insert(0, st_rf)
        st_rf.set(qn("w:ascii"), "Times New Roman")
        st_rf.set(qn("w:hAnsi"), "Times New Roman")
        st_rf.set(qn("w:eastAsia"), "黑体")

    # Dedicated non-body styles so Word & officecli recognize captions, notes, equations, keywords cleanly
    ensure_custom_style(doc, "ReportCaption", cn_font="黑体", size=9.5, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    ensure_custom_style(doc, "ReportTableNote", cn_font="宋体", size=8.5, color=DARK_GRAY, align=WD_ALIGN_PARAGRAPH.LEFT)
    ensure_custom_style(doc, "ReportEquation", cn_font="宋体", size=10.5, align=WD_ALIGN_PARAGRAPH.LEFT)
    ensure_custom_style(doc, "ReportKeywords", cn_font="宋体", size=11.0, align=WD_ALIGN_PARAGRAPH.LEFT)
    ensure_custom_style(doc, "ReportCover", cn_font="宋体", size=11.5, align=WD_ALIGN_PARAGRAPH.CENTER)
    ensure_custom_style(doc, "ReportFrontTitle", cn_font="黑体", size=15.0, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    ensure_custom_style(doc, "ReportRef", cn_font="宋体", size=9.5, align=WD_ALIGN_PARAGRAPH.JUSTIFY)

    # Compact pure-black TOC styles so all 37 lines fit comfortably on ONE single TOC page
    for toc_name, cn_f, sz, bold, indent_cm, sb, sa in (
        ("TOC 1", "黑体", 10.0, True, 0.0, 2.0, 1.0),
        ("TOC 2", "宋体", 9.5, False, 0.60, 0.2, 0.2),
        ("TOC 3", "宋体", 9.0, False, 1.20, 0.0, 0.0),
    ):
        try:
            st = doc.styles[toc_name]
        except KeyError:
            st = doc.styles.add_style(toc_name, WD_STYLE_TYPE.PARAGRAPH)
        st.font.name = "Times New Roman"
        st.font.size = Pt(sz)
        st.font.bold = bold
        st.font.color.rgb = BLACK
        st.paragraph_format.left_indent = Cm(indent_cm)
        st.paragraph_format.space_before = Pt(sb)
        st.paragraph_format.space_after = Pt(sa)
        st.paragraph_format.line_spacing = 1.12
        st_rpr = st._element.get_or_add_rPr()
        st_rf = st_rpr.find(qn("w:rFonts"))
        if st_rf is None:
            st_rf = OxmlElement("w:rFonts")
            st_rpr.insert(0, st_rf)
        st_rf.set(qn("w:ascii"), "Times New Roman")
        st_rf.set(qn("w:hAnsi"), "Times New Roman")
        st_rf.set(qn("w:eastAsia"), cn_f)


def add_formatted_runs(p, text, size=11.0, cn_font="宋体", en_font="Times New Roman",
                       base_color=BLACK, base_bold=False, base_italic=False):
    """Parse **bold**, *italic*, `code`, and inline $math$ cleanly — all in pure black/gray."""
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r"\1", text)

    def _clean_math(m):
        s = m.group(1)
        s = re.sub(r"\\sqrt\{([^}]+)\}", r"√\1", s)
        s = re.sub(r"\\text\{([^}]+)\}", r"\1", s)
        s = re.sub(r"_\{([^}]+)\}", r"_\1", s)
        s = s.replace(r"\{", "{").replace(r"\}", "}")
        s = s.replace(r"\rho", "ρ").replace(r"\alpha", "α").replace(r"\beta", "β").replace(r"\mu", "μ")
        s = s.replace(r"\le", "≤").replace(r"\ge", "≥").replace(r"\times", "×")
        s = s.replace(r"\pm", "±").replace(r"\approx", "≈").replace(r"\in", "∈")
        s = s.replace(r"\%", "%").replace(r"\sqrt", "√").replace(r"\cdot", "·")
        return f"*{s}*"

    text = re.sub(r"\$([^$]+)\$", _clean_math, text)

    token_re = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)")
    pos = 0
    for m in token_re.finditer(text):
        if m.start() > pos:
            r = p.add_run(text[pos:m.start()])
            set_run_font(r, cn_font=cn_font, en_font=en_font, size=size,
                         bold=base_bold, italic=base_italic, color=base_color)
        tok = m.group(0)
        if tok.startswith("**") and tok.endswith("**"):
            inner = tok[2:-2].replace("`", "")
            r = p.add_run(inner)
            set_run_font(r, cn_font="黑体" if cn_font == "宋体" else cn_font, en_font=en_font,
                         size=size, bold=True, italic=base_italic, color=base_color)
        elif tok.startswith("`") and tok.endswith("`"):
            # Compact subtle Consolas (9.2pt in 11pt body, 8.2pt in 9pt tables)
            code_sz = max(size - 1.5, 8.0)
            r = p.add_run(tok[1:-1])
            set_run_font(r, cn_font="宋体", en_font="Consolas", size=code_sz,
                         bold=base_bold, italic=False, color=base_color)
        elif tok.startswith("*") and tok.endswith("*"):
            inner = tok[1:-1]
            sub_re = re.compile(r"([A-Za-zρμ])_([A-Za-z0-9.,]+)")
            spos = 0
            for sm in sub_re.finditer(inner):
                if sm.start() > spos:
                    r0 = p.add_run(inner[spos:sm.start()])
                    set_run_font(r0, cn_font=cn_font, en_font=en_font, size=size,
                                 bold=base_bold, italic=True, color=base_color)
                r_base = p.add_run(sm.group(1))
                set_run_font(r_base, cn_font=cn_font, en_font=en_font, size=size,
                             bold=base_bold, italic=True, color=base_color)
                r_sub = p.add_run(sm.group(2))
                set_run_font(r_sub, cn_font=cn_font, en_font=en_font, size=size,
                             bold=base_bold, italic=False, color=base_color)
                r_sub.font.subscript = True
                spos = sm.end()
            if spos < len(inner):
                # Keep digits/brackets/operators upright inside inline math, italicize variables
                chunk = inner[spos:]
                for seg in re.split(r"([A-Za-zρμ]+)", chunk):
                    if not seg:
                        continue
                    is_var = bool(re.fullmatch(r"[A-Za-zρμ]+", seg))
                    r = p.add_run(seg)
                    set_run_font(r, cn_font=cn_font, en_font=en_font, size=size,
                                 bold=base_bold, italic=is_var, color=base_color)
        pos = m.end()
    if pos < len(text):
        r = p.add_run(text[pos:])
        set_run_font(r, cn_font=cn_font, en_font=en_font, size=size,
                     bold=base_bold, italic=base_italic, color=base_color)


# ---------------- Native OOXML OMML Math Helpers ----------------
def _mr(text, italic=True):
    sty = "" if italic else '<m:sty m:val="p"/>'
    return (
        f'<m:r><m:rPr>{sty}</m:rPr>'
        f'<w:rPr><w:rFonts w:ascii="Cambria Math" w:hAnsi="Cambria Math"/><w:sz w:val="21"/><w:color w:val="000000"/></w:rPr>'
        f'<m:t xml:space="preserve">{text}</m:t></m:r>'
    )


def _msub(base_xml, sub_xml):
    return f"<m:sSub><m:e>{base_xml}</m:e><m:sub>{sub_xml}</m:sub></m:sSub>"


def _mfrac(num_xml, den_xml):
    return f"<m:f><m:num>{num_xml}</m:num><m:den>{den_xml}</m:den></m:f>"


def _mdelim(inner_xml, beg="(", end=")"):
    return f'<m:d><m:dPr><m:begChr m:val="{beg}"/><m:endChr m:val="{end}"/></m:dPr><m:e>{inner_xml}</m:e></m:d>'


def _mint(low_xml, high_xml, body_xml):
    return (
        f'<m:nary><m:naryPr><m:chr m:val="∫"/><m:limLoc m:val="subSup"/></m:naryPr>'
        f'<m:sub>{low_xml}</m:sub><m:sup>{high_xml}</m:sup><m:e>{body_xml}</m:e></m:nary>'
    )


def build_omml_xml(eq_key):
    """Return exact schema-valid native Word <m:oMath> XML for numbered display equations."""
    if eq_key == "1":
        # E[S_g] = p_norm [ (1 - p_fail) mu_g + p_fail mu_fail ] + p_rej * (39/82) * mu_rej
        lhs = _mr("E") + _mdelim(_msub(_mr("S"), _mr("g")), "[", "]")
        inner = (
            _mdelim(_mr("1", False) + _mr(" − ", False) + _msub(_mr("p"), _mr("fail", False)), "(", ")")
            + _msub(_mr("μ"), _mr("g"))
            + _mr(" + ", False)
            + _msub(_mr("p"), _mr("fail", False))
            + _msub(_mr("μ"), _mr("fail", False))
        )
        rhs = (
            _msub(_mr("p"), _mr("norm", False))
            + _mdelim(inner, "[", "]")
            + _mr(" + ", False)
            + _msub(_mr("p"), _mr("rej", False))
            + _mr(" · ", False)
            + _mfrac(_mr("39", False), _mr("82", False))
            + _msub(_mr("μ"), _mr("rej", False))
        )
        return f"<m:oMath {MATH_NS}>{lhs}{_mr(' = ', False)}{rhs}</m:oMath>"
    if eq_key == "2":
        # A_main = (1/60) int_0^T [J(t) - H(t)] dt,   A_gate = (1/60) int_0^T [H(t) - P(t) - R(t)] dt
        jt = _mr("J") + _mdelim(_mr("t"))
        ht = _mr("H") + _mdelim(_mr("t"))
        pt = _mr("P") + _mdelim(_mr("t"))
        rt = _mr("R") + _mdelim(_mr("t"))
        dt = _mr(" d", False) + _mr("t")
        eq_a = (
            _msub(_mr("A"), _mr("main", False))
            + _mr(" = ", False)
            + _mfrac(_mr("1", False), _mr("60", False))
            + _mint(_mr("0", False), _mr("T"), _mdelim(jt + _mr(" − ", False) + ht, "[", "]") + dt)
        )
        eq_b = (
            _msub(_mr("A"), _mr("gate", False))
            + _mr(" = ", False)
            + _mfrac(_mr("1", False), _mr("60", False))
            + _mint(_mr("0", False), _mr("T"), _mdelim(ht + _mr(" − ", False) + pt + _mr(" − ", False) + rt, "[", "]") + dt)
        )
        return f"<m:oMath {MATH_NS}>{eq_a}{_mr(',    ', False)}{eq_b}</m:oMath>"
    return None


def add_equation_block(doc, raw_eq):
    """Single-line centered native Word OMML equation with flush-right equation number."""
    m_num = re.search(r"\((\d+)\)\s*$", raw_eq.strip())
    eq_key = m_num.group(1) if m_num else ""
    eq_num = f"({eq_key})" if eq_key else ""

    p = doc.add_paragraph(style="ReportEquation")
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.25
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.tab_stops.add_tab_stop(Cm(TEXT_WIDTH_CM / 2.0), WD_TAB_ALIGNMENT.CENTER)
    p.paragraph_format.tab_stops.add_tab_stop(Cm(TEXT_WIDTH_CM), WD_TAB_ALIGNMENT.RIGHT)

    r_t1 = p.add_run("\t")
    set_run_font(r_t1, size=10.5)
    omml_str = build_omml_xml(eq_key)
    if omml_str:
        p._p.append(parse_xml(omml_str))
    else:
        body = raw_eq[:m_num.start()].strip() if m_num else raw_eq.strip()
        add_formatted_runs(p, f"${body}$", size=10.5, cn_font="宋体", en_font="Times New Roman", base_color=BLACK)
    if eq_num:
        r_t2 = p.add_run(f"\t{eq_num}")
        set_run_font(r_t2, cn_font="宋体", en_font="Times New Roman", size=10.5, color=BLACK)


def add_cover_page(doc, title_cn, meta_lines):
    p_univ = doc.add_paragraph(style="ReportCover")
    p_univ.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_univ.paragraph_format.space_before = Pt(34)
    p_univ.paragraph_format.space_after = Pt(10)
    r = p_univ.add_run("清 华 大 学")
    set_run_font(r, cn_font="宋体", en_font="Times New Roman", size=22, bold=True, color=BLACK)

    p_course = doc.add_paragraph(style="ReportCover")
    p_course.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_course.paragraph_format.space_before = Pt(0)
    p_course.paragraph_format.space_after = Pt(16)
    r = p_course.add_run("《数据建模与仿真分析》课程研究报告")
    set_run_font(r, cn_font="黑体", en_font="Times New Roman", size=14, bold=True, color=BLACK)
    set_paragraph_border(p_course, bottom=("double", "6", "000000", "10"))

    p_title = doc.add_paragraph(style="ReportCover")
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(60)
    p_title.paragraph_format.space_after = Pt(14)
    p_title.paragraph_format.line_spacing = 1.4
    r = p_title.add_run(title_cn)
    set_run_font(r, cn_font="黑体", en_font="Times New Roman", size=21, bold=True, color=BLACK)

    en_title = ""
    kv_rows = []
    for ln in meta_lines:
        if ln.startswith("EN:"):
            en_title = ln[3:].strip()
        elif "｜" in ln:
            k, v = ln.split("｜", 1)
            kv_rows.append((k.strip(), v.strip()))

    if en_title:
        p_en = doc.add_paragraph(style="ReportCover")
        p_en.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_en.paragraph_format.space_before = Pt(0)
        p_en.paragraph_format.space_after = Pt(64)
        p_en.paragraph_format.line_spacing = 1.3
        r = p_en.add_run(en_title)
        set_run_font(r, cn_font="宋体", en_font="Times New Roman", size=11.5, color=DARK_GRAY)

    if kv_rows:
        col_ws = [3.0, 11.4]
        tbl = doc.add_table(rows=len(kv_rows), cols=2)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False
        set_table_fixed_layout(tbl, col_ws)
        tblPr = tbl._tbl.tblPr
        tblPr.append(parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            f'<w:top w:val="none"/><w:left w:val="none"/><w:bottom w:val="none"/>'
            f'<w:right w:val="none"/><w:insideH w:val="none"/><w:insideV w:val="none"/>'
            f'</w:tblBorders>'
        ))
        for idx, (k, v) in enumerate(kv_rows):
            row = tbl.rows[idx]
            set_row_cant_split(row)
            c0, c1 = row.cells[0], row.cells[1]
            set_cell_width_dxa(c0, col_ws[0])
            set_cell_width_dxa(c1, col_ws[1])
            set_cell_margins(c0, top=115, bottom=95, left=40, right=80)
            set_cell_margins(c1, top=115, bottom=95, left=90, right=40)
            set_cell_borders(c1, bottom=("single", "4", "333333"))
            p0 = c0.paragraphs[0]
            p0.style = "ReportCover"
            p0.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            p0.paragraph_format.space_before = Pt(0)
            p0.paragraph_format.space_after = Pt(0)
            r0 = p0.add_run(f"{k}：")
            set_run_font(r0, cn_font="黑体", en_font="Times New Roman", size=11.0, color=BLACK)
            p1 = c1.paragraphs[0]
            p1.style = "ReportCover"
            p1.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p1.paragraph_format.space_before = Pt(0)
            p1.paragraph_format.space_after = Pt(0)
            r1 = p1.add_run(v)
            set_run_font(r1, cn_font="宋体", en_font="Times New Roman", size=11.0, color=BLACK)

    p_foot = doc.add_paragraph(style="ReportCover")
    p_foot.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_foot.paragraph_format.space_before = Pt(96)
    p_foot.paragraph_format.space_after = Pt(0)
    r = p_foot.add_run("二〇二六年十二月　·　北京")
    set_run_font(r, cn_font="宋体", en_font="Times New Roman", size=12, color=BLACK)


def add_toc_page(doc):
    p_h = doc.add_paragraph(style="ReportFrontTitle")
    p_h.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_h.paragraph_format.page_break_before = True
    p_h.paragraph_format.space_before = Pt(4)
    p_h.paragraph_format.space_after = Pt(10)
    p_h.paragraph_format.keep_with_next = True
    r = p_h.add_run("目　录")
    set_run_font(r, cn_font="黑体", en_font="Times New Roman", size=15, bold=True, color=BLACK)

    p_toc = doc.add_paragraph(style="TOC 2")
    p_toc.paragraph_format.space_before = Pt(0)
    p_toc.paragraph_format.space_after = Pt(0)
    p_toc.paragraph_format.left_indent = Pt(0)
    add_field(p_toc, 'TOC \\o "1-2" \\h \\z \\u', size=10.0, color=BLACK)


def add_image_block(doc, img_rel_path, alt_text, max_width_cm=14.8, max_height_cm=9.6):
    img_path = REPORT_DIR / img_rel_path
    with Image.open(img_path) as im:
        w_px, h_px = im.size
    ratio = w_px / h_px
    width_cm = min(max_width_cm, max_height_cm * ratio)
    p = doc.add_paragraph(style="ReportCaption")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    run = p.add_run()
    inline_shape = run.add_picture(str(img_path), width=Cm(width_cm))
    doc_pr = inline_shape._inline.docPr
    doc_pr.set("descr", alt_text or img_path.stem)
    doc_pr.set("title", alt_text or img_path.stem)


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


def compute_smart_col_widths(rows_text, font_size):
    """Compute column widths in cm that protect headers and unbroken ASCII tokens from ugly single-char wraps."""
    ncols = len(rows_text[0])

    def token_width_cm(text, is_header=False):
        clean = re.sub(r"[*`$]", "", text)
        clean = re.sub(r"\\text\{([^}]+)\}", r"\1", clean)
        clean = re.sub(r"_\{([^}]+)\}", r"\1", clean)
        scale = font_size / 9.5
        if is_header:
            return sum(0.35 if ord(ch) > 127 else 0.19 for ch in clean) * scale + 0.42
        return sum(0.32 if ord(ch) > 127 else 0.175 for ch in clean) * scale + 0.36

    def longest_ascii_cm(text):
        tokens = re.findall(r"[A-Za-z0-9_./\\\-±]+", re.sub(r"[*`$]", "", text))
        if not tokens:
            return 0.0
        mx = max(len(t) for t in tokens)
        return mx * 0.175 * (font_size / 9.0) + 0.40

    header_w = [token_width_cm(rows_text[0][c], is_header=True) for c in range(ncols)]
    body_max = [max(token_width_cm(r[c]) for r in rows_text[1:]) for c in range(ncols)]
    ascii_floor = [max(longest_ascii_cm(r[c]) for r in rows_text) for c in range(ncols)]

    # Target ideal width per column: protect single-line headers when reasonable, plus body content weight
    raw = []
    for c in range(ncols):
        # Cap huge prose columns so they wrap smoothly while keeping compact/header columns crisp
        b_cap = min(body_max[c], 7.8)
        h_need = min(header_w[c], 3.8)
        a_need = min(ascii_floor[c], 5.4)
        raw.append(max(h_need, a_need, min(b_cap, max(h_need * 1.4, 2.2))))

    # Normalize to exact TEXT_WIDTH_CM, giving surplus proportionally to long-text columns
    s = sum(raw)
    if s > TEXT_WIDTH_CM:
        widths = [w * TEXT_WIDTH_CM / s for w in raw]
    else:
        surplus = TEXT_WIDTH_CM - s
        extra_weights = [max(body_max[c] - raw[c], 0.3) for c in range(ncols)]
        ew_sum = sum(extra_weights)
        widths = [raw[c] + surplus * extra_weights[c] / ew_sum for c in range(ncols)]
    return widths


def add_three_line_table(doc, rows_text, alignments):
    ncols = len(rows_text[0])
    nrows = len(rows_text)
    font_size = 8.5 if ncols >= 7 else (8.8 if ncols >= 5 else 9.2)
    col_widths = compute_smart_col_widths(rows_text, font_size)

    tbl = doc.add_table(rows=nrows, cols=ncols)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_table_fixed_layout(tbl, col_widths)
    set_three_line_table_borders(tbl)

    # Prevent orphaned headers and single-row widows:
    # - Tables with <= 11 rows stay completely intact on one page
    # - Longer tables keep header + first 2 rows together, and last 2 rows together
    keep_all = nrows <= 11

    for r_idx, row_vals in enumerate(rows_text):
        row = tbl.rows[r_idx]
        set_row_cant_split(row)
        if r_idx == 0:
            set_row_header(row)
        keep_next_row = (
            (keep_all and r_idx < nrows - 1)
            or (not keep_all and r_idx in (0, 1, nrows - 2))
        )
        for c_idx, cell_text in enumerate(row_vals):
            cell = row.cells[c_idx]
            set_cell_width_dxa(cell, col_widths[c_idx])
            align = alignments[c_idx] if c_idx < len(alignments) else "left"
            # Extra right padding on right-aligned numeric columns when followed by a left-aligned text column
            next_align = alignments[c_idx + 1] if c_idx + 1 < len(alignments) else "left"
            r_pad = 150 if (align == "right" and next_align == "left" and c_idx + 1 < ncols) else 75
            set_cell_margins(cell, top=60 if r_idx == 0 else 46,
                             bottom=60 if r_idx == 0 else 46, left=75, right=r_pad)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.15
            p.paragraph_format.first_line_indent = Pt(0)
            p.paragraph_format.keep_with_next = keep_next_row
            if align == "right":
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            elif align == "center":
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            else:
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT

            if r_idx == 0:
                add_formatted_runs(p, cell_text, size=font_size, cn_font="黑体",
                                   en_font="Times New Roman", base_color=BLACK, base_bold=True)
            else:
                add_formatted_runs(p, cell_text, size=font_size, cn_font="宋体",
                                   en_font="Times New Roman", base_color=BLACK)


def refresh_with_word(docx_path):
    """Use installed Microsoft Word to style TOC onto one compact page and evaluate all fields."""
    try:
        import win32com.client
        word = win32com.client.DispatchEx("Word.Application")
        word.Visible = False
        word.DisplayAlerts = 0
        try:
            doc = word.Documents.Open(str(docx_path.resolve()))
            for toc in doc.TablesOfContents:
                toc.Update()
            # Enforce compact pure-black single-page TOC styling directly in Word's built-in TOC styles
            for style_id, cn_f, sz, bold, sb, sa, ind_pt in (
                (-20, "黑体", 9.5, True, 2.0, 0.5, 0.0),   # wdStyleTOC1 = -20
                (-21, "宋体", 9.0, False, 0.0, 0.0, 16.0), # wdStyleTOC2 = -21
            ):
                try:
                    st = doc.Styles(style_id)
                    st.Font.Name = "Times New Roman"
                    st.Font.NameFarEast = cn_f
                    st.Font.Size = sz
                    st.Font.Bold = bold
                    st.Font.Color = 0
                    st.ParagraphFormat.SpaceBefore = sb
                    st.ParagraphFormat.SpaceAfter = sa
                    st.ParagraphFormat.LineSpacingRule = 4  # wdLineSpaceExactly
                    st.ParagraphFormat.LineSpacing = 14.2 if bold else 13.4
                    st.ParagraphFormat.LeftIndent = ind_pt
                except Exception:
                    pass
            for toc in doc.TablesOfContents:
                toc.UpdatePageNumbers()
            doc.Fields.Update()
            for sec in doc.Sections:
                for hdr in (sec.Headers(1), sec.Footers(1)):
                    hdr.Range.Fields.Update()
            doc.Repaginate()
            for toc in doc.TablesOfContents:
                toc.UpdatePageNumbers()
            doc.Save()
            pages = doc.ComputeStatistics(2)
            doc.Close(False)
            print(f"Word COM refreshed TOC & fields cleanly ({pages} pages total).")
        finally:
            word.Quit()
    except Exception as exc:
        print(f"Warning: Word COM field refresh skipped ({exc}); updateFields=true is set.")


def build_docx():
    lines = MD_PATH.read_text(encoding="utf-8").splitlines()
    doc = Document()
    configure_styles(doc)
    enable_update_fields_on_open(doc)

    # Section 1: Cover page (no header/footer)
    sec1 = doc.sections[0]
    configure_page_margins(sec1)

    running_title = "清华大学西门周末入校排队系统离散事件仿真与通道优化研究"
    title_cn = running_title
    meta_lines = []

    i = 0
    n = len(lines)
    while i < n:
        ln = lines[i].strip()
        if not ln:
            i += 1
            continue
        if ln.startswith("# "):
            title_cn = ln[2:].strip()
            i += 1
            continue
        if ln.startswith("> "):
            meta_lines.append(ln[2:].strip())
            i += 1
            continue
        break

    add_cover_page(doc, title_cn, meta_lines)

    # Section 2: Front matter (Abstract + TOC, Roman numerals I, II)
    sec2 = doc.add_section(WD_SECTION.NEW_PAGE)
    configure_page_margins(sec2)
    setup_header_footer(sec2, running_title)
    set_section_page_num(sec2, fmt="upperRoman", start=1)

    in_abstract = False
    in_references = False
    body_started = False
    just_finished_table = False

    while i < n:
        line = lines[i].rstrip()
        stripped = line.strip()

        if not stripped or stripped == "---":
            i += 1
            continue

        # Level-1 heading (## )
        if stripped.startswith("## "):
            heading_text = stripped[3:].strip()
            if heading_text in ("摘要", "摘　要"):
                in_abstract = True
                in_references = False
                p = doc.add_paragraph(style="ReportFrontTitle")
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.space_before = Pt(4)
                p.paragraph_format.space_after = Pt(12)
                p.paragraph_format.keep_with_next = True
                r = p.add_run("摘　要")
                set_run_font(r, cn_font="黑体", en_font="Times New Roman", size=15, bold=True, color=BLACK)
                i += 1
                continue

            if in_abstract and not body_started:
                add_toc_page(doc)
                sec3 = doc.add_section(WD_SECTION.NEW_PAGE)
                configure_page_margins(sec3)
                setup_header_footer(sec3, running_title)
                set_section_page_num(sec3, fmt="decimal", start=1)
                in_abstract = False
                body_started = True

            in_references = heading_text.startswith("参考文献")
            p = doc.add_heading(level=1)
            p.paragraph_format.page_break_before = heading_text.startswith("附录 A")
            p.paragraph_format.space_before = Pt(15 if not p.paragraph_format.page_break_before else 4)
            p.paragraph_format.space_after = Pt(7)
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.first_line_indent = Pt(0)
            r = p.add_run(heading_text)
            set_run_font(r, cn_font="黑体", en_font="Times New Roman", size=15, bold=True, color=BLACK)
            just_finished_table = False
            i += 1
            continue

        # Level-2 heading (### )
        if stripped.startswith("### "):
            p = doc.add_heading(level=2)
            p.paragraph_format.space_before = Pt(11)
            p.paragraph_format.space_after = Pt(5)
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.first_line_indent = Pt(0)
            r = p.add_run(stripped[4:].strip())
            set_run_font(r, cn_font="黑体", en_font="Times New Roman", size=12.5, bold=True, color=BLACK)
            just_finished_table = False
            i += 1
            continue

        # Level-3 heading (#### )
        if stripped.startswith("#### "):
            p = doc.add_heading(level=3)
            p.paragraph_format.space_before = Pt(8)
            p.paragraph_format.space_after = Pt(3)
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.first_line_indent = Pt(0)
            r = p.add_run(stripped[5:].strip())
            set_run_font(r, cn_font="黑体", en_font="Times New Roman", size=11.0, bold=True, color=BLACK)
            just_finished_table = False
            i += 1
            continue

        # Table caption above table (**表 N ...**)
        m_tcap = re.match(r"^\*\*(表\s*[A-Z0-9\-]+.*)\*\*$", stripped)
        if m_tcap:
            p = doc.add_paragraph(style="ReportCaption")
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(9)
            p.paragraph_format.space_after = Pt(4)
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.first_line_indent = Pt(0)
            add_formatted_runs(p, m_tcap.group(1), size=9.5, cn_font="黑体",
                               en_font="Times New Roman", base_color=BLACK, base_bold=True)
            just_finished_table = False
            i += 1
            continue

        # Standalone image ![alt](path)
        m_img = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", stripped)
        if m_img:
            alt_text, rel_path = m_img.group(1), m_img.group(2)
            max_h = 9.0 if "input_analyzer" in rel_path else 9.4
            if "timer_tool" in rel_path:
                max_h = 7.2
            elif "output" in rel_path:
                max_h = 8.2
            max_w = 10.4 if "input_analyzer" in rel_path else 15.2
            add_image_block(doc, rel_path, alt_text=alt_text, max_width_cm=max_w, max_height_cm=max_h)
            just_finished_table = False
            i += 1
            continue

        # Figure caption below image (*图 N ...*)
        if stripped.startswith("*图") and stripped.endswith("*"):
            p = doc.add_paragraph(style="ReportCaption")
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(9)
            p.paragraph_format.line_spacing = 1.2
            p.paragraph_format.first_line_indent = Pt(0)
            add_formatted_runs(p, stripped[1:-1], size=9.5, cn_font="黑体",
                               en_font="Times New Roman", base_color=BLACK, base_bold=False, base_italic=False)
            just_finished_table = False
            i += 1
            continue

        # Display equation ($$ ... $$)
        if stripped.startswith("$$") and stripped.endswith("$$") and len(stripped) > 4:
            add_equation_block(doc, stripped[2:-2])
            just_finished_table = False
            i += 1
            continue

        # Markdown Table
        if stripped.startswith("|") and i + 1 < n and re.match(r"^\|[\s:\-|]+\|$", lines[i + 1].strip()):
            header = [c.strip() for c in stripped.strip("|").split("|")]
            aligns = parse_alignments(lines[i + 1])
            rows = [header]
            i += 2
            while i < n and lines[i].strip().startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            add_three_line_table(doc, rows, aligns)
            just_finished_table = True
            continue

        # Table note immediately after a table (注：...)
        if stripped.startswith("注：") and just_finished_table:
            p = doc.add_paragraph(style="ReportTableNote")
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after = Pt(8)
            p.paragraph_format.line_spacing = 1.22
            p.paragraph_format.first_line_indent = Pt(0)
            add_formatted_runs(p, stripped, size=8.5, cn_font="宋体",
                               en_font="Times New Roman", base_color=DARK_GRAY)
            just_finished_table = False
            i += 1
            continue

        # References entry ([1] ...)
        if in_references and re.match(r"^\[\d+\]", stripped):
            p = doc.add_paragraph(style="ReportRef")
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            set_hanging_indent(p, left_cm=0.75)
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(3)
            p.paragraph_format.line_spacing = 1.28
            add_formatted_runs(p, stripped, size=9.5, cn_font="宋体",
                               en_font="Times New Roman", base_color=BLACK)
            just_finished_table = False
            i += 1
            continue

        # Keywords line in Abstract
        if stripped.startswith("**关键词**"):
            p = doc.add_paragraph(style="ReportKeywords")
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(11)
            p.paragraph_format.space_after = Pt(4)
            p.paragraph_format.line_spacing = 1.35
            p.paragraph_format.first_line_indent = Pt(0)
            add_formatted_runs(p, stripped, size=11.0, cn_font="宋体",
                               en_font="Times New Roman", base_color=BLACK)
            just_finished_table = False
            i += 1
            continue

        # Numbered list (1. )
        m_num = re.match(r"^(\d+)\.\s+(.*)$", stripped)
        if m_num:
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.left_indent = Cm(0.75)
            p.paragraph_format.first_line_indent = Cm(-0.45)
            p.paragraph_format.space_before = Pt(4 if just_finished_table else 1.5)
            p.paragraph_format.space_after = Pt(3)
            p.paragraph_format.line_spacing = 1.36
            rn = p.add_run(f"（{m_num.group(1)}）")
            set_run_font(rn, cn_font="宋体", en_font="Times New Roman", size=11.0, color=BLACK)
            add_formatted_runs(p, m_num.group(2).strip(), size=11.0)
            just_finished_table = False
            i += 1
            continue

        # Standard formal academic body paragraph (2-char CJK first-line indent)
        p = doc.add_paragraph()
        has_long_token = bool(re.search(r"[A-Za-z0-9_./\\-]{24,}", stripped))
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT if has_long_token else WD_ALIGN_PARAGRAPH.JUSTIFY
        set_first_line_indent_2chars(p, pt_val=22.0)
        p.paragraph_format.space_before = Pt(6 if just_finished_table else 0)
        p.paragraph_format.space_after = Pt(3.0)
        p.paragraph_format.line_spacing = 1.36
        add_formatted_runs(p, stripped, size=11.0)
        just_finished_table = False
        i += 1

    doc.save(str(DOCX_PATH))
    print("Built formal DOCX report:", DOCX_PATH)
    refresh_with_word(DOCX_PATH)


if __name__ == "__main__":
    build_docx()
