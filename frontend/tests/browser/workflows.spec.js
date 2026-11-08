import { test, expect } from "@playwright/test";

const customer = {
  id: 1,
  name: "Cliente Ejemplo",
  document_type: 80,
  document_number: "20987654321",
  vat_condition: 1,
  address: "Domicilio de prueba",
  email: "cliente@example.com",
  active: true,
};
const invoice = {
  id: 1,
  client: 1,
  customer_snapshot: customer,
  concept: "Servicio mensual",
  period: "2026-11",
  invoice_type: 1,
  point_of_sale: 1,
  net_amount: "100.00",
  vat_treatment: "vat_21",
  total_amount: "121.00",
  issue_date: "2026-11-07",
  service_from: "2026-11-01",
  service_to: "2026-11-07",
  due_date: "2026-11-17",
  scheduled_at: "2026-11-07T12:00:00Z",
  status: "authorized",
  number: 1,
  cae: "12345678901234",
  email_status: "sent",
  email_recipient: "test@example.com",
  drive_url: "",
  last_error: "",
  archive_error: "",
  email_error: "",
};

async function fixtures(page) {
  const writes = [];
  await page.route("**/api/**", async (route) => {
    const url = new URL(route.request().url()),
      path = url.pathname,
      method = route.request().method();
    if (path === "/api/session/")
      return route.fulfill({
        json: {
          authenticated: true,
          user: {
            id: 1,
            username: "operador",
            name: "Operador",
            can_operate: true,
            can_review: true,
            is_staff: true,
          },
        },
      });
    if (path === "/api/email-templates/preview/")
      return route.fulfill({
        json: {
          subject: "[PRUEBA] Mensaje mensual",
          body: "Hola Cliente de ejemplo, gracias por confiar en Kairos.",
        },
      });
    if (path.endsWith("/csv-format/"))
      return route.fulfill({
        json: {
          columns: [
            {
              key: "concept",
              label: "Descripción del servicio",
              required: true,
              description: "Texto del servicio.",
            },
            {
              key: "hours",
              label: "Horas",
              required: false,
              description: "Opcional. Se completa junto con hourly_rate.",
            },
            {
              key: "hourly_rate",
              label: "Tarifa",
              required: false,
              description: "Precio neto por hora.",
            },
          ],
          sample_rows: [
            {
              concept: "Ejemplo - Limpieza por horas",
              hours: "16.00",
              hourly_rate: "1500.00",
            },
          ],
          csv: "concept,hours,hourly_rate\nEjemplo - Limpieza por horas,16.00,1500.00",
          max_rows: 500,
          note: "Datos ficticios de ejemplo.",
        },
      });
    if (method !== "GET")
      writes.push({ path, body: route.request().postData(), method });
    if (path.includes("import-csv")) {
      if (url.searchParams.get("preview") === "true")
        return route.fulfill({
          json: {
            count: 1,
            total: "121.00",
            items: [
              {
                client: 1,
                concept: "Servicio CSV",
                net_amount: "100.00",
                vat_treatment: "vat_21",
              },
            ],
          },
        });
      return route.fulfill({
        status: 201,
        json: {
          id: 10,
          name: "Lote de servicios",
          status: "draft",
          scheduled_at: "2027-12-01T12:00:00Z",
          items: [{}],
        },
      });
    }
    if (path.endsWith("/preview/"))
      return route.fulfill({
        json: {
          count: 1,
          total: "121.00",
          scheduled_at: "2027-12-01T12:00:00Z",
          items: [
            {
              client: 1,
              concept: "Servicio CSV",
              period: "2027-12",
              invoice_type: 1,
              vat_treatment: "vat_21",
              net_amount: "100.00",
            },
          ],
        },
      });
    if (method !== "GET")
      return route.fulfill({
        json: {
          ...customer,
          ...((route.request().headers()["content-type"] || "").includes(
            "application/json",
          )
            ? route.request().postDataJSON()
            : {}),
        },
      });
    const resource = path.split("/")[2];
    const result =
      {
        clients: [customer],
        invoices: [invoice],
        batches: [],
        "recurring-plans": [],
        alerts: [],
        audit: [],
        "email-templates": [
          {
            id: 1,
            name: "Mensaje mensual",
            subject: "Tu factura de {{periodo}}",
            body: "Hola {{cliente}}, gracias por confiar en Kairos.",
            active: true,
          },
        ],
      }[resource] || [];
    await route.fulfill({
      json: { count: result.length, next: null, results: result },
    });
  });
  await page.goto("/#/inicio");
  await expect(
    page.getByRole("heading", { name: "Resumen de facturación" }),
  ).toBeVisible();
  return writes;
}

