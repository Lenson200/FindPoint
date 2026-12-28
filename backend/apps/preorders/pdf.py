from io import BytesIO

from django.conf import settings
from django.contrib.staticfiles import finders
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from django.db.models import Sum
from .models import SalesOrderItem

BRAND_NAVY = colors.HexColor("#092b49")
BRAND_BLUE = colors.HexColor("#176b9f")
BRAND_GOLD = colors.HexColor("#c4932e")


def _logo_path():
    path = settings.BASE_DIR / "apps" / "preorders" / "static" / "preorders" / "logo.png"
    if path.exists():
        return str(path)
    return finders.find("preorders/logo.png")


def quotation_pdf(quotation):
    output = BytesIO()
    document = SimpleDocTemplate(
        output,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
    )
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            "BrandTitle",
            parent=styles["Title"],
            fontName="Helvetica-Bold",
            textColor=BRAND_NAVY,
            fontSize=22,
            leading=25,
            alignment=TA_RIGHT,
        )
    )
    story = []
    logo_path = _logo_path()
    header = []
    if logo_path:
        header.append(Image(logo_path, width=25 * mm, height=25 * mm))
    header.append(
        Paragraph(
            "FINDPOINT<br/><font size='9'>TRADING &amp; SERVICES</font>",
            styles["BrandTitle"],
        )
    )
    header_table = Table(
        [header],
        colWidths=[95 * mm, 75 * mm] if logo_path else [166 * mm],
    )
    header_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (0, 0), (0, 0), "LEFT"),
                ("ALIGN", (-1, 0), (-1, 0), "RIGHT"),
            ]
        )
    )
    story.extend([header_table, Spacer(1, 8 * mm)])
    story.append(Paragraph("QUOTATION", styles["BrandTitle"]))
    story.append(Spacer(1, 4 * mm))
    metadata = Table(
        [
            ["Quotation No", quotation.reference, "Shipment", quotation.shipment.name],
            ["Date", quotation.issued_at.strftime("%d %b %Y"), "Valid until", quotation.expires_at.strftime("%d %b %Y %H:%M")],
            ["Customer", quotation.company_name, "Contact", quotation.contact_name],
            ["Email", quotation.customer_email, "Phone", quotation.phone],
        ],
        colWidths=[25 * mm, 58 * mm, 25 * mm, 58 * mm],
    )
    metadata.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#edf3f7")),
                ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#edf3f7")),
                ("TEXTCOLOR", (0, 0), (-1, -1), BRAND_NAVY),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#d7e2e9")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.extend([metadata, Spacer(1, 6 * mm)])
    rows = [["Product / specification", "Requested", "Actual", "Boxes", "QAR/kg", "Amount"]]
    for line in quotation.lines.select_related("product"):
        rows.append(
            [
                f"{line.product.name}\n{line.box_weight_kg:g} kg box",
                f"{line.requested_quantity_kg:g} kg",
                f"{line.actual_quantity_kg:g} kg",
                str(line.boxes),
                f"{line.unit_price_qar_per_kg:,.2f}",
                f"{line.line_total_qar:,.2f}",
            ]
        )
    rows.extend(
        [
            ["", "", "", "", "Delivery", f"{quotation.delivery_charge_qar:,.2f}"],
            ["", "", "", "", "Total QAR", f"{quotation.total_qar:,.2f}"],
        ]
    )
    line_table = Table(
        rows,
        colWidths=[54 * mm, 23 * mm, 22 * mm, 15 * mm, 22 * mm, 30 * mm],
        repeatRows=1,
    )
    line_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), BRAND_NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (-2, -2), (-1, -1), "Helvetica-Bold"),
                ("BACKGROUND", (-2, -2), (-1, -1), colors.HexColor("#fff4df")),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.45, colors.HexColor("#dce5ea")),
                ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.extend([line_table, Spacer(1, 6 * mm)])
    terms = Table(
        [
            ["Delivery", quotation.get_delivery_option_display()],
            ["Location", quotation.delivery_address],
            ["Payment", quotation.get_payment_terms_display()],
            ["Shipment deadline", quotation.shipment.order_deadline.strftime("%d %b %Y %H:%M")],
            ["Estimated delivery", quotation.shipment.estimated_delivery_date.strftime("%d %b %Y")],
            [
                "Preferred delivery",
                (
                    quotation.preferred_delivery_at.strftime("%d %b %Y %H:%M")
                    if quotation.preferred_delivery_at
                    else quotation.delivery_window
                    or quotation.shipment.estimated_delivery_date.strftime("%d %b %Y")
                ),
            ],
        ],
        colWidths=[35 * mm, 131 * mm],
    )
    terms.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#edf3f7")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.45, colors.HexColor("#dce5ea")),
                ("PADDING", (0, 0), (-1, -1), 5),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.extend([terms, Spacer(1, 5 * mm)])
    story.append(Paragraph("Commercial terms", styles["Heading3"]))
    story.append(Paragraph(quotation.terms_snapshot, styles["BodyText"]))
    story.append(Spacer(1, 5 * mm))
    story.append(Paragraph("Customer acceptance", styles["Heading3"]))
    story.append(
        Paragraph(
            "I confirm that I accept the quantities, packaging specifications, prices, "
            "delivery and commercial terms stated in this quotation.",
            styles["BodyText"],
        )
    )
    story.append(Spacer(1, 6 * mm))
    signature = Table(
        [
            ["Customer name", "Signature / company stamp", "Date"],
            ["________________________", "________________________", "________________"],
        ],
        colWidths=[56 * mm, 70 * mm, 40 * mm],
        rowHeights=[8 * mm, 15 * mm],
    )
    signature.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.45, colors.HexColor("#dce5ea")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TEXTCOLOR", (0, 0), (-1, 0), BRAND_NAVY),
            ]
        )
    )
    story.append(signature)
    document.build(story)
    return output.getvalue()


