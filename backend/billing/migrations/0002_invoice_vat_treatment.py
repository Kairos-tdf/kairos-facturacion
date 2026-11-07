from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("billing", "0001_initial")]
    operations = [
        # Existing invoices were created with 21%. Preserve their fiscal intent,
        # including pending or uncertain requests; only new invoices default to exempt.
        migrations.AddField(
            model_name="invoice", name="vat_treatment",
            field=models.CharField(max_length=16, choices=[("exempt", "Exento"), ("vat_21", "IVA 21%")], default="vat_21"),
            preserve_default=False,
        ),
        migrations.AlterField(
            model_name="invoice", name="vat_treatment",
            field=models.CharField(max_length=16, choices=[("exempt", "Exento"), ("vat_21", "IVA 21%")], default="exempt"),
        ),
    ]