async function navigate(page, name) {
  const menu = page.getByRole("button", { name: "Abrir o cerrar menú" });
  if (await menu.isVisible()) await menu.click();
  await page
    .getByRole("navigation", { name: "Navegación principal" })
    .getByRole("link", { name, exact: true })
    .click();
}

test("navigation, client editing and history keep invoice snapshots", async ({
  page,
}) => {
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  const writes = await fixtures(page);
  await navigate(page, "Clientes");
  await page.getByRole("searchbox").fill("no existe");
  await expect(page.getByText("No encontramos clientes")).toBeVisible();
  await page.getByRole("searchbox").fill("Ejemplo");
  await page.getByRole("button", { name: "Editar", exact: true }).click();
  await page.getByLabel("Nombre o razón social").fill("Cliente actualizado");
  await page
    .getByRole("button", { name: "Guardar cliente", exact: true })
    .click();
  await expect(page.getByRole("status")).toContainText("Cliente guardado");
  expect(writes.find((write) => write.method === "PUT").path).toBe(
    "/api/clients/1/",
  );
  await page.getByRole("button", { name: "Historial", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Comprobantes de Cliente Ejemplo" }),
  ).toBeVisible();
  await navigate(page, "Facturas");
  await page.getByLabel(/^Estado/).selectOption("pending");
  await expect(
    page.getByText("No hay comprobantes para mostrar"),
  ).toBeVisible();
  await page.getByRole("button", { name: "Limpiar", exact: true }).click();
  await expect(
    page.getByText("Servicio mensual", { exact: false }).first(),
  ).toBeVisible();
  expect(errors).toEqual([]);
});

test("calendar date opens scheduling form with Argentina date", async ({
  page,
}) => {
  await fixtures(page);
  await navigate(page, "Calendario");
  const day = page.getByRole("button", {
    name: "Seleccionar 2026-11-18",
    exact: true,
  });
  // The calendar initially follows the current month. Move directly by the heading if needed.
  for (let attempts = 0; attempts < 12 && !(await day.count()); attempts++)
    await page.getByRole("button", { name: "Mes anterior" }).click();
  await day.click();
  await page
    .getByRole("button", { name: "Programar el 18/11/2026", exact: false })
    .click();
  await expect(
    page.getByRole("heading", { name: "Programar una factura" }),
  ).toBeVisible();
  await expect(page.getByLabel(/^Programar emisión/)).toHaveValue(
    "2026-11-18T09:00",
  );
  await expect(
    page.getByLabel("Período del servicio", { exact: true }),
  ).toHaveValue("2026-11");
});

test("invoice CSV needs validation, draft creation and explicit approval", async ({
  page,
}) => {
  const writes = await fixtures(page);
  await navigate(page, "Lotes e importaciones");
  await page.getByLabel(/^Programar emisión/).fill("2027-12-01T09:00");
  await page.getByLabel("Seleccionar archivo CSV").setInputFiles({
    name: "facturas.csv",
    mimeType: "text/csv",
    buffer: Buffer.from("document_type,document_number\n80,20987654321"),
  });
  await page.getByRole("button", { name: "Validar y ver previa" }).click();
  await expect(
    page.getByRole("heading", { name: "1 filas válidas", exact: false }),
  ).toBeVisible();
  expect(writes.some((write) => write.path.endsWith("/approve/"))).toBeFalsy();
  await page.getByRole("button", { name: "Guardar lote borrador" }).click();
  await expect(
    page.getByRole("heading", { name: "Vista previa · Lote de servicios" }),
  ).toBeVisible();
  expect(writes.some((write) => write.path.endsWith("/approve/"))).toBeFalsy();
  await page.getByRole("button", { name: "Aprobar y programar lote" }).click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page
    .getByRole("dialog")
    .getByRole("button", { name: "Aprobar y programar", exact: true })
    .click();
  await expect(page.getByRole("status")).toContainText("Lote aprobado");
  expect(
    writes.filter((write) => write.path.endsWith("/approve/")),
  ).toHaveLength(1);
});

test("dashboard, responsive navigation and calendar have no page overflow", async ({
  page,
}, testInfo) => {
  await fixtures(page);
  await expect(
    page.getByText("$ 121,00", { exact: false }).first(),
  ).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBeTruthy();
  await page.screenshot({
    path: `test-results/${testInfo.project.name}-resumen.png`,
    fullPage: true,
  });
  await navigate(page, "Calendario");
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBeTruthy();
  await page.screenshot({
    path: `test-results/${testInfo.project.name}-calendario.png`,
    fullPage: true,
  });
});

test("templates can be applied and customized on a new invoice", async ({
  page,
}) => {
  await fixtures(page);
  await navigate(page, "Facturas");
  await page
    .getByRole("button", { name: "Nueva factura", exact: false })
    .click();
  await page
    .getByText("Personalizar mensaje de correo", { exact: true })
    .click();
  await page.getByLabel(/^Plantilla/).selectOption("1");
  await expect(page.getByLabel("Mensaje", { exact: true })).toHaveValue(
    "Hola {{cliente}}, gracias por confiar en Kairos.",
  );
  await page
    .getByLabel("Mensaje", { exact: true })
    .fill("Hola {{cliente}}, muchas gracias por este mes.");
  await page
    .getByRole("button", { name: "Ver vista previa del correo" })
    .click();
  await expect(page.locator(".mail-preview")).toContainText(
    "muchas gracias por este mes",
  );
  await expect(page.locator(".mail-preview")).toContainText(
    "NO tiene validez fiscal",
  );
});

test("cleaning invoice switches between one service and hourly calculation", async ({
  page,
}) => {
  await fixtures(page);
  await navigate(page, "Facturas");
  await page
    .getByRole("button", { name: "Nueva factura", exact: false })
    .click();
  await page.getByLabel(/^Forma de calcular el servicio/).selectOption("hours");
  await page.getByLabel("Horas realizadas", { exact: true }).fill("16");
  await page.getByLabel(/^Tarifa neta por hora/).fill("1500");
  await expect(
    page.getByLabel("Importe neto · ARS", { exact: true }),
  ).toHaveValue("24000.00");
  await expect(
    page.getByLabel("Importe neto · ARS", { exact: true }),
  ).toHaveAttribute("readonly", "");
  await page.getByLabel(/^Lugar del servicio/).fill("Sede Centro");
  await page.getByLabel(/^Contrato \/ orden de compra/).fill("LIM-001");
  await page.getByLabel(/^Condición de venta/).fill("Cuenta corriente");
  await page.getByLabel(/^Forma de calcular el servicio/).selectOption("fixed");
  await expect(
    page.getByLabel("Horas realizadas", { exact: true }),
  ).toHaveCount(0);
  await expect(
    page.getByLabel("Importe neto · ARS", { exact: true }),
  ).not.toHaveAttribute("readonly");
});

test("CSV example is visible before selecting a file and export follows filters", async ({
  page,
}) => {
  const writes = await fixtures(page);
  await navigate(page, "Lotes e importaciones");
  await page
    .getByRole("button", { name: "Ver formato y ejemplo", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Formato aceptado" }),
  ).toBeVisible();
  await expect(
    page.getByText("Ejemplo - Limpieza por horas", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("link", { name: "Descargar este ejemplo" }),
  ).toHaveAttribute("href", "/api/batches/csv-template/");
  expect(writes).toHaveLength(0);
  await navigate(page, "Facturas");
  await page.getByLabel(/^Estado/).selectOption("pending");
  await expect(
    page.getByRole("link", { name: "Exportar CSV", exact: true }),
  ).toHaveAttribute("href", /status=pending/);
});