def document_pdf(title, reference, rows, details, total_label=None, total_value=None):
    output = BytesIO()
    document = SimpleDocTemplate(
        output,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
    )
    styles = getSampleStyleSheet()
    story = []
    logo_path = _logo_path()
    heading = Paragraph(
        f"<b><font color='#092b49'>FINDPOINT TRADING &amp; SERVICES</font></b>",
        styles["Heading1"],
    )
    if logo_path:
        brand = Table(
            [[Image(logo_path, width=24 * mm, height=24 * mm), heading]],
            colWidths=[30 * mm, 140 * mm],
        )
    else:
        brand = Table([[heading]], colWidths=[170 * mm])
    brand.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    story.extend([brand, Spacer(1, 7 * mm), Paragraph(title, styles["Title"])])
    story.append(Paragraph(f"Reference: {reference}", styles["Heading3"]))
    metadata = Table(
        [[label, value] for label, value in details],
        colWidths=[45 * mm, 125 * mm],
    )
    metadata.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#edf3f7")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.45, colors.HexColor("#dce5ea")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.extend([metadata, Spacer(1, 7 * mm)])
    if rows:
        table = Table(rows, repeatRows=1)
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), BRAND_NAVY),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.45, colors.HexColor("#dce5ea")),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("PADDING", (0, 0), (-1, -1), 6),
                    ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
                ]
            )
        )
        story.append(table)
    if total_label and total_value is not None:
        story.extend(
            [
                Spacer(1, 5 * mm),
                Table(
                    [[total_label, total_value]],
                    colWidths=[135 * mm, 35 * mm],
                    style=[
                        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fff4df")),
                        ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
                        ("ALIGN", (1, 0), (1, 0), "RIGHT"),
                        ("BOX", (0, 0), (-1, -1), 0.6, BRAND_GOLD),
                        ("PADDING", (0, 0), (-1, -1), 7),
                    ],
                ),
            ]
        )
    document.build(story)
    return output.getvalue()


