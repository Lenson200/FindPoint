from decimal import Decimal

from django.db import migrations


PRODUCTS = [
    ("Purple Passion Fruit", "PASSION", "5.00"),
    ("Mangoes", "MANGO", "4.00"),
    ("Bird's Eye / Habanero", "CHILLI", "5.00"),
    ("French Beans / Sugar Snaps", "BEANS", "5.00"),
    ("Matoke", "MATOKE", "20.00"),
    ("Mushrooms", "MUSHROOM", "3.00"),
    ("Arrowroots", "ARROWROOT", "10.00"),
    ("Hass Avocados", "AVOCADO", "4.00"),
]


def seed_products(apps, schema_editor):
    Product = apps.get_model("preorders", "ProduceProduct")
    for name, sku, box_weight in PRODUCTS:
        Product.objects.get_or_create(
            sku=sku,
            defaults={
                "name": name,
                "box_weight_kg": Decimal(box_weight),
                "selling_price_qar_per_kg": Decimal("0.00"),
            },
        )


class Migration(migrations.Migration):
    dependencies = [("preorders", "0001_initial")]

    operations = [migrations.RunPython(seed_products, migrations.RunPython.noop)]

