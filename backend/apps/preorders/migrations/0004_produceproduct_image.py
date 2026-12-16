from decimal import Decimal

from django.db import migrations, models


PRODUCTS = [
    ("PASSION", "Purple Passion Fruit", "Export Grade 1, unwrinkled, 5 kg carton", "5.00", "preorders/products/passion.jpg"),
    ("MANGO", "Tree-Ripened Mangoes", "Apple or Kent variety, export grade, 4 kg box", "4.00", "preorders/products/mango.jpg"),
    ("CHILLI", "Bird's Eye / Habanero Chilies", "Freshly picked, bright color, 5 kg perforated box", "5.00", "preorders/products/chili.jpg"),
    ("BEANS", "French Beans / Sugar Snaps", "Fine / Extra-Fine, hand-trimmed, 5 kg carton", "5.00", "preorders/products/beans.jpg"),
    ("MATOKE", "Matoke (Green Cooking Bananas)", "Highland green, washed & de-handed, 20 kg box", "20.00", "preorders/products/matoke.jpg"),
    ("MUSHROOM", "Fresh Mushrooms", "White Button or Oyster, breathable punnets, 3 kg box", "3.00", "preorders/products/mushrooms.jpg"),
    ("ARROWROOT", "Arrowroots (Nduma)", "Washed, brushed, 100% soil-free, 10 kg carton", "10.00", "preorders/products/arrowroots.jpg"),
    ("AVOCADO", "Hass Avocados", "Export Grade 1 (Sizes 16–22), high dry matter, 4 kg box", "4.00", "preorders/products/avocado.jpg"),
    ("SWEETPOTATO", "Sweet Potatoes", "Orange-Fleshed (OFSP) or Red Skin, washed, 10 kg box", "10.00", "preorders/products/sweet-potato.jpg"),
    ("HERBS", "Herbs (Rosemary, Basil, Mint, Thyme)", "Fine / Extra-Fine, hand-trimmed, 5 kg carton", "5.00", "preorders/products/herbs.jpg"),
]


def populate_products(apps, schema_editor):
    Product = apps.get_model("preorders", "ProduceProduct")
    for sku, name, description, box_weight, image in PRODUCTS:
        product = Product.objects.filter(sku=sku).first()
        if product is None:
            product = Product(
                sku=sku,
                purchase_price_usd_per_kg=Decimal("0.00"),
                selling_price_qar_per_kg=Decimal("0.00"),
            )
        product.name = name
        product.description = description
        product.box_weight_kg = Decimal(box_weight)
        product.image = image
        product.save()


class Migration(migrations.Migration):
    dependencies = [("preorders", "0003_shipmentweek_usd_to_qar_rate")]

    operations = [
        migrations.AddField(
            model_name="produceproduct",
            name="image",
            field=models.CharField(blank=True, max_length=240),
        ),
        migrations.RunPython(populate_products, migrations.RunPython.noop),
    ]
