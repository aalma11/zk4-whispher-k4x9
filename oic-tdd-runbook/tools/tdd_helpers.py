"""Helper library for building the TDD with python-docx on the base template.

    import tdd_helpers as T
    T.new_document('../templates/tdd_base.docx')
    T.h1('1. Document Purpose'); T.para('...', indent_first=True); T.table([...], [...], [...])
    T.fig('/path/fig.png', 6.5, 'caption')       # numbered figure
    T.save('out.docx')

Requires: python-docx  (pip install python-docx)
"""
import copy, re, os
from docx import Document
from docx.shared import Pt, Inches, RGBColor, Emu
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.enum.section import WD_SECTION, WD_ORIENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

NAVY, BAND, GREY_TXT = '1F3864', 'D9E1F2', '7F7F7F'
doc = None
numbering = None
ABSTRACT_NUMBER = None
FIG = ''

def new_document(base_docx, fig_dir=''):
    """Open the base template (styles, numbering, page setup) and clear its body."""
    global doc, numbering, ABSTRACT_NUMBER, FIG
    FIG = fig_dir
    doc = Document(base_docx)
    body = doc.element.body
    for el in list(body):
        if el.tag != qn('w:sectPr'):
            body.remove(el)
    for rid, rel in list(doc.part.rels.items()):
        if rel.reltype.endswith('/image'):
            doc.part.rels.pop(rid)
    numbering = doc.part.numbering_part.element
    def abstract_of(num_id):
        for n in numbering.findall(qn('w:num')):
            if n.get(qn('w:numId')) == str(num_id):
                return n.find(qn('w:abstractNumId')).get(qn('w:val'))
    ABSTRACT_NUMBER = abstract_of(5)                  # the 'List Number' style uses numId 5
    return doc

def new_num_id():
    ids = [int(n.get(qn('w:numId'))) for n in numbering.findall(qn('w:num'))]
    nid = max(ids) + 1
    num = OxmlElement('w:num'); num.set(qn('w:numId'), str(nid))
    a = OxmlElement('w:abstractNumId'); a.set(qn('w:val'), ABSTRACT_NUMBER); num.append(a)
    ov = OxmlElement('w:lvlOverride'); ov.set(qn('w:ilvl'), '0')
    so = OxmlElement('w:startOverride'); so.set(qn('w:val'), '1'); ov.append(so); num.append(ov)
    tail = numbering.find(qn('w:numIdMacAtCleanup'))
    if tail is not None: tail.addprevious(num)
    else: numbering.append(num)
    return nid

def save(path, title=None):
    if title: doc.core_properties.title = title
    doc.save(path)

# ---------- helpers ----------
def run(p, text, size=10, bold=False, italic=False, color=None, font=None):
    r = p.add_run(text)
    r.font.size = Pt(size); r.bold = bold; r.italic = italic
    if color: r.font.color.rgb = RGBColor.from_string(color)
    if font:
        r.font.name = font
        r._element.rPr.rFonts.set(qn('w:hAnsi'), font)
        r._element.rPr.rFonts.set(qn('w:cs'), font)
    return r

def para(text='', size=10, bold=False, italic=False, color=None, align=None, indent_first=False, after=None, keep=False):
    p = doc.add_paragraph()
    if text: run(p, text, size, bold, italic, color)
    if align: p.alignment = align
    if indent_first: p.paragraph_format.first_line_indent = Emu(457200)
    if after is not None: p.paragraph_format.space_after = Pt(after)
    if keep: p.paragraph_format.keep_with_next = True
    return p

def rich(parts, size=10, style=None):
    """parts: list of (text, bold) tuples in a single paragraph"""
    p = doc.add_paragraph(style=style) if style else doc.add_paragraph()
    for t, b in parts: run(p, t, size, bold=b)
    return p

def h1(t): return doc.add_paragraph(t, style='Heading 1')
def h2(t): return doc.add_paragraph(t, style='Heading 2')
def label(t): return para(t, bold=True, keep=True, after=4)

def bullets(items):
    for it in items:
        p = doc.add_paragraph(style='List Bullet')
        if isinstance(it, tuple): run(p, it[0], bold=True); run(p, it[1])
        else: run(p, it)

def numbered(items):
    nid = new_num_id()
    for it in items:
        p = doc.add_paragraph(style='List Number')
        pPr = p._p.get_or_add_pPr()
        numPr = OxmlElement('w:numPr')
        il = OxmlElement('w:ilvl'); il.set(qn('w:val'), '0'); numPr.append(il)
        ni = OxmlElement('w:numId'); ni.set(qn('w:val'), str(nid)); numPr.append(ni)
        pPr.append(numPr)
        if it is not items[-1]: p.paragraph_format.keep_with_next = True
        if isinstance(it, tuple): run(p, it[0], bold=True); run(p, it[1])
        else: run(p, it)

