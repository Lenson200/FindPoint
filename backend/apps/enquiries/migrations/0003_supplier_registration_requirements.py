from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("enquiries", "0002_enquiry_assigned_to_enquiry_department_enquiry_notes")
    ]

    operations = [
        migrations.AddField(
            model_name="supplierregistration",
            name="contact_job_title",
            field=models.CharField(blank=True, max_length=120),
        ),
        migrations.AddField(
            model_name="supplierregistration",
            name="country_of_supply",
            field=models.CharField(blank=True, max_length=100),
        ),
        migrations.AddField(
            model_name="supplierregistration",
            name="tax_number",
            field=models.CharField(blank=True, max_length=80),
        ),
        migrations.AddField(
            model_name="supplierregistration",
            name="years_in_business",
            field=models.PositiveSmallIntegerField(default=0),
        ),
        migrations.AddField(
            model_name="supplierregistration",
            name="minimum_order_value",
            field=models.DecimalField(decimal_places=2, default=0, max_digits=12),
        ),
        migrations.AddField(
            model_name="supplierregistration",
            name="lead_time_days",
            field=models.PositiveSmallIntegerField(default=1),
        ),
        migrations.AddField(
            model_name="supplierregistration",
            name="monthly_capacity",
            field=models.CharField(blank=True, max_length=180),
        ),
        migrations.AddField(
            model_name="supplierregistration",
            name="certifications",
            field=models.TextField(blank=True),
        ),
        migrations.AddField(
            model_name="supplierregistration",
            name="quality_assurance",
            field=models.TextField(blank=True),
        ),
        migrations.AddField(
            model_name="supplierregistration",
            name="payment_terms",
            field=models.CharField(blank=True, max_length=180),
        ),
        migrations.AddField(
            model_name="supplierregistration",
            name="requirements_accepted",
            field=models.BooleanField(default=False),
        ),
    ]
