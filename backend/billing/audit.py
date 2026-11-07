from django.core.serializers.json import DjangoJSONEncoder
import json
from .models import AuditEvent, BillingAlert


def record(actor, action, obj, details=None):
    AuditEvent.objects.create(actor=actor, action=action, object_type=obj._meta.model_name, object_id=obj.pk,
        details=json.loads(json.dumps(details or {}, cls=DjangoJSONEncoder)))


def notify(key, message):
    BillingAlert.objects.update_or_create(key=key, defaults={"message": message[:500], "resolved": False})


def resolve_notice(key):
    BillingAlert.objects.filter(key=key).update(resolved=True)
