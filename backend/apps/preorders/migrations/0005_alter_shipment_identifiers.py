from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("preorders", "0004_produceproduct_image")]

    operations = [
        migrations.AlterField(
            model_name="shipmentweek",
            name="code",
            field=models.CharField(blank=True, max_length=30, unique=True),
        ),
        migrations.AlterField(
            model_name="shipmentweek",
            name="name",
            field=models.CharField(blank=True, max_length=160),
        ),
    ]
