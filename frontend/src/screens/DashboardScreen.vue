<script setup>
import { computed, ref } from "vue";
import { useBilling } from "../composables/useBilling";
import { useNavigation } from "../composables/useNavigation";
import UiCard from "../components/UiCard.vue";
import InvoiceTable from "../components/InvoiceTable.vue";
import AppIcon from "../components/AppIcon.vue";
import { dateKey, money } from "../lib/dates";
const { data } = useBilling(),
  { go } = useNavigation();
const month = ref(dateKey().slice(0, 7));
const monthly = computed(() =>
  data.invoices.filter(
    (i) => i.issue_date.startsWith(month.value) && i.status !== "cancelled",
  ),
);
const sum = (rows) =>
  rows.reduce(
    (value, i) => value + Math.round(Number(i.total_amount) * 100),
    0,
  ) / 100;
const authorized = computed(() =>
  monthly.value.filter((i) => i.status === "authorized"),
);
const pending = computed(() =>
  monthly.value.filter((i) => i.status !== "authorized"),
);
const attention = computed(() =>
  data.invoices.filter((i) =>
    ["blocked", "rejected", "uncertain"].includes(i.status),
  ),
);
</script>
<template>
  <div class="page-title">
    <div>
      <p class="eyebrow">TU OPERACIÓN, EN UN LUGAR</p>
      <h1>Resumen de facturación</h1>
      <p>Programá, revisá y seguí cada comprobante.</p>
    </div>
    <button class="button" @click="go('/facturas', { create: true })">
      <AppIcon name="plus" /> Nueva factura
    </button>
  </div>
  <div class="row section-toolbar">
    <h2>Actividad del mes</h2>
    <label class="inline-label"
      >Mes de emisión<input type="month" v-model="month"
    /></label>
  </div>
  <div class="stat-grid">
    <article class="stat primary">
      <span>Total autorizado</span><strong>{{ money(sum(authorized)) }}</strong
      ><small>{{ authorized.length }} comprobantes · incluye IVA</small>
    </article>
    <article class="stat">
      <span>Pendiente de autorización</span
      ><strong>{{ money(sum(pending)) }}</strong
      ><small>{{ pending.length }} intentos del mes · incluye errores</small>
    </article>
    <article class="stat">
      <span>Clientes activos</span
      ><strong>{{ data.clients.filter((c) => c.active).length }}</strong
      ><small>Disponibles para facturar</small>
    </article>
    <article class="stat">
      <span>Requieren atención</span><strong>{{ attention.length }}</strong
      ><small>Rechazados, bloqueados o inciertos · todos los meses</small>
    </article>
  </div>
  <div class="split-layout">
    <UiCard
      title="Planificá tu próxima emisión"
      description="Elegí el día en el calendario y completá los datos de facturación."
      ><div class="feature-illustration">
        <AppIcon name="calendar" />
        <div>
          <h3>Una agenda para tus servicios</h3>
          <p>
            Facturas, lotes por aprobar y próximas reglas mensuales, con estados
            claros.
          </p>
          <button class="button secondary" @click="go('/calendario')">
            Abrir calendario <AppIcon name="arrow" />
          </button>
        </div></div></UiCard
    ><UiCard
      title="Control antes de emitir"
      description="Los datos incompletos frenan la emisión y el envío."
      ><ul class="clean-list">
        <li><AppIcon name="check" /> Revisá y aprobá los lotes importados.</li>
        <li>
          <AppIcon name="check" /> Aprobá el importe de servicios variables.
        </li>
        <li><AppIcon name="check" /> Consultá los avisos pendientes.</li>
      </ul>
      <button class="text-button" @click="go('/actividad')">
        Ver avisos e historial →
      </button></UiCard
    >
  </div>
  <UiCard title="Comprobantes recientes"
    ><template #actions
      ><button class="text-button" @click="go('/facturas')">
        Ver todos →
      </button></template
    ><InvoiceTable
      :invoices="data.invoices"
      compact
      @select="go('/facturas', { invoice: $event })"
  /></UiCard>
  <p class="muted caption">
    Los totales se calculan por fecha de emisión. No representan cobranzas ni
    incluyen borradores de lotes.
  </p>
</template>
