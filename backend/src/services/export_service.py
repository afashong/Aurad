"""
Export Service — generates PDF and DOCX audit reports from Report model instances.
"""
import io

from docx import Document
from docx.shared import Pt, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, PageBreak
)
from reportlab.lib.enums import TA_CENTER


# Ecobank brand colours
ECOBANK_BLUE = colors.HexColor('#003087')
ECOBANK_GREEN = colors.HexColor('#00A651')
ECOBANK_RED = colors.HexColor('#E31E24')
ECOBANK_GOLD = colors.HexColor('#D4AF37')
LIGHT_GREY = colors.HexColor('#F5F5F5')

SEVERITY_COLOURS = {
    'critical': colors.HexColor('#E31E24'),
    'high':     colors.HexColor('#FF6B00'),
    'medium':   colors.HexColor('#FDB71A'),
    'low':      colors.HexColor('#00A651'),
}

# Word equivalents (RGB tuples 0-255)
ECOBANK_BLUE_RGB  = RGBColor(0x00, 0x30, 0x87)
ECOBANK_GREEN_RGB = RGBColor(0x00, 0xA6, 0x51)
ECOBANK_GOLD_RGB  = RGBColor(0xD4, 0xAF, 0x37)
SEVERITY_COLOURS_RGB = {
    'critical': RGBColor(0xE3, 0x1E, 0x24),
    'high':     RGBColor(0xFF, 0x6B, 0x00),
    'medium':   RGBColor(0xFD, 0xB7, 0x1A),
    'low':      RGBColor(0x00, 0xA6, 0x51),
}


def _fmt_date(d):
    if not d:
        return 'N/A'
    if isinstance(d, str):
        return d
    return d.strftime('%d %B %Y')


# ─── PDF ──────────────────────────────────────────────────────────────────────

class _HeaderFooterCanvas:
    """Adds header/footer to each PDF page via SimpleDocTemplate."""

    def __init__(self, audit_code, report_title):
        self.audit_code = audit_code
        self.report_title = report_title

    def __call__(self, canvas, doc):
        canvas.saveState()
        w, h = A4

        # Header bar
        canvas.setFillColor(ECOBANK_BLUE)
        canvas.rect(0, h - 1.5 * cm, w, 1.5 * cm, fill=True, stroke=False)
        canvas.setFillColor(colors.white)
        canvas.setFont('Helvetica-Bold', 9)
        canvas.drawString(1.5 * cm, h - 1 * cm, 'ECOBANK GROUP | INTERNAL AUDIT')
        canvas.setFont('Helvetica', 9)
        canvas.drawRightString(w - 1.5 * cm, h - 1 * cm, self.audit_code)

        # Footer bar
        canvas.setFillColor(ECOBANK_BLUE)
        canvas.rect(0, 0, w, 1 * cm, fill=True, stroke=False)
        canvas.setFillColor(colors.white)
        canvas.setFont('Helvetica', 8)
        canvas.drawString(1.5 * cm, 0.35 * cm, f'CONFIDENTIAL — {self.report_title}')
        canvas.drawRightString(w - 1.5 * cm, 0.35 * cm, f'Page {doc.page}')

        canvas.restoreState()


