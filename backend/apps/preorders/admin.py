from django.contrib import admin

from .models import (
    CustomerCredit,
    Invoice,
    Payment,
    ProduceProduct,
    Quotation,
    QuotationAcceptance,
    QuotationLine,
    SalesOrder,
    SalesOrderItem,
    ShipmentEvent,
    ShipmentWeek,
    WeeklyCapacity,
)


admin.site.register(ProduceProduct)
admin.site.register(ShipmentWeek)
admin.site.register(WeeklyCapacity)
admin.site.register(CustomerCredit)
admin.site.register(Quotation)
admin.site.register(QuotationLine)
admin.site.register(QuotationAcceptance)
admin.site.register(SalesOrder)
admin.site.register(SalesOrderItem)
admin.site.register(ShipmentEvent)
admin.site.register(Invoice)
admin.site.register(Payment)
