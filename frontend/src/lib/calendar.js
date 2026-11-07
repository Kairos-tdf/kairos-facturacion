import { dateKey } from "./dates.js";

// A rule is an intention; only its next run is shown, never invented future invoices.
export function calendarEvents(invoices, batches, plans) {
  return [
    ...invoices
      .filter((item) => item.status !== "cancelled")
      .map((item) => ({
        id: `invoice-${item.id}`,
        kind: "invoice",
        date: dateKey(item.scheduled_at),
        at: item.scheduled_at,
        title: item.customer_snapshot?.name || `Factura #${item.id}`,
        subtitle: item.concept,
        status: item.status,
        record: item,
      })),
    ...batches
      .filter((item) => item.status === "draft")
      .map((item) => ({
        id: `batch-${item.id}`,
        kind: "batch",
        date: dateKey(item.scheduled_at),
        at: item.scheduled_at,
        title: item.name,
        subtitle: `${item.items.length} facturas · sin aprobar`,
        status: "draft",
        record: item,
      })),
    ...plans
      .filter((item) => item.active)
      .map((item) => ({
        id: `plan-${item.id}`,
        kind: "plan",
        date: dateKey(item.next_run_at),
        at: item.next_run_at,
        title: item.name,
        subtitle: "Próxima ejecución mensual",
        status: "active",
        record: item,
      })),
  ].sort((a, b) => a.at.localeCompare(b.at));
}