def generate_pdf(report) -> bytes:
    """Return a PDF export of the given Report as bytes."""
    audit = report.audit
    creator = report.creator

    buf = io.BytesIO()
    hf = _HeaderFooterCanvas(
        audit_code=audit.audit_code if audit else 'N/A',
        report_title=report.title,
    )
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        topMargin=2.5 * cm,
        bottomMargin=2 * cm,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        onFirstPage=hf,
        onLaterPages=hf,
    )

    ss = getSampleStyleSheet()
    styles = {
        'h1': ParagraphStyle('h1', parent=ss['Heading1'], fontSize=22, textColor=ECOBANK_BLUE,
                              spaceAfter=6, spaceBefore=0),
        'h2': ParagraphStyle('h2', parent=ss['Heading2'], fontSize=14, textColor=ECOBANK_BLUE,
                              spaceAfter=4, spaceBefore=12),
        'h3': ParagraphStyle('h3', parent=ss['Heading3'], fontSize=11, textColor=ECOBANK_BLUE,
                              spaceAfter=3, spaceBefore=8),
        'body': ParagraphStyle('body', parent=ss['Normal'], fontSize=10, leading=14, spaceAfter=6),
        'meta': ParagraphStyle('meta', parent=ss['Normal'], fontSize=9, textColor=colors.grey,
                               spaceAfter=3),
        'cover_title': ParagraphStyle('cover_title', parent=ss['Normal'], fontSize=28,
                                       textColor=ECOBANK_BLUE, alignment=TA_CENTER,
                                       spaceAfter=12, fontName='Helvetica-Bold'),
        'cover_sub': ParagraphStyle('cover_sub', parent=ss['Normal'], fontSize=14,
                                     textColor=colors.grey, alignment=TA_CENTER, spaceAfter=8),
        'cover_meta': ParagraphStyle('cover_meta', parent=ss['Normal'], fontSize=11,
                                      alignment=TA_CENTER, spaceAfter=6),
        'tag': ParagraphStyle('tag', parent=ss['Normal'], fontSize=9, textColor=colors.white,
                               alignment=TA_CENTER),
    }

    story = []

    # ── Cover page ──────────────────────────────────────────────────────────
    story.append(Spacer(1, 3 * cm))
    story.append(HRFlowable(width='100%', thickness=3, color=ECOBANK_BLUE))
    story.append(Spacer(1, 0.5 * cm))
    story.append(Paragraph(report.title, styles['cover_title']))
    story.append(Paragraph(
        f"{audit.audit_code} &nbsp;|&nbsp; {audit.name}" if audit else '',
        styles['cover_sub']
    ))
    story.append(Spacer(1, 0.3 * cm))
    story.append(HRFlowable(width='100%', thickness=1, color=ECOBANK_GOLD))
    story.append(Spacer(1, 1 * cm))

    cover_meta = [
        ['Report Type:', report.report_type.replace('_', ' ').title()],
        ['Status:', report.status.upper()],
        ['Department:', audit.department if audit else 'N/A'],
        ['Audit Period:', f"{_fmt_date(audit.start_date)} – {_fmt_date(audit.target_completion_date)}" if audit else 'N/A'],
        ['Risk Level:', (audit.risk_level or 'N/A').upper() if audit else 'N/A'],
        ['Prepared By:', f"{creator.first_name} {creator.last_name}" if creator else 'N/A'],
        ['Date:', _fmt_date(report.created_at)],
        ['Classification:', 'CONFIDENTIAL'],
    ]
    t = Table(cover_meta, colWidths=[5 * cm, 11 * cm])
    t.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('TEXTCOLOR', (0, 0), (0, -1), ECOBANK_BLUE),
        ('ROWBACKGROUNDS', (0, 0), (-1, -1), [colors.white, LIGHT_GREY]),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('LEFTPADDING', (0, 0), (0, -1), 6),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#DDDDDD')),
    ]))
    story.append(t)
    story.append(PageBreak())

    # ── Executive Summary ────────────────────────────────────────────────────
    if report.executive_summary:
        story.append(Paragraph('Executive Summary', styles['h2']))
        story.append(HRFlowable(width='100%', thickness=1, color=ECOBANK_GREEN, spaceAfter=8))
        story.append(Paragraph(report.executive_summary, styles['body']))
        story.append(Spacer(1, 0.5 * cm))

    # ── Audit overview ───────────────────────────────────────────────────────
    if audit:
        story.append(Paragraph('Audit Overview', styles['h2']))
        story.append(HRFlowable(width='100%', thickness=1, color=ECOBANK_GREEN, spaceAfter=8))
        overview = [
            ['Audit Code', audit.audit_code],
            ['Audit Name', audit.name],
            ['Type', audit.audit_type.replace('_', ' ').title()],
            ['Department', audit.department or 'N/A'],
            ['Start Date', _fmt_date(audit.start_date)],
            ['Target Completion', _fmt_date(audit.target_completion_date)],
            ['Risk Level', (audit.risk_level or 'N/A').upper()],
            ['Scope', audit.scope or 'N/A'],
        ]
        t = Table(overview, colWidths=[5 * cm, 11 * cm])
        t.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('TEXTCOLOR', (0, 0), (0, -1), ECOBANK_BLUE),
            ('ROWBACKGROUNDS', (0, 0), (-1, -1), [colors.white, LIGHT_GREY]),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
            ('LEFTPADDING', (0, 0), (0, -1), 6),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#DDDDDD')),
        ]))
        story.append(t)
        story.append(Spacer(1, 0.5 * cm))

    # ── Findings ─────────────────────────────────────────────────────────────
    findings = report.findings or []
    if findings:
        story.append(Paragraph(f'Audit Findings ({len(findings)})', styles['h2']))
        story.append(HRFlowable(width='100%', thickness=1, color=ECOBANK_GREEN, spaceAfter=8))

        for i, f in enumerate(findings, 1):
            sev = (f.get('severity') or 'medium').lower()
            sev_col = SEVERITY_COLOURS.get(sev, colors.grey)
            story.append(Paragraph(
                f"<b>{i}. {f.get('title', 'Untitled Finding')}</b>",
                styles['h3']
            ))
            badge_data = [[Paragraph(sev.upper(), styles['tag'])]]
            badge = Table(badge_data, colWidths=[2 * cm])
            badge.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, -1), sev_col),
                ('TOPPADDING', (0, 0), (-1, -1), 3),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
                ('ROUNDEDCORNERS', [3]),
            ]))
            story.append(badge)
            story.append(Spacer(1, 0.2 * cm))

            rows = []
            if f.get('category'):
                rows.append(['Category', f['category']])
            if f.get('control_reference') or f.get('controlReference'):
                rows.append(['Control Ref.', f.get('control_reference') or f.get('controlReference')])
            if f.get('status'):
                rows.append(['Status', f['status'].replace('_', ' ').title()])
            if f.get('remediation_deadline') or f.get('remediationDeadline'):
                rows.append(['Deadline', f.get('remediation_deadline') or f.get('remediationDeadline')])
            if rows:
                ft = Table(rows, colWidths=[4 * cm, 12 * cm])
                ft.setStyle(TableStyle([
                    ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, -1), 9),
                    ('TEXTCOLOR', (0, 0), (0, -1), ECOBANK_BLUE),
                    ('ROWBACKGROUNDS', (0, 0), (-1, -1), [colors.white, LIGHT_GREY]),
                    ('TOPPADDING', (0, 0), (-1, -1), 4),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                    ('LEFTPADDING', (0, 0), (0, -1), 6),
                    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#DDDDDD')),
                ]))
                story.append(ft)

            if f.get('description'):
                story.append(Paragraph('<b>Description:</b>', styles['body']))
                story.append(Paragraph(f['description'], styles['body']))
            if f.get('remediation_notes') or f.get('remediationNotes'):
                story.append(Paragraph('<b>Remediation Notes:</b>', styles['body']))
                story.append(Paragraph(
                    f.get('remediation_notes') or f.get('remediationNotes'), styles['body']
                ))
            story.append(Spacer(1, 0.4 * cm))

    # ── Recommendations ───────────────────────────────────────────────────────
    recs = report.recommendations or []
    if recs:
        story.append(Paragraph('Recommendations', styles['h2']))
        story.append(HRFlowable(width='100%', thickness=1, color=ECOBANK_GREEN, spaceAfter=8))
        for i, r in enumerate(recs, 1):
            if isinstance(r, str):
                story.append(Paragraph(f'{i}. {r}', styles['body']))
            elif isinstance(r, dict):
                story.append(Paragraph(
                    f"<b>{i}. {r.get('title', r.get('text', 'Recommendation'))}</b>",
                    styles['body']
                ))
                if r.get('description'):
                    story.append(Paragraph(r['description'], styles['body']))
        story.append(Spacer(1, 0.5 * cm))

    # ── Sign-off ──────────────────────────────────────────────────────────────
    story.append(PageBreak())
    story.append(Paragraph('Report Sign-Off', styles['h2']))
    story.append(HRFlowable(width='100%', thickness=1, color=ECOBANK_GREEN, spaceAfter=8))
    signoff = [
        ['Prepared By:', f"{creator.first_name} {creator.last_name}" if creator else 'N/A', ''],
        ['Reviewed By:', '', ''],
        ['Approved By:', report.approver.first_name + ' ' + report.approver.last_name
         if report.approver else 'Pending', ''],
        ['Approval Date:', _fmt_date(report.approved_at), ''],
    ]
    st = Table(signoff, colWidths=[5 * cm, 7 * cm, 4 * cm])
    st.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('TEXTCOLOR', (0, 0), (0, -1), ECOBANK_BLUE),
        ('ROWBACKGROUNDS', (0, 0), (-1, -1), [colors.white, LIGHT_GREY]),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('LEFTPADDING', (0, 0), (0, -1), 6),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#DDDDDD')),
    ]))
    story.append(st)
    story.append(Spacer(1, 2 * cm))
    story.append(Paragraph(
        'This document is confidential and intended solely for the use of Ecobank Group '
        'Internal Audit Division. Any unauthorised use, disclosure or distribution is prohibited.',
        ParagraphStyle('disclaimer', parent=ss['Normal'], fontSize=8, textColor=colors.grey,
                       alignment=TA_CENTER)
    ))

    doc.build(story)
    return buf.getvalue()


