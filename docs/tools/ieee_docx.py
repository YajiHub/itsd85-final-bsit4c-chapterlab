"""Turn the LibreOffice paper docx into an IEEE style two column Word file (A4)."""
import copy
import sys

import docx
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt

src, dst = sys.argv[1], sys.argv[2]
d = docx.Document(src)
TNR = "Times New Roman"
COL_W = Mm((210 - 2 * 14.32 - 4.22) / 2)


def set_font(run, size=None, bold=None, italic=None, smallcaps=None):
    run.font.name = TNR
    rpr = run._element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.insert(0, fonts)
    for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        fonts.set(qn(a), TNR)
    if size:
        run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if italic is not None:
        run.font.italic = italic
    if smallcaps is not None:
        run.font.small_caps = smallcaps


def fmt(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, before=0, after=0, indent=None, line=1.0):
    pf = p.paragraph_format
    pf.alignment = align
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.first_line_indent = indent
    pf.line_spacing = line


# page setup, IEEE A4
sec = d.sections[0]
sec.page_width, sec.page_height = Mm(210), Mm(297)
sec.top_margin, sec.bottom_margin = Mm(19), Mm(43)
sec.left_margin = sec.right_margin = Mm(14.32)

for st in d.styles:
    try:
        st.font.name = TNR
    except Exception:
        pass

paras = d.paragraphs
in_refs = False
for i, p in enumerate(paras):
    style = p.style.name
    text = p.text.strip()
    if style == "Heading 1":
        fmt(p, WD_ALIGN_PARAGRAPH.CENTER, 0, 6)
        for r in p.runs:
            set_font(r, 24, bold=False)
    elif i == 1:
        fmt(p, WD_ALIGN_PARAGRAPH.CENTER, 0, 12)
        for r in p.runs:
            set_font(r, 10)
        if p.runs:
            p.runs[0].font.size = Pt(11)
    elif style.startswith("Body Text.abstract") or style.startswith("Body Text.keywords"):
        fmt(p, after=8)
        for r in p.runs:
            set_font(r, 9, bold=True)
    elif style == "Heading 2":
        in_refs = text.lower().startswith("references")
        fmt(p, WD_ALIGN_PARAGRAPH.CENTER, 10, 5)
        p.paragraph_format.keep_with_next = True
        for r in p.runs:
            set_font(r, 10, bold=False, italic=False, smallcaps=True)
    elif style == "Heading 3":
        fmt(p, WD_ALIGN_PARAGRAPH.LEFT, 8, 3)
        p.paragraph_format.keep_with_next = True
        for r in p.runs:
            set_font(r, 10, bold=False, italic=True)
    elif "caption" in style:
        fmt(p, WD_ALIGN_PARAGRAPH.CENTER, 4, 10)
        for r in p.runs:
            set_font(r, 8)
    elif in_refs:
        fmt(p, WD_ALIGN_PARAGRAPH.LEFT, 0, 2)
        from docx.text.run import Run
        for r in p._element.iter(qn("w:r")):
            set_font(Run(r, p), 8)
    else:
        has_img = bool(p._element.findall(".//" + qn("w:drawing")))
        if has_img:
            fmt(p, WD_ALIGN_PARAGRAPH.CENTER, 10, 2)
        else:
            numbered = p._element.find(".//" + qn("w:numPr")) is not None
            fmt(p, after=0, indent=None if numbered else Mm(3.5), line=1.15)
        for r in p.runs:
            set_font(r, 10)

# images to column width; very wide figures span the page
FULL_W = Mm(210 - 2 * 14.32)
wide_paras = []
for s in d.inline_shapes:
    ratio = s.height / s.width
    w = FULL_W if ratio < 0 else COL_W
    s.width = w
    s.height = int(w * ratio)
    if ratio < 0:
        el = s._inline
        while el.tag != qn("w:p"):
            el = el.getparent()
        wide_paras.append(el)

# tables: small font, fit column
for t in d.tables:
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = True
    tblPr = t._tbl.tblPr
    w = tblPr.find(qn("w:tblW"))
    if w is None:
        w = OxmlElement("w:tblW")
        tblPr.append(w)
    w.set(qn("w:type"), "pct")
    w.set(qn("w:w"), "5000")
    grid = t._tbl.tblGrid
    ncols = len(grid.findall(qn("w:gridCol")))
    for gc in grid.findall(qn("w:gridCol")):
        gc.set(qn("w:w"), str(int(COL_W.twips / ncols)))
    for row in t.rows:
        for c in row.cells:
            tcw = c._tc.get_or_add_tcPr().find(qn("w:tcW"))
            if tcw is not None:
                tcw.set(qn("w:type"), "auto")
                tcw.set(qn("w:w"), "0")
            for p in c.paragraphs:
                fmt(p, WD_ALIGN_PARAGRAPH.LEFT)
                for r in p.runs:
                    set_font(r, 8)

# continuous section break after the author block: title single column, rest in two columns
body_sect = sec._sectPr
first = copy.deepcopy(body_sect)
for el in first.findall(qn("w:cols")):
    first.remove(el)
cols1 = OxmlElement("w:cols")
cols1.set(qn("w:num"), "1")
first.append(cols1)
paras[1]._element.get_or_add_pPr().append(first)

for el in body_sect.findall(qn("w:cols")):
    body_sect.remove(el)
cols2 = OxmlElement("w:cols")
cols2.set(qn("w:num"), "2")
cols2.set(qn("w:space"), str(int(Mm(4.22).twips)))
body_sect.append(cols2)
typ = body_sect.find(qn("w:type"))
if typ is None:
    typ = OxmlElement("w:type")
    body_sect.insert(0, typ)
typ.set(qn("w:val"), "continuous")

def sect(ncols):
    sp = copy.deepcopy(body_sect)
    for el in sp.findall(qn("w:cols")):
        sp.remove(el)
    c = OxmlElement("w:cols")
    c.set(qn("w:num"), str(ncols))
    c.set(qn("w:space"), str(int(Mm(4.22).twips)))
    sp.append(c)
    return sp


def ppr(el):
    pp = el.find(qn("w:pPr"))
    if pp is None:
        pp = OxmlElement("w:pPr")
        el.insert(0, pp)
    return pp


for el in wide_paras:
    prev = el.getprevious()
    ppr(prev).append(sect(2))  # close the two column run before the figure
    cap = el.getnext()  # caption paragraph ends the one column run
    ppr(cap).append(sect(1))

d.save(dst)
print("saved", dst)
