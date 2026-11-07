"""Approve all members of a batch atomically, before any worker can see them."""
import json
from django.core.serializers.json import DjangoJSONEncoder
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from .audit import record
from .domain import calculate_amounts
from .models import InvoiceBatch, Invoice
from .serializers import InvoiceSerializer


def normalized_items(items, scheduled_at):
    if not isinstance(items, list) or not 1 <= len(items) <= 500:
        raise ValidationError("Un lote debe contener entre 1 y 500 facturas.")
    result, seen = [], set()
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            raise ValidationError(f"Fila {index+1}: formato inválido.")
        serializer = InvoiceSerializer(data={**item, "scheduled_at": scheduled_at})
        if not serializer.is_valid():
            raise ValidationError({"row": index+1, "errors": serializer.errors})
        data = serializer.validated_data
        key = (data["client"].pk, data["concept"], data["period"])
        if key in seen:
            raise ValidationError(f"Fila {index+1}: cliente, concepto y período repetidos.")
        seen.add(key)
        data = {k: (v.pk if k == "client" else v) for k, v in data.items() if k not in ("source", "external_id")}
        result.append(json.loads(json.dumps(data, cls=DjangoJSONEncoder)))
    return result


def batch_preview(batch):
    return {"count": len(batch.items), "total": str(sum((calculate_amounts(i["net_amount"], i.get("vat_treatment", "exempt"))["total"] for i in batch.items), start=0)),
            "scheduled_at": batch.scheduled_at, "items": batch.items}


def create_batch(name, scheduled_at, items, actor):
    items = normalized_items(items, scheduled_at)
    with transaction.atomic():
        batch = InvoiceBatch.objects.create(name=name, scheduled_at=scheduled_at, items=items, created_by=actor)
        record(actor, "batch.created", batch, {"count": len(items)})
        return batch


def approve_batch(batch_id, actor):
    try:
        with transaction.atomic():
            batch = InvoiceBatch.objects.select_for_update().get(pk=batch_id)
            if batch.status == "approved":
                return batch
            if batch.status != "draft":
                raise ValidationError("El lote está cancelado.")
            if timezone.localtime(batch.scheduled_at).date() < timezone.localdate():
                raise ValidationError("La fecha del lote venció. Crear un lote con fecha actual o futura.")
            # Revalidate current customer status and duplicate constraints at approval.
            for index, item in enumerate(batch.items):
                serializer = InvoiceSerializer(data={**item, "scheduled_at": batch.scheduled_at,
                    "source": "batch", "external_id": f"{batch.pk}:{index}"})
                serializer.is_valid(raise_exception=True)
                serializer.save(created_by=actor, batch=batch)
            batch.status, batch.approved_by, batch.approved_at = "approved", actor, timezone.now()
            batch.save()
            record(actor, "batch.approved", batch, {"invoice_ids": list(batch.invoices.values_list("id", flat=True))})
            return batch
    except IntegrityError:
        raise ValidationError("El lote contiene una factura duplicada. No se creó ninguna factura del lote.") from None
