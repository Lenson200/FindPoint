from django.core.validators import FileExtensionValidator
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("catalogue", "0003_category_created_at_category_updated_at_and_more")]

    operations = [
        migrations.AddField(
            model_name="product",
            name="image",
            field=models.FileField(
                blank=True,
                upload_to="product-images/%Y/%m/",
                validators=[FileExtensionValidator(["jpg", "jpeg", "png", "webp"])],
            ),
        ),
    ]
