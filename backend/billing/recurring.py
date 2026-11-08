import calendar
from datetime import datetime, timedelta
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from .audit import record, notify, resolve_notice
from .batches import create_batch, approve_batch
from .models import RecurringPlan, RecurringRun


def month_date(year, month, day=1):
    index = year * 12 + month - 1
    year, month = divmod(index, 12)
    return datetime(year, month+1, min(day, calendar.monthrange(year, month+1)[1])).date()


def advance(plan):
    local = timezone.localtime(plan.next_run_at)
    next_date = month_date(local.year, local.month+1, plan.billing_day)
    plan.next_run_at = timezone.make_aware(datetime.combine(next_date, plan.billing_time))
    plan.last_error = ""
    plan.save(update_fields=["next_run_at", "last_error"])


def generate_due_plans(now=None):
    now = now or timezone.now()
    for plan_id in RecurringPlan.objects.filter(active=True, next_run_at__lte=now).values_list("id", flat=True)[:100]:
        with transaction.atomic():
            plan = RecurringPlan.objects.select_for_update().get(pk=plan_id)
            if not plan.active or plan.next_run_at > now:
                continue
            scheduled = timezone.localtime(plan.next_run_at)
            period_date = month_date(scheduled.year, scheduled.month+plan.period_offset)
            period = period_date.strftime("%Y-%m")
            run, _ = RecurringRun.objects.get_or_create(plan=plan, period=period)
            if run.status == "generated":
                advance(plan)
                continue
            if scheduled.date() < timezone.localtime(now).date():
                plan.active, plan.last_error = False, "La ejecución venció: revisar importe y reprogramar la regla."
                plan.save(update_fields=["active", "last_error"])
                run.status, run.last_error = "blocked", plan.last_error
                run.save()
                record(None, "recurring.paused_late", plan, {"period": period})
                notify(f"recurring:{plan.pk}", f"{plan.name}: {plan.last_error}")
                continue
            amount = plan.fixed_net_amount
            if plan.amount_mode == "variable":
                approved = plan.amounts.filter(period=period).first()
                amount = approved.net_amount if approved else None
            if amount is None:
                plan.last_error = f"Falta importe aprobado para {period}."
                plan.save(update_fields=["last_error"])
                run.status, run.last_error = "waiting", plan.last_error
                run.save()
                notify(f"recurring:{plan.pk}", f"{plan.name}: {plan.last_error}")
                continue
            try:
                # Savepoint ensures an invalid batch cannot leave partial work.
                with transaction.atomic():
                    batch = create_batch(f"{plan.name} - {period}", plan.next_run_at, [{
                        "client": plan.client_id, "concept": plan.concept, "period": period,
                        "invoice_type": plan.invoice_type, "vat_treatment": plan.vat_treatment, "net_amount": str(amount),
                        "email_subject": plan.email_subject, "email_body": plan.email_body,
                        "service_location": plan.service_location, "contract_reference": plan.contract_reference, "payment_terms": plan.payment_terms,
                        "issue_date": scheduled.date().isoformat(), "service_from": period_date.isoformat(),
                        "service_to": month_date(period_date.year, period_date.month, 31).isoformat(),
                        "due_date": max(scheduled.date()+timedelta(days=plan.due_days), month_date(period_date.year, period_date.month, 31)).isoformat(),
                    }], plan.created_by)
                    approve_batch(batch.pk, plan.created_by)
            except ValidationError:
                plan.active, plan.last_error = False, "No se pudo generar el lote. Revisar datos o facturas duplicadas."
                plan.save(update_fields=["active", "last_error"])
                run.status, run.last_error = "blocked", plan.last_error
                run.save()
                record(None, "recurring.blocked", plan, {"period": period})
                notify(f"recurring:{plan.pk}", f"{plan.name}: {plan.last_error}")
                continue
            run.status, run.batch, run.last_error = "generated", batch, ""
            run.save()
            record(None, "recurring.generated", plan, {"period": period, "batch_id": batch.pk})
            resolve_notice(f"recurring:{plan.pk}")
            advance(plan)