# ─── DOCX ─────────────────────────────────────────────────────────────────────

def _add_heading(doc, text, level=1):
    p = doc.add_heading(text, level=level)
    run = p.runs[0] if p.runs else p.add_run(text)
    run.font.color.rgb = ECOBANK_BLUE_RGB
    return p


def _add_table_row(table, label, value, shade=False):
    row = table.add_row()
    row.cells[0].text = label
    row.cells[1].text = str(value) if value else 'N/A'
    row.cells[0].paragraphs[0].runs[0].font.bold = True
    row.cells[0].paragraphs[0].runs[0].font.color.rgb = ECOBANK_BLUE_RGB
    if shade:
        from docx.oxml.ns import qn
        from docx.oxml import OxmlElement
        for cell in row.cells:
            tc_pr = cell._tc.get_or_add_tcPr()
            shd = OxmlElement('w:shd')
            shd.set(qn('w:val'), 'clear')
            shd.set(qn('w:color'), 'auto')
            shd.set(qn('w:fill'), 'F5F5F5')
            tc_pr.append(shd)


def generate_docx(report) -> bytes:
    """Return a DOCX export of the given Report as bytes."""
    audit = report.audit
    creator = report.creator

    doc = Document()

    # Page margins
    for section in doc.sections:
        section.top_margin = Cm(2.5)
        section.bottom_margin = Cm(2.0)
        section.left_margin = Cm(2.5)
        section.right_margin = Cm(2.5)

    # ── Cover ─────────────────────────────────────────────────────────────────
    title_p = doc.add_paragraph()
    title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title_p.add_run(report.title)
    run.font.size = Pt(24)
    run.font.bold = True
    run.font.color.rgb = ECOBANK_BLUE_RGB

    sub_p = doc.add_paragraph()
    sub_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sub_run = sub_p.add_run(
        f"{audit.audit_code} | {audit.name}" if audit else ''
    )
    sub_run.font.size = Pt(13)
    sub_run.font.color.rgb = ECOBANK_GREEN_RGB

    doc.add_paragraph()

    meta_table = doc.add_table(rows=0, cols=2)
    meta_table.style = 'Table Grid'
    meta_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    meta_table.columns[0].width = Cm(5)
    meta_table.columns[1].width = Cm(11)

    rows_data = [
        ('Report Type', report.report_type.replace('_', ' ').title()),
        ('Status', report.status.upper()),
        ('Department', audit.department if audit else 'N/A'),
        ('Audit Period', f"{_fmt_date(audit.start_date)} – {_fmt_date(audit.target_completion_date)}" if audit else 'N/A'),
        ('Risk Level', (audit.risk_level or 'N/A').upper() if audit else 'N/A'),
        ('Prepared By', f"{creator.first_name} {creator.last_name}" if creator else 'N/A'),
        ('Date', _fmt_date(report.created_at)),
        ('Classification', 'CONFIDENTIAL'),
    ]
    for i, (label, value) in enumerate(rows_data):
        _add_table_row(meta_table, label, value, shade=(i % 2 == 1))

    doc.add_page_break()

    # ── Executive Summary ─────────────────────────────────────────────────────
    if report.executive_summary:
        _add_heading(doc, 'Executive Summary', level=1)
        doc.add_paragraph(report.executive_summary)

    # ── Audit Overview ────────────────────────────────────────────────────────
    if audit:
        _add_heading(doc, 'Audit Overview', level=1)
        ov_table = doc.add_table(rows=0, cols=2)
        ov_table.style = 'Table Grid'
        ov_table.columns[0].width = Cm(5)
        ov_table.columns[1].width = Cm(11)
        ov_rows = [
            ('Audit Code', audit.audit_code),
            ('Audit Name', audit.name),
            ('Type', audit.audit_type.replace('_', ' ').title()),
            ('Department', audit.department or 'N/A'),
            ('Start Date', _fmt_date(audit.start_date)),
            ('Target Completion', _fmt_date(audit.target_completion_date)),
            ('Risk Level', (audit.risk_level or 'N/A').upper()),
            ('Scope', audit.scope or 'N/A'),
        ]
        for i, (label, value) in enumerate(ov_rows):
            _add_table_row(ov_table, label, value, shade=(i % 2 == 1))

    # ── Findings ──────────────────────────────────────────────────────────────
    findings = report.findings or []
    if findings:
        _add_heading(doc, f'Audit Findings ({len(findings)})', level=1)
        for i, f in enumerate(findings, 1):
            _add_heading(doc, f"{i}. {f.get('title', 'Untitled Finding')}", level=2)
            sev = (f.get('severity') or 'medium').lower()
            sev_p = doc.add_paragraph()
            sev_run = sev_p.add_run(f'  Severity: {sev.upper()}  ')
            sev_run.font.bold = True
            sev_col = SEVERITY_COLOURS_RGB.get(sev, RGBColor(0x99, 0x99, 0x99))
            sev_run.font.color.rgb = sev_col

            detail_rows = []
            if f.get('category'):
                detail_rows.append(('Category', f['category']))
            if f.get('control_reference') or f.get('controlReference'):
                detail_rows.append(('Control Ref.', f.get('control_reference') or f.get('controlReference')))
            if f.get('status'):
                detail_rows.append(('Status', f['status'].replace('_', ' ').title()))
            if detail_rows:
                dt = doc.add_table(rows=0, cols=2)
                dt.style = 'Table Grid'
                dt.columns[0].width = Cm(4)
                dt.columns[1].width = Cm(12)
                for j, (lbl, val) in enumerate(detail_rows):
                    _add_table_row(dt, lbl, val, shade=(j % 2 == 1))

            if f.get('description'):
                p = doc.add_paragraph()
                p.add_run('Description: ').bold = True
                p.add_run(f['description'])
            if f.get('remediation_notes') or f.get('remediationNotes'):
                p = doc.add_paragraph()
                p.add_run('Remediation Notes: ').bold = True
                p.add_run(f.get('remediation_notes') or f.get('remediationNotes'))

    # ── Recommendations ───────────────────────────────────────────────────────
    recs = report.recommendations or []
    if recs:
        _add_heading(doc, 'Recommendations', level=1)
        for i, r in enumerate(recs, 1):
            if isinstance(r, str):
                doc.add_paragraph(f'{i}. {r}', style='List Number')
            elif isinstance(r, dict):
                p = doc.add_paragraph(style='List Number')
                p.add_run(r.get('title', r.get('text', 'Recommendation'))).bold = True
                if r.get('description'):
                    doc.add_paragraph(r['description'])

    # ── Sign-off ──────────────────────────────────────────────────────────────
    doc.add_page_break()
    _add_heading(doc, 'Report Sign-Off', level=1)
    so_table = doc.add_table(rows=0, cols=3)
    so_table.style = 'Table Grid'
    so_table.columns[0].width = Cm(5)
    so_table.columns[1].width = Cm(7)
    so_table.columns[2].width = Cm(4)

    signoff_rows = [
        ('Prepared By', f"{creator.first_name} {creator.last_name}" if creator else 'N/A'),
        ('Reviewed By', ''),
        ('Approved By', f"{report.approver.first_name} {report.approver.last_name}" if report.approver else 'Pending'),
        ('Approval Date', _fmt_date(report.approved_at)),
    ]
    for i, (lbl, val) in enumerate(signoff_rows):
        row = so_table.add_row()
        row.cells[0].text = lbl
        row.cells[0].paragraphs[0].runs[0].font.bold = True
        row.cells[0].paragraphs[0].runs[0].font.color.rgb = ECOBANK_BLUE_RGB
        row.cells[1].text = val
        row.cells[2].text = ''  # signature space

    disc = doc.add_paragraph()
    disc.alignment = WD_ALIGN_PARAGRAPH.CENTER
    disc_run = disc.add_run(
        'This document is confidential and intended solely for the use of Ecobank Group '
        'Internal Audit Division. Any unauthorised use, disclosure or distribution is prohibited.'
    )
    disc_run.font.size = Pt(8)
    disc_run.font.color.rgb = RGBColor(0x99, 0x99, 0x99)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
