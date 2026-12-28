from django.urls import path

from . import views

app_name = "preorders"

urlpatterns = [
    path("", views.home, name="home"),
    path("client-errors/", views.client_error, name="client-error"),
    path("shipments/<int:shipment_id>/", views.start_quotation, name="start"),
    path("quotations/<str:reference>/<uuid:token>/", views.quotation_detail, name="quotation"),
    path("quotations/<str:reference>/<uuid:token>/pdf/", views.quotation_download, name="quotation-pdf"),
    path("quotations/<str:reference>/<uuid:token>/edit/", views.edit_quotation_view, name="edit"),
    path("quotations/<str:reference>/<uuid:token>/issue/", views.issue_quotation_view, name="issue"),
    path("quotations/<str:reference>/<uuid:token>/accept/", views.accept_quotation_view, name="accept"),
    path("my-quotations/", views.quotation_history, name="history"),
    path("operations/", views.operations_dashboard, name="operations-dashboard"),
    path("operations/products/", views.product_management, name="operations-products"),
    path("operations/products/<int:product_id>/", views.product_management, name="operations-product"),
    path("operations/shipments/new/", views.shipment_management, name="operations-shipment-new"),
    path("operations/shipments/<int:shipment_id>/", views.shipment_management, name="operations-shipment"),
    path("operations/shipments/<int:shipment_id>/capacity/", views.capacity_management, name="operations-capacity"),
    path("operations/shipments/<int:shipment_id>/consolidation/", views.consolidation, name="operations-consolidation"),
    path("operations/shipments/<int:shipment_id>/supplier-po.pdf", views.supplier_purchase_download, name="operations-supplier-po"),
    path("operations/quotations/", views.quotation_queue, name="operations-quotations"),
    path("operations/quotations/<int:quotation_id>/", views.quotation_review, name="operations-quotation"),
    path("operations/quotations/<int:quotation_id>/acceptance-document/", views.acceptance_document_download, name="operations-acceptance-document"),
    path("operations/orders/<int:order_id>/", views.order_tracking, name="operations-order"),
    path("operations/orders/<int:order_id>/confirmation.pdf", views.sales_order_download, name="operations-order-pdf"),
    path("operations/orders/<int:order_id>/delivery-note.pdf", views.delivery_note_download, name="operations-delivery-note"),
    path("operations/credit/", views.credit_management, name="operations-credit"),
    path("operations/invoices/", views.invoice_list, name="operations-invoices"),
    path("operations/invoices/<int:invoice_id>/payment/", views.payment_management, name="operations-payment"),
    path("operations/invoices/<int:invoice_id>/invoice.pdf", views.invoice_download, name="operations-invoice-pdf"),
    path("operations/reports/", views.reports, name="operations-reports"),
    path(
        "operations/reports/audit.csv",
        views.reports_audit_export,
        name="operations-reports-audit",
    ),
]

