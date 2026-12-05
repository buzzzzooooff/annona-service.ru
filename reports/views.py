from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from django.http import HttpResponse
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from .permissions import IsSuperAdmin
from .services import build_report_data


class ReportBaseView(APIView):
    permission_classes = [
        IsAuthenticated,
        IsSuperAdmin,
    ]

    def get_report(self, request):
        return build_report_data(request.query_params)


class ReportsOverviewView(ReportBaseView):
    def get(self, request):
        return Response(self.get_report(request))


class OrdersReportView(ReportBaseView):
    def get(self, request):
        data = self.get_report(request)

        return Response({
            'filters': data['filters'],
            'summary': data['summary'],
            'status_breakdown': data['status_breakdown'],
            'organizations': data['organizations'],
            'offices': data['offices'],
            'orders': data['orders'],
        })


class DeliveriesReportView(ReportBaseView):
    def get(self, request):
        data = self.get_report(request)

        return Response({
            'filters': data['filters'],
            'summary': data['summary'],
            'delivery_status_breakdown': (
                data['delivery_status_breakdown']
            ),
            'kitchens': data['kitchens'],
            'deliveries': data['deliveries'],
        })


def create_excel_report(data):
    workbook = Workbook()

    summary_sheet = workbook.active
    summary_sheet.title = 'Сводка'

    summary_sheet.append(['Показатель', 'Значение'])

    summary_rows = [
        ('Дата с', data['filters']['date_from']),
        ('Дата по', data['filters']['date_to']),
        ('Всего заказов', data['summary']['orders_count']),
        ('Активных заказов', data['summary']['active_orders_count']),
        ('Отменённых заказов', data['summary']['cancelled_orders_count']),
        ('Сумма всех заказов', data['summary']['all_orders_amount']),
        ('Сумма активных заказов', data['summary']['active_orders_amount']),
        ('Сумма отменённых заказов', data['summary']['cancelled_orders_amount']),
        ('Всего доставок', data['summary']['deliveries_count']),
        ('Задержанных доставок', data['summary']['delayed_deliveries_count']),
    ]

    for row in summary_rows:
        summary_sheet.append(list(row))

    orders_sheet = workbook.create_sheet('Заказы')
    orders_sheet.append([
        'ID',
        'Дата',
        'Сотрудник',
        'Организация',
        'Офис',
        'Статус',
        'Сумма',
    ])

    for order in data['orders']:
        orders_sheet.append([
            order['id'],
            order['date'],
            order['employee'],
            order['organization'],
            order['office'],
            order['status'],
            float(order['amount']),
        ])

    organizations_sheet = workbook.create_sheet('Организации')
    organizations_sheet.append([
        'ID',
        'Организация',
        'Всего заказов',
        'Активных заказов',
        'Отменённых заказов',
        'Общая сумма',
        'Сумма активных',
        'Сумма отменённых',
    ])

    for item in data['organizations']:
        organizations_sheet.append([
            item['id'],
            item['name'],
            item['orders_count'],
            item['active_orders_count'],
            item['cancelled_orders_count'],
            float(item['all_orders_amount']),
            float(item['active_orders_amount']),
            float(item['cancelled_orders_amount']),
        ])

    offices_sheet = workbook.create_sheet('Офисы')
    offices_sheet.append([
        'ID',
        'Офис',
        'Всего заказов',
        'Активных заказов',
        'Отменённых заказов',
        'Общая сумма',
        'Сумма активных',
        'Сумма отменённых',
    ])

    for item in data['offices']:
        offices_sheet.append([
            item['id'],
            item['name'],
            item['orders_count'],
            item['active_orders_count'],
            item['cancelled_orders_count'],
            float(item['all_orders_amount']),
            float(item['active_orders_amount']),
            float(item['cancelled_orders_amount']),
        ])

    deliveries_sheet = workbook.create_sheet('Доставки')
    deliveries_sheet.append([
        'Код доставки',
        'Дата',
        'Организация',
        'Офис',
        'Кухня',
        'Статус',
        'Количество пакетов',
        'Курьер',
    ])

    for delivery in data['deliveries']:
        deliveries_sheet.append([
            delivery['reference'],
            delivery['date'],
            delivery['organization'],
            delivery['office'],
            delivery['kitchen'],
            delivery['status'],
            delivery['packages_count'],
            delivery['courier'],
        ])

    for sheet in workbook.worksheets:
        sheet.freeze_panes = 'A2'
        sheet.auto_filter.ref = sheet.dimensions

        for cell in sheet[1]:
            cell.font = Font(
                bold=True,
                color='FFFFFF',
            )
            cell.fill = PatternFill(
                fill_type='solid',
                fgColor='315B7D',
            )
            cell.alignment = Alignment(
                horizontal='center',
                vertical='center',
                wrap_text=True,
            )

        for column_cells in sheet.columns:
            max_length = 0

            for cell in column_cells:
                value = str(cell.value or '')
                max_length = max(max_length, len(value))

            column_letter = get_column_letter(
                column_cells[0].column
            )

            sheet.column_dimensions[column_letter].width = min(
                max(max_length + 2, 12),
                40,
            )

    # Не позволяем Excel интерпретировать пользовательские строки
    # (например, начинающиеся с "=") как формулы.
    for sheet in workbook.worksheets:
        for row in sheet.iter_rows():
            for cell in row:
                if isinstance(cell.value, str):
                    cell.data_type = 's'

    output = BytesIO()
    workbook.save(output)
    output.seek(0)

    return output.getvalue()


