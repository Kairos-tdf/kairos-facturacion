from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("billing", "0004_invoice_archive")]
    operations = [migrations.CreateModel(name="InvoiceEmail", fields=[
        ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
        ("recipient", models.EmailField(max_length=254)), ("sender", models.EmailField(max_length=254)),
        ("message_id", models.CharField(max_length=254)),
        ("status", models.CharField(max_length=20, default="pending", choices=[(s, s) for s in ["pending", "not_configured", "sending", "sent", "error", "uncertain"]])),
        ("attempts", models.PositiveIntegerField(default=0)), ("next_attempt_at", models.DateTimeField(null=True, blank=True)),
        ("sent_at", models.DateTimeField(null=True, blank=True)), ("last_error", models.CharField(max_length=250, blank=True)),
        ("updated_at", models.DateTimeField(auto_now=True)),
        ("invoice", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name="delivery", to="billing.invoice")),
    ])]
