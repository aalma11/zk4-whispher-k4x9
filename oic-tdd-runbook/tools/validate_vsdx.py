# Usage: python3 validate_vsdx.py <file.vsdx>
# Package checks: zip integrity, well-formed XML, content types, unique shape ids, arrowheads.
import sys, zipfile, re
from xml.dom import minidom
z = zipfile.ZipFile(sys.argv[1])
assert z.testzip() is None, 'corrupt zip'
for n in z.namelist():
    if n.endswith('.xml') or n.endswith('.rels'):
        minidom.parseString(z.read(n))
print(len(z.namelist()), 'parts, all XML well-formed')
assert z.namelist()[0] == '[Content_Types].xml', '[Content_Types].xml must be first'
ct = z.read('[Content_Types].xml').decode()
for n in z.namelist():
    if n.endswith('.xml') and not n.startswith('[') and '/' + n not in ct and 'Extension="xml"' not in ct:
        print('WARNING no content type for', n)
page = z.read('visio/pages/page1.xml').decode()
ids = re.findall(r"<Shape ID='(\d+)'", page)
assert len(ids) == len(set(ids)), 'duplicate shape ids'
print(len(ids), 'shapes, ids unique;', page.count('EndArrow'), 'arrowheads')
print('OK')
