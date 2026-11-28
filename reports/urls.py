from django.urls import path

from .views import (
    ReportsOverviewView,
    OrdersReportView,
    DeliveriesReportView,
    ExcelReportView,
    PDFReportView,
)

urlpatterns = [
    path("", ReportsOverviewView.as_view(), name="report-overview"),
    path("orders/", OrdersReportView.as_view(), name="report-orders"),
    path("deliveries/", DeliveriesReportView.as_view(), name="report-deliveries"),
    path("export/excel/", ExcelReportView.as_view(), name="report-excel"),
    path("export/pdf/", PDFReportView.as_view(), name="report-pdf"),
]