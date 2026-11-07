from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("billing", "0002_invoice_vat_treatment")]
    operations = [migrations.AlterField(
        model_name="client", name="document_type",
        field=models.PositiveSmallIntegerField(choices=[(80, "CUIT"), (96, "DNI"), (99, "Consumidor final sin identificar")]),
    )]
