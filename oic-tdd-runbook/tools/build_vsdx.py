# Usage: python3 build_vsdx.py <shapes.json> <out.vsdx>
# Builds an editable Visio file from the shape records written by extract_shapes.js.
# The package is assembled from a real Visio-generated template (templates/visio_template.vsdx), so Visio opens it without repair.
import json, re, shutil, zipfile, os, sys, tempfile
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, '..', 'templates', 'visio_template.vsdx')
_tmp = tempfile.mkdtemp(prefix='vsdx_')
SRC = os.path.join(_tmp, 'tpl')
with zipfile.ZipFile(TEMPLATE) as _z:
    _z.extractall(SRC)
OUTDIR = os.path.join(_tmp, 'build')
OUT = sys.argv[2]
data = json.load(open(sys.argv[1]))
shapes_in = data['shapes']
PAD = 30                       # px margin around the card
S = 1 / 100                    # inches per source px
PW = (data['page']['w'] + 2 * PAD)
PH = (data['page']['h'] + 2 * PAD)

def n(v):                      # compact number formatting, no scientific notation
    return ('%.6f' % v).rstrip('0').rstrip('.') or '0'

def cell(name, v, f=None):
    return f"<Cell N='{name}' V='{v}'" + (f" F='{f}'" if f else '') + '/>'

_id = [0]
def nid():
    _id[0] += 1
    return _id[0]

HEAD = "LineStyle='3' FillStyle='3' TextStyle='3'"

def base_cells(cx, cy, w, h):
    return [cell('PinX', n(cx * S)), cell('PinY', n((PH - cy) * S)),
            cell('Width', n(w * S)), cell('Height', n(h * S)),
            cell('LocPinX', n(w * S / 2), 'Width*0.5'), cell('LocPinY', n(h * S / 2), 'Height*0.5'),
            cell('Angle', 0), cell('FlipX', 0), cell('FlipY', 0), cell('ResizeMode', 0), cell('ObjType', 1)]

def rect_xml(s):
    x, y, w, h = s['x'] + PAD, s['y'] + PAD, s['w'], s['h']
    c = base_cells(x + w / 2, y + h / 2, w, h)
    if s['fill']:
        c += [cell('FillForegnd', s['fill']), cell('FillPattern', 1)]
    else:
        c += [cell('FillPattern', 0)]
    if s['stroke'] and s['strokeW'] > 0:
        c += [cell('LineColor', s['stroke']), cell('LineWeight', n(s['strokeW'] * S)), cell('LinePattern', 2 if s['dash'] else 1)]
    else:
        c += [cell('LinePattern', 0)]
    r = min(s['radius'], w / 2, h / 2)
    if r > 0:
        c.append(cell('Rounding', n(r * S)))
    pl = max(s.get('padL', 0), 0) * S
    c += [cell('LeftMargin', n(pl)), cell('RightMargin', n(pl)), cell('TopMargin', n(3 * S)), cell('BottomMargin', n(3 * S)),
          cell('VerticalAlign', 1), cell('TxtPinX', n(w * S / 2), 'Width*0.5'), cell('TxtPinY', n(h * S / 2), 'Height*0.5'),
          cell('TxtWidth', n(w * S), 'Width*1'), cell('TxtHeight', n(h * S), 'Height*1'),
          cell('TxtLocPinX', n(w * S / 2), 'TxtWidth*0.5'), cell('TxtLocPinY', n(h * S / 2), 'TxtHeight*0.5'), cell('TxtAngle', 0)]
    secs = ''
    text = ''
    if s['lines']:
        secs += "<Section N='Character'>"
        for k, L in enumerate(s['lines']):
            sz = n(L['size'] * S)
            secs += (f"<Row IX='{k}'>" + cell('Font', 0) + cell('Color', L['color'] or '#000000') + cell('Style', 1 if L['bold'] else 0) +
                     cell('Case', 0) + cell('Pos', 0) + cell('FontScale', 1) + cell('Size', sz) + cell('DblUnderline', 0) +
                     cell('Overline', 0) + cell('Strikethru', 0) + cell('DoubleStrikethrough', 0) + cell('Letterspace', 0) +
                     cell('ColorTrans', 0) + cell('AsianFont', 0) + cell('ComplexScriptFont', 0) + cell('ComplexScriptSize', sz) +
                     "<Cell N='LangID' V='en-US'/></Row>")
        secs += '</Section>'
        secs += "<Section N='Paragraph'>"
        for k, L in enumerate(s['lines']):
            secs += (f"<Row IX='{k}'>" + cell('IndFirst', 0) + cell('IndLeft', 0) + cell('IndRight', 0) + cell('SpLine', -1.2) +
                     cell('SpBefore', 0) + cell('SpAfter', 0) + cell('HorzAlign', s['align']) + cell('Bullet', 0) +
                     cell('TextPosAfterBullet', 0) + cell('Flags', 0) + '</Row>')
        secs += '</Section>'
        text = '<Text>' + '\n'.join(f"<pp IX='{k}'/><cp IX='{k}'/>{escape(L['t'])}" for k, L in enumerate(s['lines'])) + '</Text>'
    geom = ("<Section N='Geometry' IX='0'>" + cell('NoFill', 0) + cell('NoLine', 0) + cell('NoShow', 0) + cell('NoSnap', 0) + cell('NoQuickDrag', 0) +
            f"<Row T='RelMoveTo' IX='1'>{cell('X', 0)}{cell('Y', 0)}</Row>"
            f"<Row T='RelLineTo' IX='2'>{cell('X', 1)}{cell('Y', 0)}</Row>"
            f"<Row T='RelLineTo' IX='3'>{cell('X', 1)}{cell('Y', 1)}</Row>"
            f"<Row T='RelLineTo' IX='4'>{cell('X', 0)}{cell('Y', 1)}</Row>"
            f"<Row T='RelLineTo' IX='5'>{cell('X', 0)}{cell('Y', 0)}</Row></Section>")
    return f"<Shape ID='{nid()}' Type='Shape' {HEAD}>{''.join(c)}{secs}{geom}{text}</Shape>"

