from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True
    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name="Client", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("name", models.CharField(max_length=160)),
            ("document_type", models.PositiveSmallIntegerField(choices=[(80, "CUIT"), (96, "DNI")])),
            ("document_number", models.CharField(max_length=11)),
            ("vat_condition", models.PositiveSmallIntegerField()),
            ("address", models.CharField(max_length=240)), ("email", models.EmailField(max_length=254)),
            ("active", models.BooleanField(default=True))],
            options={"constraints": [models.UniqueConstraint(fields=("document_type", "document_number"), name="unique_client_document")]}),
        migrations.CreateModel(name="FiscalSequence", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("point_of_sale", models.PositiveIntegerField()), ("invoice_type", models.PositiveSmallIntegerField())],
            options={"constraints": [models.UniqueConstraint(fields=("point_of_sale", "invoice_type"), name="unique_sequence")]}),
        migrations.CreateModel(name="Invoice", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("customer_snapshot", models.JSONField(default=dict)), ("issuer_snapshot", models.JSONField(default=dict)),
            ("source", models.CharField(default="manual", max_length=40)), ("external_id", models.CharField(blank=True, max_length=100)),
            ("concept", models.CharField(max_length=200)), ("period", models.CharField(max_length=7)),
            ("invoice_type", models.PositiveSmallIntegerField(choices=[(1, "A"), (6, "B")])),
            ("point_of_sale", models.PositiveIntegerField()), ("net_amount", models.DecimalField(decimal_places=2, max_digits=14)),
            ("hours", models.DecimalField(blank=True, null=True, decimal_places=2, max_digits=10)),
            ("hourly_rate", models.DecimalField(blank=True, null=True, decimal_places=2, max_digits=14)),
            ("issue_date", models.DateField()), ("service_from", models.DateField()), ("service_to", models.DateField()),
            ("due_date", models.DateField()), ("scheduled_at", models.DateTimeField()),
            ("status", models.CharField(default="pending", max_length=16, choices=[(s,s) for s in ["pending", "processing", "authorized", "rejected", "uncertain", "blocked"]])),
            ("number", models.PositiveIntegerField(null=True)), ("request_payload", models.JSONField(default=dict)),
            ("cae", models.CharField(blank=True, max_length=20)), ("cae_expiry", models.CharField(blank=True, max_length=8)),
            ("observations", models.JSONField(default=dict)), ("last_error", models.CharField(blank=True, max_length=250)),
            ("attempts", models.PositiveIntegerField(default=0)), ("created_at", models.DateTimeField(auto_now_add=True)),
            ("updated_at", models.DateTimeField(auto_now=True)),
            ("client", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="billing.client")),
            ("created_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL))],
            options={"ordering": ["-created_at"], "constraints": [
                models.UniqueConstraint(fields=("client", "concept", "period"), name="unique_billable_period"),
                models.UniqueConstraint(fields=("source", "external_id"), condition=~models.Q(external_id=""), name="unique_external_origin"),
                models.UniqueConstraint(fields=("point_of_sale", "invoice_type", "number"), condition=models.Q(number__isnull=False), name="unique_fiscal_number"),
                models.CheckConstraint(condition=models.Q(net_amount__gt=0), name="positive_net_amount")]}),
    ]
