<script setup>
import { computed, ref } from "vue";
import { api, post } from "../lib/api";
import {
  dateKey,
  invoiceDefaults,
  toISO,
  formatDate,
  money,
} from "../lib/dates";
import { useBilling } from "../composables/useBilling";
import { useNavigation } from "../composables/useNavigation";
import UiCard from "../components/UiCard.vue";
import CsvImport from "../components/CsvImport.vue";
import InvoiceFields from "../components/InvoiceFields.vue";
import StatusBadge from "../components/StatusBadge.vue";
import ActionDialog from "../components/ActionDialog.vue";
import EmptyState from "../components/EmptyState.vue";
import MessageEditor from "../components/MessageEditor.vue";
const { data, run, busy } = useBilling(),
  { selection } = useNavigation();
const mode = ref("csv"),
  name = ref("Lote de servicios"),
  scheduled = ref(`${dateKey()}T09:00`),
  form = ref(invoiceDefaults());
const selectedClients = ref([]),
  amounts = ref({}),
  preview = ref(null),
  dialog = ref(null);
const filter = ref(""),
  search = ref("");
const message = ref({ email_subject: "", email_body: "" });
const filtered = computed(() =>
  data.batches.filter(
    (b) =>
      (!filter.value || b.status === filter.value) &&
      b.name.toLowerCase().includes(search.value.toLowerCase()),
  ),
);
const extra = computed(() => ({
  name: name.value,
  scheduled_at: scheduled.value ? toISO(scheduled.value) : "",
  ...message.value,
}));
async function inspect(batch) {
  const result = await run(() => api(`batches/${batch.id}/preview/`));
  if (result.ok)
    preview.value = {
      ...result.result,
      id: batch.id,
      name: batch.name,
      status: batch.status,
    };
}
async function createManual() {
  const items = selectedClients.value.map((id) => ({
    ...form.value,
    client: id,
    net_amount: amounts.value[id] || form.value.net_amount,
  }));
  const result = await run(
    () =>
      post("batches/", {
        name: name.value,
        scheduled_at: toISO(form.value.scheduled_at),
        items,
      }),
    "Borrador creado. Revisá sus importes antes de aprobar.",
  );
  if (result.ok) await inspect(result.result);
}
async function confirm(reason) {
  const { item, action } = dialog.value;
  const result = await run(
    () => post(`batches/${item.id}/${action}/`, { reason }),
    action === "approve"
      ? "Lote aprobado. Sus facturas se procesarán en la fecha programada."
      : "Lote cancelado.",
  );
  if (result.ok) {
    dialog.value = null;
    preview.value = null;
  }
}
function approve(item) {
  dialog.value = {
    item,
    action: "approve",
    title: "Aprobar lote y programar emisión",
    description: `Se programarán ${item.count} facturas por ${money(item.total)} para ${formatDate(item.scheduled_at)}. Revisá clientes, importes e IVA antes de confirmar.`,
    confirmLabel: "Aprobar y programar",
  };
}
function cancel(item) {
  dialog.value = {
    item,
    action: "cancel",
    title: "Cancelar lote",
    description:
      "Sólo se puede cancelar el lote completo si no tiene números fiscales reservados.",
    reasonRequired: true,
  };
}
if (selection.value?.batch) inspect(selection.value.batch);
</script>
<template>
  <div class="page-title">
    <div>
      <p class="eyebrow">CARGA MASIVA</p>
      <h1>Lotes e importaciones</h1>
      <p>Prepará muchas facturas, revisalas y aprobá su programación.</p>
    </div>
  </div>
  <UiCard
    title="Preparar un lote"
    description="Un borrador no emite facturas. La aprobación es un paso separado."
    ><div class="tabs">
      <button :class="{ active: mode === 'csv' }" @click="mode = 'csv'">
        Importar CSV</button
      ><button :class="{ active: mode === 'manual' }" @click="mode = 'manual'">
        Seleccionar clientes
      </button>
    </div>
    <div v-if="mode === 'csv'">
      <div class="form-grid">
        <label
          >Nombre del lote<input
            v-model="name"
            maxlength="160"
            required /></label
        ><label
          >Programar emisión<input
            type="datetime-local"
            v-model="scheduled"
            required
          /><small
            >Fecha y hora de Argentina para todas las filas.</small
          ></label
        >
      </div>
      <CsvImport
        title="Importar facturas"
        resource="batches"
        template="/templates/facturas.csv"
        :extra="extra"
        @imported="inspect"
      />
      <MessageEditor
        v-model="message"
        :context="{
          periodo: '(según cada fila)',
          total: '(según cada factura)',
          concepto: '(según cada fila)',
          vencimiento: '(según cada factura)',
        }"
      />
      <p class="muted">
        El cliente se identifica por tipo y número de documento. Debe existir y
        estar activo. Usá netos en pesos con punto decimal;
        <code>exempt</code> significa exento y <code>vat_21</code> agrega 21%.
      </p>
    </div>
    <form v-else @submit.prevent="createManual">
      <label class="full"
        >Nombre del lote<input v-model="name" maxlength="160" required /></label
      ><InvoiceFields v-model="form" :clients="data.clients" hide-client />
      <div class="full batch-client-list">
        <h3>Clientes e importes</h3>
        <p class="muted">
          El importe por cliente reemplaza al importe base del formulario.
        </p>
        <div
          v-for="client in data.clients.filter((c) => c.active)"
          :key="client.id"
          class="batch-client"
        >
          <label class="checkbox-label"
            ><input
              type="checkbox"
              v-model="selectedClients"
              :value="client.id"
            />{{ client.name }}</label
          ><label
            >Importe neto · ARS<input
              type="number"
              min="0.01"
              step="0.01"
              v-model="amounts[client.id]"
              :placeholder="form.net_amount || 'Ingresar importe'"
              :disabled="!selectedClients.includes(client.id)"
          /></label>
        </div>
      </div>
      <div class="form-actions full">
        <span>{{ selectedClients.length }} clientes seleccionados</span
        ><button class="button" :disabled="busy || !selectedClients.length">
          Crear borrador
        </button>
      </div>
    </form></UiCard
  >
  <UiCard v-if="preview" :title="`Vista previa · ${preview.name}`"
    ><template #actions
      ><button class="text-button" @click="preview = null">
        Cerrar
      </button></template
    >
    <div class="preview-summary">
      <div>
        <span>Comprobantes</span><strong>{{ preview.count }}</strong>
      </div>
      <div>
        <span>Total del lote</span><strong>{{ money(preview.total) }}</strong>
      </div>
      <div>
        <span>Emisión programada</span
        ><strong>{{ formatDate(preview.scheduled_at) }}</strong>
      </div>
      <StatusBadge :status="preview.status" />
    </div>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Cliente</th>
            <th>Concepto / período</th>
            <th>Tipo</th>
            <th>IVA</th>
            <th>Neto</th>
            <th>Cantidad / precio unitario</th>
            <th>Lugar / referencia</th>
            <th>Condición de venta</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(item, index) in preview.items" :key="index">
            <td>{{ data.clients.find((c) => c.id === item.client)?.name }}</td>
            <td>
              {{ item.concept }}<small>{{ item.period }}</small>
            </td>
            <td>{{ item.invoice_type === 1 ? "A" : "B" }}</td>
            <td>{{ item.vat_treatment === "exempt" ? "Exento" : "21%" }}</td>
            <td>{{ money(item.net_amount) }}</td>
            <td>
              {{ item.hours ? `${item.hours} horas` : "1 servicio"
              }}<small>{{ money(item.hourly_rate || item.net_amount) }}</small>
            </td>
            <td>
              {{ item.service_location || "—"
              }}<small>{{ item.contract_reference }}</small>
            </td>
            <td>{{ item.payment_terms || "No informada" }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="form-actions">
      <button
        v-if="preview.status === 'draft'"
        class="button"
        :disabled="busy"
        @click="approve(preview)"
      >
        Aprobar y programar lote
      </button>
    </div></UiCard
  >
  <UiCard title="Historial de lotes"
    ><div class="filters">
      <label class="search-field"
        >Buscar lote<input
          type="search"
          v-model="search"
          placeholder="Nombre del lote" /></label
      ><label
        >Estado<select v-model="filter">
          <option value="">Todos</option>
          <option value="draft">Borrador</option>
          <option value="approved">Aprobado</option>
          <option value="cancelled">Cancelado</option>
        </select></label
      >
    </div>
    <div v-if="filtered.length" class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Lote</th>
            <th>Programación</th>
            <th>Facturas</th>
            <th>Estado</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="batch in filtered" :key="batch.id">
            <td>
              <strong>{{ batch.name }}</strong
              ><small>#{{ batch.id }}</small>
            </td>
            <td>{{ formatDate(batch.scheduled_at) }}</td>
            <td>{{ batch.items.length }}</td>
            <td><StatusBadge :status="batch.status" /></td>
            <td>
              <div class="table-actions">
                <button class="text-button" @click="inspect(batch)">
                  Revisar</button
                ><button
                  v-if="batch.status !== 'cancelled'"
                  class="text-button danger-text"
                  @click="cancel(batch)"
                >
                  Cancelar
                </button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <EmptyState
      v-else
      icon="batch"
      title="Todavía no hay lotes"
      text="Importá un CSV o seleccioná los clientes para empezar."
  /></UiCard>
  <ActionDialog
    v-if="dialog"
    v-bind="dialog"
    :busy="busy"
    @close="dialog = null"
    @confirm="confirm"
  />
</template>
