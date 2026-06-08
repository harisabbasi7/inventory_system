from io import BytesIO
from django.http import HttpResponse
from django.template.loader import get_template
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
import openpyxl
from openpyxl.styles import Font, PatternFill


def export_to_pdf(template_path, context, filename):
    """FR-40: Export to PDF"""
    from xhtml2pdf import pisa
    template = get_template(template_path)
    html = template.render(context)
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    pisa.CreatePDF(html, dest=response)
    return response


def export_to_excel(queryset, filename):
    """FR-40: Export to Excel"""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Report"

    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")

    headers = ['Invoice #', 'Customer', 'Payment Type', 'Status', 'Grand Total', 'Date']
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill

    for row, invoice in enumerate(queryset, 2):
        ws.cell(row=row, column=1, value=invoice.invoice_number)
        ws.cell(row=row, column=2, value=invoice.customer.name)
        ws.cell(row=row, column=3, value=invoice.payment_type)
        ws.cell(row=row, column=4, value=invoice.status)
        ws.cell(row=row, column=5, value=float(invoice.grand_total))
        ws.cell(row=row, column=6, value=invoice.sale_date.strftime('%Y-%m-%d'))

    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    response = HttpResponse(
        buffer.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response