def shade(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    for old in tcPr.findall(qn('w:shd')): tcPr.remove(old)
    shd = OxmlElement('w:shd'); shd.set(qn('w:val'), 'clear'); shd.set(qn('w:color'), 'auto'); shd.set(qn('w:fill'), fill)
    tcPr.append(shd)

def set_width(cell, inches):
    tcPr = cell._tc.get_or_add_tcPr()
    for old in tcPr.findall(qn('w:tcW')): tcPr.remove(old)
    w = OxmlElement('w:tcW'); w.set(qn('w:w'), str(int(inches * 1440))); w.set(qn('w:type'), 'dxa')
    tcPr.insert(0, w)

def cell_text(cell, text, size=9, bold=False, color=None, center=False):
    p = cell.paragraphs[0]
    lines = text.split('\n')
    for k, line in enumerate(lines):
        if k: p.add_run().add_break()
        run(p, line, size, bold=bold, color=color)
    if center: p.alignment = WD_ALIGN_PARAGRAPH.CENTER

def table(headers, rows, widths, size=9, bold_first_col=False):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = 'Table Grid'
    t.autofit = False
    grid = t._tbl.tblGrid
    for k, gc in enumerate(grid.findall(qn('w:gridCol'))): gc.set(qn('w:w'), str(int(widths[k] * 1440)))
    for k, h in enumerate(headers):
        c = t.rows[0].cells[k]
        cell_text(c, h, size, bold=True, color='FFFFFF', center=True); shade(c, NAVY); set_width(c, widths[k])
    for i, row in enumerate(rows):
        cells = t.add_row().cells
        for k, v in enumerate(row):
            cell_text(cells[k], v, size, bold=(bold_first_col and k == 0))
            shade(cells[k], BAND if i % 2 == 0 else 'FFFFFF'); set_width(cells[k], widths[k])
    # repeat the header row on page breaks and keep rows from splitting
    trPr = t.rows[0]._tr.get_or_add_trPr(); th = OxmlElement('w:tblHeader'); th.set(qn('w:val'), 'true'); trPr.append(th)
    for r in t.rows:
        trPr = r._tr.get_or_add_trPr(); cs = OxmlElement('w:cantSplit'); cs.set(qn('w:val'), 'true'); trPr.append(cs)
    if len(rows) <= 9:
        for r in t.rows[:-1]:
            for c in r.cells:
                for pp in c.paragraphs: pp.paragraph_format.keep_with_next = True
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t

def kv_table(rows, widths=(1.9, 4.6)):
    return table(['Attribute', 'Value'], rows, list(widths), bold_first_col=True)

def normalize_code(lines, maxw=88):
    pairs = []
    for line in lines:
        c, sep, cm = line.partition('//')
        pairs.append((c.rstrip(), sep, cm.strip(), line))
    col = min(max([len(c) for c, s, cm, l in pairs if s and c] + [0]) + 3, 58)
    out = []
    for c, s, cm, l in pairs:
        if not s or not c:
            out.append(l); continue
        aligned = c.ljust(col) + '// ' + cm
        if len(c) < col and len(aligned) <= maxw:
            out.append(aligned)
        elif len(c) + 6 + len(cm) <= maxw:
            out.append(c + '   // ' + cm)
        else:
            indent = len(c) - len(c.lstrip())
            out.append(' ' * indent + '// ' + cm)
            out.append(c)
    return out

def code(lines, size=8):
    lines = normalize_code(lines)
    t = doc.add_table(rows=1, cols=1)
    t.style = 'Table Grid'; t.autofit = False
    c = t.rows[0].cells[0]
    set_width(c, 6.5); shade(c, 'F2F2F2')
    tcPr = c._tc.get_or_add_tcPr()
    borders = OxmlElement('w:tcBorders')
    for side in ('top', 'left', 'bottom', 'right'):
        b = OxmlElement(f'w:{side}'); b.set(qn('w:val'), 'single'); b.set(qn('w:sz'), '8' if side == 'left' else '4'); b.set(qn('w:space'), '0')
        b.set(qn('w:color'), NAVY if side == 'left' else 'BFBFBF'); borders.append(b)
    tcPr.append(borders)
    if len(lines) <= 40:
        trPr = t.rows[0]._tr.get_or_add_trPr(); cs = OxmlElement('w:cantSplit'); cs.set(qn('w:val'), 'true'); trPr.append(cs)
    first = True
    for line in lines:
        p = c.paragraphs[0] if first else c.add_paragraph()
        first = False
        p.paragraph_format.space_after = Pt(0); p.paragraph_format.line_spacing = 1.0
        code_part, sep, comment = line.partition('//')
        if code_part:
            run(p, code_part, size, font='Courier New')
        if sep:
            run(p, '//' + comment, size, italic=True, color=GREY_TXT, font='Courier New')
        if not line:
            run(p, ' ', size, font='Courier New')
    doc.add_paragraph().paragraph_format.space_after = Pt(2)

def figure(path, width_in, caption, height_in=None):  # un-numbered variant
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(2); p.paragraph_format.keep_with_next = True
    if height_in: p.add_run().add_picture(path, height=Inches(height_in))
    else: p.add_run().add_picture(path, width=Inches(width_in))
    cp = para(caption, size=9, italic=True, color='595959', align=WD_ALIGN_PARAGRAPH.CENTER, after=10)
    return cp

def page_break():
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


# ---------- figure numbering ----------
_fig_no = [0]
def fig(path, width, caption, height=None):
    _fig_no[0] += 1
    cap = 'Figure %d — %s' % (_fig_no[0], caption)
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(2); p.paragraph_format.keep_with_next = True
    if height: p.add_run().add_picture(path, height=Inches(height))
    else: p.add_run().add_picture(path, width=Inches(width))
    para(cap, size=9, italic=True, color='595959', align=WD_ALIGN_PARAGRAPH.CENTER, after=8, keep=False)

def note(text): return para(text, size=10, after=6)

