export const defaultSubject = "Kairos - Factura {{numero}} - {{periodo}}";
export const defaultBody =
  "Hola {{cliente}},\n\nAdjuntamos la factura {{numero}}, correspondiente al período {{periodo}}.\nImporte total: {{total}}.\n\nSaludos,\nKairos";
export const variables = [
  "cliente",
  "periodo",
  "total",
  "numero",
  "vencimiento",
  "concepto",
];

export function previewMessage(subject, body, context = {}) {
  const values = {
    cliente: "Cliente de ejemplo",
    periodo: "2026-11",
    total: "ARS 121,00",
    numero: "(número pendiente)",
    vencimiento: "10/12/2026",
    concepto: "Servicios",
    ...context,
  };
  const render = (text) =>
    text.replace(
      /\{\{\s*([a-z_]+)\s*\}\}/g,
      (match, key) => values[key] ?? match,
    );
  return {
    subject: `[PRUEBA - SIN VALIDEZ FISCAL] ${render(subject || defaultSubject).replace(/[\r\n]/g, " ")}`,
    body: `${render(body || defaultBody)}\n\nEste comprobante fue emitido en HOMOLOGACIÓN y NO tiene validez fiscal.\nNo corresponde realizar ningún pago por esta prueba.`,
  };
}
