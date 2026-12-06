from io import BytesIO

import qrcode
from openpyxl import Workbook
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer
from starlette.responses import Response
from xml.sax.saxutils import escape

pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))


def pdf(title, rows, name, qr_url=None):
    out = BytesIO()
    document = SimpleDocTemplate(out, title=title, rightMargin=18 * mm, leftMargin=18 * mm)
    large = ParagraphStyle("heading", fontName="STSong-Light", fontSize=20, leading=28, spaceAfter=14, wordWrap="CJK")
    body = ParagraphStyle("body", fontName="STSong-Light", fontSize=11, leading=16, spaceAfter=5, wordWrap="CJK")
    story = [Paragraph(escape(title), large)]
    for cells in rows:
        text = "　".join("" if cell is None else str(cell) for cell in cells)
        story.append(Paragraph(escape(text), body))
    if qr_url:
        qr = BytesIO()
        qrcode.make(qr_url).save(qr, "PNG")
        qr.seek(0)
        story.extend([Spacer(1, 10), Image(qr, width=38 * mm, height=38 * mm), Paragraph("扫码后登录并打开对应的缴费记录", body)])
    document.build(story)
    return Response(out.getvalue(), media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{name}.pdf"'})


def excel(sections, name):
    out = BytesIO()
    workbook = Workbook()
    workbook.remove(workbook.active)
    for title, rows in sections:
        sheet = workbook.create_sheet(title[:31])
        for cells in rows:
            safe_cells = [
                "'" + cell if isinstance(cell, str) and cell.startswith(("=", "+", "-", "@")) else cell
                for cell in cells
            ]
            sheet.append(safe_cells)
        sheet.freeze_panes = "A2"
    workbook.save(out)
    return Response(
        out.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{name}.xlsx"'},
    )
