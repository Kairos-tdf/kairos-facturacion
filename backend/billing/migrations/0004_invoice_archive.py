from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("billing", "0003_client_consumer_final")]
    operations = [migrations.CreateModel(name="InvoiceArchive", fields=[
        ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
        ("folder_id", models.CharField(max_length=200)), ("filename", models.CharField(max_length=200)),
        ("drive_file_id", models.CharField(blank=True, max_length=200)), ("drive_url", models.URLField(blank=True, max_length=500)),
        ("status", models.CharField(max_length=20, default="pending", choices=[(s, s) for s in ["pending", "not_configured", "uploaded", "error"]])),
        ("last_error", models.CharField(blank=True, max_length=250)), ("attempts", models.PositiveIntegerField(default=0)),
        ("updated_at", models.DateTimeField(auto_now=True)),
        ("invoice", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name="archive", to="billing.invoice")),
    ])]