def get_pdf_fonts():
    candidates = [
        (
            '/System/Library/Fonts/Supplemental/Arial.ttf',
            '/System/Library/Fonts/Supplemental/Arial Bold.ttf',
        ),
        (
            '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
            '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
        ),
        (
            r'C:\Windows\Fonts\arial.ttf',
            r'C:\Windows\Fonts\arialbd.ttf',
        ),
    ]

    for regular_path, bold_path in candidates:
        if not Path(regular_path).is_file():
            continue

        if not Path(bold_path).is_file():
            continue

        try:
            pdfmetrics.registerFont(
                TTFont('ReportsFont', regular_path)
            )

            pdfmetrics.registerFont(
                TTFont('ReportsFont-Bold', bold_path)
            )

            return 'ReportsFont', 'ReportsFont-Bold'

        except (OSError, IOError):
            continue

    return 'Helvetica', 'Helvetica-Bold'


def create_pdf_report(data):
    output = BytesIO()

    document = SimpleDocTemplate(
        output,
        pagesize=landscape(A4),
        rightMargin=12 * mm,
        leftMargin=12 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
        title='Отчёт по корпоративному питанию',
    )

    regular_font, bold_font = get_pdf_fonts()

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        'ReportsTitle',
        parent=styles['Title'],
        fontName=bold_font,
        fontSize=16,
        leading=20,
        alignment=TA_CENTER,
        spaceAfter=8 * mm,
    )

    heading_style = ParagraphStyle(
        'ReportsHeading',
        parent=styles['Heading2'],
        fontName=bold_font,
        fontSize=11,
        leading=14,
        spaceBefore=4 * mm,
        spaceAfter=3 * mm,
    )

    normal_style = ParagraphStyle(
        'ReportsNormal',
        parent=styles['Normal'],
        fontName=regular_font,
        fontSize=8,
        leading=10,
    )

    story = []

    story.append(Paragraph(
        'Отчёт по корпоративному питанию',
        title_style,
    ))

    story.append(Paragraph(
        'Период: '
        f"{escape(data['filters']['date_from'])} — "
        f"{escape(data['filters']['date_to'])}",
        normal_style,
    ))

    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph('Сводка', heading_style))

    summary_table_data = [
        ['Показатель', 'Значение'],
        ['Всего заказов', str(data['summary']['orders_count'])],
        ['Активных заказов', str(data['summary']['active_orders_count'])],
        ['Отменённых заказов', str(data['summary']['cancelled_orders_count'])],
        ['Сумма всех заказов', data['summary']['all_orders_amount']],
        ['Сумма активных заказов', data['summary']['active_orders_amount']],
        ['Сумма отменённых заказов', data['summary']['cancelled_orders_amount']],
        ['Всего доставок', str(data['summary']['deliveries_count'])],
        ['Задержанных доставок', str(data['summary']['delayed_deliveries_count'])],
    ]

    summary_table = Table(
        summary_table_data,
        colWidths=[90 * mm, 50 * mm],
        repeatRows=1,
    )

    summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#315B7D')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, -1), regular_font),
        ('FONTNAME', (0, 0), (-1, 0), bold_font),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.4, colors.grey),
        ('PADDING', (0, 0), (-1, -1), 5),
    ]))

    story.append(summary_table)

    story.append(Paragraph('Заказы', heading_style))

    order_table_data = [[
        'ID',
        'Дата',
        'Сотрудник',
        'Организация',
        'Офис',
        'Статус',
        'Сумма',
    ]]

    for order in data['orders']:
        order_table_data.append([
            str(order['id']),
            order['date'],
            Paragraph(escape(order['employee']), normal_style),
            Paragraph(escape(order['organization']), normal_style),
            Paragraph(escape(order['office']), normal_style),
            order['status'],
            order['amount'],
        ])

    order_table = Table(
        order_table_data,
        repeatRows=1,
        colWidths=[
            12 * mm,
            22 * mm,
            35 * mm,
            45 * mm,
            35 * mm,
            25 * mm,
            25 * mm,
        ],
    )

    order_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#315B7D')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, -1), regular_font),
        ('FONTNAME', (0, 0), (-1, 0), bold_font),
        ('FONTSIZE', (0, 0), (-1, -1), 7),
        ('GRID', (0, 0), (-1, -1), 0.35, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('PADDING', (0, 0), (-1, -1), 4),
    ]))

    story.append(order_table)

    story.append(Paragraph('Доставки', heading_style))

    delivery_table_data = [[
        'Код доставки',
        'Дата',
        'Организация',
        'Офис',
        'Кухня',
        'Статус',
        'Пакеты',
    ]]

    for delivery in data['deliveries']:
        delivery_table_data.append([
            Paragraph(escape(delivery['reference']), normal_style),
            delivery['date'],
            Paragraph(escape(delivery['organization']), normal_style),
            Paragraph(escape(delivery['office']), normal_style),
            Paragraph(escape(delivery['kitchen']), normal_style),
            delivery['status'],
            str(delivery['packages_count']),
        ])

    delivery_table = Table(
        delivery_table_data,
        repeatRows=1,
        colWidths=[
            34 * mm,
            22 * mm,
            40 * mm,
            33 * mm,
            33 * mm,
            28 * mm,
            18 * mm,
        ],
    )

    delivery_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#315B7D')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, -1), regular_font),
        ('FONTNAME', (0, 0), (-1, 0), bold_font),
        ('FONTSIZE', (0, 0), (-1, -1), 7),
        ('GRID', (0, 0), (-1, -1), 0.35, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('PADDING', (0, 0), (-1, -1), 4),
    ]))

    story.append(delivery_table)

    document.build(story)

    output.seek(0)
    return output.getvalue()


class ExcelReportView(ReportBaseView):
    def get(self, request):
        data = self.get_report(request)
        content = create_excel_report(data)

        response = HttpResponse(
            content,
            content_type=(
                'application/vnd.openxmlformats-officedocument.'
                'spreadsheetml.sheet'
            ),
        )

        response['Content-Disposition'] = (
            'attachment; filename="corporate_food_report.xlsx"'
        )

        return response


class PDFReportView(ReportBaseView):
    def get(self, request):
        data = self.get_report(request)
        content = create_pdf_report(data)

        response = HttpResponse(
            content,
            content_type='application/pdf',
        )

        response['Content-Disposition'] = (
            'attachment; filename="corporate_food_report.pdf"'
        )

        return response