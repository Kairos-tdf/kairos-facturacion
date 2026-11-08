export const BUSINESS_ZONE = "America/Argentina/Buenos_Aires";

export function dateKey(value = new Date()) {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: BUSINESS_ZONE,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(new Date(value));
  return ["year", "month", "day"]
    .map((key) => parts.find((part) => part.type === key).value)
    .join("-");
}

export function localInput(value = new Date()) {
  const time = new Intl.DateTimeFormat("en-GB", {
    timeZone: BUSINESS_ZONE,
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).format(new Date(value));
  return `${dateKey(value)}T${time}`;
}

// Inputs are explicitly Argentina time, regardless of the browser's timezone.
export const toISO = (value) => new Date(`${value}:00-03:00`).toISOString();
export const formatDate = (value) =>
  value
    ? new Intl.DateTimeFormat("es-AR", {
        timeZone: BUSINESS_ZONE,
        dateStyle: "medium",
        timeStyle: "short",
      }).format(new Date(value))
    : "—";
export const money = (value) =>
  new Intl.NumberFormat("es-AR", { style: "currency", currency: "ARS" }).format(
    Number(value || 0),
  );

export function monthCells(year, month) {
  const first = new Date(Date.UTC(year, month, 1));
  const offset = (first.getUTCDay() + 6) % 7;
  return Array.from({ length: 42 }, (_, index) => {
    const day = new Date(Date.UTC(year, month, 1 - offset + index));
    return {
      key: day.toISOString().slice(0, 10),
      day: day.getUTCDate(),
      current: day.getUTCMonth() === month,
    };
  });
}

export function invoiceDefaults(day = dateKey()) {
  return {
    client: "",
    concept: "Servicios",
    period: day.slice(0, 7),
    invoice_type: 6,
    net_amount: "",
    vat_treatment: "exempt",
    hours: null,
    hourly_rate: null,
    service_location: "",
    contract_reference: "",
    payment_terms: "",
    issue_date: day,
    service_from: `${day.slice(0, 7)}-01`,
    service_to: day,
    due_date: day,
    scheduled_at: `${day}T09:00`,
    email_subject: "",
    email_body: "",
  };
}
