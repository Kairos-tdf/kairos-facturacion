// Read-only smoke check against the local pilot. No fiscal or email operations.
// Credentials stay in memory. No storage state or traces are written to disk.
import { readFile } from 'node:fs/promises'
import { chromium, request, expect } from '@playwright/test'

if (!process.argv.includes('--local')) throw new Error('Requiere --local para comprobar el piloto.')
const baseURL = 'http://localhost:8081'
const password = (await readFile(new URL('../../secrets/admin-password.txt', import.meta.url), 'utf8')).trim()
const api = await request.newContext({ baseURL })
const response = await api.get('/api/session/')
if (response.status() !== 200) throw new Error('No se pudo obtener la sesión.')
const csrf = (await api.storageState()).cookies.find(cookie => cookie.name === 'csrftoken').value
const login = await api.post('/api/login/', { headers: { 'X-CSRFToken': csrf, Origin: baseURL }, data: { username: 'kairos-admin', password } })
if (login.status() !== 200) throw new Error(`Login falló: ${login.status()}`)
const browser = await chromium.launch()
try {
  const context = await browser.newContext({ storageState: await api.storageState(), viewport: { width: 1440, height: 1000 } })
  const page = await context.newPage()
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  for (const [path, heading] of [
    ['inicio', 'Resumen de facturación'], ['clientes', 'Clientes'], ['facturas', 'Facturas'],
    ['calendario', 'Calendario de facturación'], ['lotes', 'Lotes e importaciones'],
    ['recurrencias', 'Facturación recurrente'], ['plantillas', 'Plantillas de correo'], ['actividad', 'Avisos e historial'],
  ]) {
    await page.goto(`${baseURL}/#/${path}`)
    await expect(page.getByRole('heading', { name: heading, exact: true })).toBeVisible()
    await expect(page.locator('.loading-state')).toHaveCount(0)
    await expect(page.getByRole('alert')).toHaveCount(0)
    if (path === 'lotes' || path === 'clientes') {
      await page.getByRole('button', { name: 'Ver formato y ejemplo', exact: true }).click()
      await expect(page.getByRole('heading', { name: 'Formato aceptado' })).toBeVisible()
      if (path === 'lotes') await expect(page.getByText('hourly_rate', { exact: true }).first()).toBeVisible()
      await expect(page.getByRole('alert')).toHaveCount(0)
    }
    console.log(`OK ${path}`)
  }
  if (errors.length) throw new Error(errors.join('\n'))
  await page.getByRole('button', { name: 'Salir', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Bienvenido de nuevo' })).toBeVisible()
  console.log('OK sesión real y cierre de sesión; sin emisiones ni envíos')
} finally { await browser.close(); await api.dispose() }
