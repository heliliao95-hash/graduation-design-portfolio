import re
import zipfile
from xml.sax.saxutils import escape

_ILLEGAL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")

_CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>
</Types>"""

_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>"""

_WB_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>"""

                   
_STYLES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<fonts count="2"><font><sz val="11"/><name val="宋体"/></font><font><b/><sz val="11"/><name val="宋体"/></font></fonts>
<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>
<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>
<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="3">
<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
<xf numFmtId="49" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>
<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/>
</cellXfs>
<cellStyles count="1"><cellStyle name="常规" xfId="0" builtinId="0"/></cellStyles>
</styleSheet>"""

def _col(i):
    name = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        name = chr(65 + r) + name
    return name

def _clean(v):
    return _ILLEGAL.sub("", "" if v is None else str(v))

def _disp_len(value):
    text = "" if value is None else str(value)
    return sum(2 if ord(ch) > 127 else 1 for ch in text)

def auto_widths(headers, rows, min_w=9, max_w=42):
    widths = []
    for i, head in enumerate(headers):
        widest = _disp_len(head)
        for row in rows:
            if i < len(row):
                widest = max(widest, _disp_len(row[i]))
        widths.append(max(min_w, min(max_w, widest + 3)))
    return widths

def write_xlsx(path_or_file, sheet_name, headers, rows, text_cols=(), widths=None):
    text_cols = set(text_cols or ())
    if widths is None:
        widths = auto_widths(headers, rows)
    parts = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
             '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">']
    if widths:
        parts.append("<cols>")
        for idx, w in enumerate(widths):
            parts.append(f'<col min="{idx+1}" max="{idx+1}" width="{w}" customWidth="1"/>')
        parts.append("</cols>")
    parts.append("<sheetData>")

    def cell(ci, ri, value, header=False):
        ref = f"{_col(ci)}{ri}"
        if header:
            return (f'<c r="{ref}" s="2" t="inlineStr"><is><t>{escape(_clean(value))}</t></is></c>')
        if value is None or value == "":
            return ""
        if ci in text_cols or isinstance(value, str):
            return (f'<c r="{ref}" s="1" t="inlineStr"><is><t>{escape(_clean(value))}</t></is></c>')
        return f'<c r="{ref}"><v>{value}</v></c>'

    row = "".join(cell(i, 1, h, header=True) for i, h in enumerate(headers))
    parts.append(f'<row r="1">{row}</row>')
    for ri, values in enumerate(rows, start=2):
        body = "".join(cell(i, ri, v) for i, v in enumerate(values))
        parts.append(f'<row r="{ri}">{body}</row>')
    parts.append("</sheetData></worksheet>")

    safe = re.sub(r"[\[\]:*?/\\]", "", sheet_name)[:31] or "Sheet1"
    workbook = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
                f'<sheets><sheet name="{escape(safe)}" sheetId="1" r:id="rId1"/></sheets></workbook>')

    with zipfile.ZipFile(path_or_file, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", _CONTENT_TYPES)
        z.writestr("_rels/.rels", _RELS)
        z.writestr("xl/workbook.xml", workbook)
        z.writestr("xl/_rels/workbook.xml.rels", _WB_RELS)
        z.writestr("xl/styles.xml", _STYLES)
        z.writestr("xl/worksheets/sheet1.xml", "".join(parts))
    return path_or_file