def sales_order_pdf(order):
    rows = [["Product", "Boxes", "Quantity kg", "QAR/kg", "Amount"]]
    rows.extend(
        [
            [
                item.product.name,
                str(item.boxes),
                f"{item.actual_quantity_kg:,.2f}",
                f"{item.unit_price_qar_per_kg:,.2f}",
                f"{item.line_total_qar:,.2f}",
            ]
            for item in order.items.select_related("product")
        ]
    )
    return document_pdf(
        "SALES ORDER CONFIRMATION",
        order.reference,
        rows,
        [
            ("Customer", order.quotation.company_name),
            ("Quotation", order.quotation.reference),
            ("Shipment", order.quotation.shipment.name),
            ("Delivery", order.quotation.get_delivery_option_display()),
            ("Payment", order.quotation.get_payment_terms_display()),
            ("Status", order.get_status_display()),
        ],
        "Total QAR",
        f"{order.quotation.total_qar:,.2f}",
    )


def invoice_pdf(invoice):
    rows = [["Description", "Quantity kg", "QAR/kg", "Amount"]]
    rows.extend(
        [
            [
                line.product.name,
                f"{line.actual_quantity_kg:,.2f}",
                f"{line.unit_price_qar_per_kg:,.2f}",
                f"{line.line_total_qar:,.2f}",
            ]
            for line in invoice.quotation.lines.select_related("product")
        ]
    )
    rows.append(
        ["Delivery", "", "", f"{invoice.quotation.delivery_charge_qar:,.2f}"]
    )
    return document_pdf(
        "INVOICE",
        invoice.reference,
        rows,
        [
            ("Customer", invoice.quotation.company_name),
            ("Invoice date", str(invoice.invoice_date)),
            ("Due date", str(invoice.due_date)),
            ("Quotation", invoice.quotation.reference),
            ("Payment terms", invoice.quotation.get_payment_terms_display()),
            (
                "Preferred delivery",
                (
                    invoice.quotation.preferred_delivery_at.strftime("%d %b %Y %H:%M")
                    if invoice.quotation.preferred_delivery_at
                    else invoice.quotation.delivery_window
                    or str(invoice.quotation.shipment.estimated_delivery_date)
                ),
            ),
        ],
        "Balance due QAR",
        f"{invoice.balance_due_qar:,.2f}",
    )


def delivery_note_pdf(order):
    rows = [["Product", "Boxes", "Quantity kg", "Received"]]
    rows.extend(
        [
            [item.product.name, str(item.boxes), f"{item.actual_quantity_kg:,.2f}", ""]
            for item in order.items.select_related("product")
        ]
    )
    return document_pdf(
        "DELIVERY NOTE",
        f"DN-{order.reference}",
        rows,
        [
            ("Sales order", order.reference),
            ("Customer", order.quotation.company_name),
            ("Delivery address", order.quotation.delivery_address),
            ("Delivery option", order.quotation.get_delivery_option_display()),
            ("Shipment", order.quotation.shipment.name),
        ],
    )


def supplier_purchase_pdf(shipment):
    quantities = (
        SalesOrderItem.objects.filter(
            order__quotation__shipment=shipment,
            order__quotation__status="confirmed",
        )
        .exclude(order__status="cancelled")
        .values("product__name", "product__box_weight_kg", "product__purchase_price_usd_per_kg")
        .annotate(quantity=Sum("actual_quantity_kg"), boxes=Sum("boxes"))
        .order_by("product__name")
    )
    rows = [["Product", "Box kg", "Boxes", "Total kg", "Target USD/kg", "Target USD"]]
    total = 0
    for row in quantities:
        amount = row["quantity"] * row["product__purchase_price_usd_per_kg"]
        total += amount
        rows.append(
            [
                row["product__name"],
                f"{row['product__box_weight_kg']:,.2f}",
                str(row["boxes"]),
                f"{row['quantity']:,.2f}",
                f"{row['product__purchase_price_usd_per_kg']:,.2f}",
                f"{amount:,.2f}",
            ]
        )
    return document_pdf(
        "SUPPLIER PURCHASE ORDER",
        shipment.code,
        rows,
        [
            ("Shipment", shipment.name),
            ("Origin", shipment.origin_country),
            ("Order deadline", shipment.order_deadline.strftime("%d %b %Y %H:%M")),
            ("Departure", str(shipment.departure_date)),
            ("Estimated arrival", str(shipment.estimated_arrival_date)),
        ],
        "Target total USD",
        f"{total:,.2f}",
    )

