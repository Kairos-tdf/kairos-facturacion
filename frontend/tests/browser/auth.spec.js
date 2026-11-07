import { test, expect } from "@playwright/test";

test("login and logout use app screens without exposing billing before login", async ({
  page,
}, testInfo) => {
  let signedIn = false;
  await page.route("**/api/**", async (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path === "/api/session/")
      return route.fulfill({
        json: {
          authenticated: signedIn,
          user: signedIn ? { name: "Operador", id: 1 } : null,
        },
      });
    if (path === "/api/login/") {
      signedIn = true;
      return route.fulfill({
        json: { authenticated: true, user: { name: "Operador", id: 1 } },
      });
    }
    if (path === "/api/logout/") {
      signedIn = false;
      return route.fulfill({ json: { authenticated: false } });
    }
    return route.fulfill({ json: { count: 0, next: null, results: [] } });
  });
  await page.goto("/#/ingresar");
  await expect(
    page.getByRole("heading", { name: "Bienvenido de nuevo" }),
  ).toBeVisible();
  await expect(
    page.getByRole("navigation", { name: "Navegación principal" }),
  ).toHaveCount(0);
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBeTruthy();
  await page.screenshot({
    path: `test-results/${testInfo.project.name}-login.png`,
    fullPage: true,
  });
  await page.getByLabel("Usuario", { exact: true }).fill("operador");
  await page.getByLabel(/^Contraseña/).fill("Clave-de-prueba-123!");
  await page
    .getByRole("button", { name: "Iniciar sesión", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Resumen de facturación" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Salir", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Bienvenido de nuevo" }),
  ).toBeVisible();
});

test("signup confirms matching passwords and shows pending approval", async ({
  page,
}) => {
  let requests = 0;
  await page.route("**/api/**", async (route) => {
    if (route.request().url().includes("/signup/")) {
      requests++;
      return route.fulfill({
        status: 201,
        json: {
          pending_approval: true,
          detail:
            "Solicitud registrada. Un administrador debe activar tu cuenta y asignarte permisos.",
        },
      });
    }
    return route.fulfill({ json: { authenticated: false, user: null } });
  });
  await page.goto("/#/registro");
  await page.getByLabel("Nombre y apellido").fill("Usuario de prueba");
  await page.getByLabel("Correo de trabajo").fill("prueba@example.com");
  await page.getByLabel("Usuario", { exact: true }).fill("nuevo");
  await page.getByLabel(/^Contraseña/).fill("Una-clave-para-prueba-123!");
  await page.getByLabel("Confirmar contraseña").fill("Una-clave-distinta-123!");
  await page.getByRole("button", { name: "Solicitar acceso" }).click();
  await expect(page.getByRole("alert")).toContainText("no coinciden");
  expect(requests).toBe(0);
  await page
    .getByLabel("Confirmar contraseña")
    .fill("Una-clave-para-prueba-123!");
  await page.getByRole("button", { name: "Solicitar acceso" }).click();
  await expect(page.getByRole("status")).toContainText(
    "Un administrador debe activar",
  );
  expect(requests).toBe(1);
  await expect(
    page.getByRole("navigation", { name: "Navegación principal" }),
  ).toHaveCount(0);
});