def arrow_xml(s):
    pts = [(px + PAD, py + PAD) for px, py in s['pts']]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    minx, maxx, miny, maxy = min(xs), max(xs), min(ys), max(ys)
    w = max(maxx - minx, 1); h = max(maxy - miny, 4)
    cy_off = 0
    if maxy - miny < 1:           # horizontal line: give it a thin box centred on the line
        miny -= 2; maxy += 2; h = 4
    c = base_cells(minx + w / 2, miny + h / 2, w, h)
    c += [cell('FillPattern', 0), cell('LineColor', s['color']), cell('LineWeight', n(s['w'] * S)), cell('LinePattern', 1),
          cell('EndArrow', 4), cell('EndArrowSize', 2)]
    rows = ''
    for k, (px, py) in enumerate(pts, start=1):
        lx = (px - minx) * S
        ly = (maxy - py) * S
        rows += f"<Row T='{'MoveTo' if k == 1 else 'LineTo'}' IX='{k}'>{cell('X', n(lx))}{cell('Y', n(ly))}</Row>"
    geom = "<Section N='Geometry' IX='0'>" + cell('NoFill', 1) + cell('NoLine', 0) + cell('NoShow', 0) + cell('NoSnap', 0) + cell('NoQuickDrag', 0) + rows + '</Section>'
    return f"<Shape ID='{nid()}' Type='Shape' {HEAD}>{''.join(c)}{geom}</Shape>"

body = ''.join(rect_xml(s) if s['kind'] == 'rect' else arrow_xml(s) for s in shapes_in)
NSDECL = "xmlns='http://schemas.microsoft.com/office/visio/2012/main' xmlns:r='http://schemas.openxmlformats.org/officeDocument/2006/relationships' xml:space='preserve'"
page_xml = f"<?xml version='1.0' encoding='utf-8' ?>\n<PageContents {NSDECL}><Shapes>{body}</Shapes></PageContents>"

# ---- assemble the package from the real-Visio template
if os.path.exists(OUTDIR): shutil.rmtree(OUTDIR)
shutil.copytree(SRC, OUTDIR)
open(f'{OUTDIR}/visio/pages/page1.xml', 'w', encoding='utf-8').write(page_xml)
os.remove(f'{OUTDIR}/visio/pages/_rels/page1.xml.rels')            # page no longer uses a master

pw, ph = PW * S, PH * S
pages = open(f'{OUTDIR}/visio/pages/pages.xml', encoding='utf-8').read()
pages = re.sub(r"(<Cell N='PageWidth' V=')[^']*'", lambda m: m.group(1) + n(pw) + "'", pages)
pages = re.sub(r"(<Cell N='PageHeight' V=')[^']*'", lambda m: m.group(1) + n(ph) + "'", pages)
pages = re.sub(r"ViewScale='[^']*'", "ViewScale='0.8'", pages)
pages = re.sub(r"ViewCenterX='[^']*'", f"ViewCenterX='{n(pw / 2)}'", pages)
pages = re.sub(r"ViewCenterY='[^']*'", f"ViewCenterY='{n(ph / 2)}'", pages)
open(f'{OUTDIR}/visio/pages/pages.xml', 'w', encoding='utf-8').write(pages)

win = open(f'{OUTDIR}/visio/windows.xml', encoding='utf-8').read()
win = re.sub(r"ViewScale='[^']*'", "ViewScale='0.8'", win)
win = re.sub(r"ViewCenterX='[^']*'", f"ViewCenterX='{n(pw / 2)}'", win)
win = re.sub(r"ViewCenterY='[^']*'", f"ViewCenterY='{n(ph / 2)}'", win)
open(f'{OUTDIR}/visio/windows.xml', 'w', encoding='utf-8').write(win)

# drop the stale template thumbnail
os.remove(f'{OUTDIR}/docProps/thumbnail.emf')
rels = open(f'{OUTDIR}/_rels/.rels', encoding='utf-8').read()
rels = re.sub(r'<Relationship Id="rId2"[^>]*thumbnail[^>]*/>', '', rels)
open(f'{OUTDIR}/_rels/.rels', 'w', encoding='utf-8').write(rels)

# zip with [Content_Types].xml first
if os.path.exists(OUT): os.remove(OUT)
with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_DEFLATED) as z:
    z.write(f'{OUTDIR}/[Content_Types].xml', '[Content_Types].xml')
    for root, _, files in os.walk(OUTDIR):
        for f in sorted(files):
            full = os.path.join(root, f)
            arc = os.path.relpath(full, OUTDIR)
            if arc == '[Content_Types].xml': continue
            z.write(full, arc.replace(os.sep, '/'))
shutil.rmtree(_tmp, ignore_errors=True)
print('saved', OUT, 'shapes:', _id[0], 'page in:', round(pw, 2), 'x', round(ph, 2))
