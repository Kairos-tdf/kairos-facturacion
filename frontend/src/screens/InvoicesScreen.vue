<script setup>
import { computed, ref } from "vue";
import { api, post } from "../lib/api";
import {
  dateKey,
  invoiceDefaults,
  localInput,
  toISO,
  money,
  formatDate,
} from "../lib/dates";
import { useBilling } from "../composables/useBilling";
import { useNavigation } from "../composables/useNavigation";
import UiCard from "../components/UiCard.vue";
import InvoiceFields from "../components/InvoiceFields.vue";
import InvoiceTable from "../components/InvoiceTable.vue";
import StatusBadge from "../components/StatusBadge.vue";
import ActionDialog from "../components/ActionDialog.vue";
const { data, run, busy } = useBilling(),
  { selection, go } = useNavigation();
const filters = ref({ search: "", status: "", month: "", client: "" });
const exportUrl = computed(
  () => "/api/invoices/export-csv/?" + new URLSearchParams(filters.value),
);
const open = ref(Boolean(selection.value?.create || selection.value?.date)),
  editing = ref(null),
  reason = ref("");
const form = ref(invoiceDefaults(selection.value?.date || dateKey()));
const selected = ref(selection.value?.invoice?.id || null),
  dialog = ref(null);
const detail = computed(() =>
  data.invoices.find((i) => i.id === selected.value),
);
const filtered = computed(() =>
  data.invoices.filter(
    (i) =>
      (!filters.value.status || i.status === filters.value.status) &&
      (!filters.value.month || i.issue_date.startsWith(filters.value.month)) &&
      (!filters.value.client || i.client === Number(filters.value.client)) &&
      `${i.customer_snapshot?.name} ${i.concept} ${i.number || ""} ${i.cae}`
        .toLowerCase()
        .includes(filters.value.search.toLowerCase()),
  ),
);
function create() {
  form.value = invoiceDefaults();
  editing.value = null;
  reason.value = "";
  open.value = true;
}
function edit(item) {
  form.value = {
    ...invoiceDefaults(),
    ...Object.fromEntries(
      Object.keys(invoiceDefaults()).map((key) => [key, item[key]]),
    ),
    scheduled_at: localInput(item.scheduled_at),
  };
  editing.value = item.id;
  reason.value = "";
  open.value = true;
  window.scrollTo({ top: 0, behavior: "smooth" });
}
async function save() {
  const payload = {
    ...form.value,
    scheduled_at: toISO(form.value.scheduled_at),
    ...(editing.value ? { reason: reason.value } : {}),
  };
  const result = await run(
    () =>
      post(
        editing.value ? `invoices/${editing.value}/correct/` : "invoices/",
        payload,
      ),
    editing.value
      ? "Corrección guardada y registrada."
      : "Factura programada para la fecha elegida.",
  );
  if (result.ok) {
    open.value = false;
    editing.value = null;
  }
}
function ask(action, item = detail.value, decision = "") {
  const descriptions = {
    cancel: "Se cancelará el intento local. No anula comprobantes autorizados.",
    reconcile:
      "Se consultará ARCA para resolver el estado del comprobante, sin solicitar otra autorización.",
    retry:
      "Se retomará el procesamiento y se consultará ARCA antes de intentar autorizar.",
    archive: "Se solicitará guardar el PDF autorizado en Drive.",
    email: "Se solicitará el envío a la casilla de pruebas.",
    "resolve-email":
      decision === "resend"
        ? "Se enviará otra copia a la casilla de pruebas. Confirmá que querés duplicar el correo."
        : "Revisá Enviados antes de confirmar el resultado de este envío.",
  };
  dialog.value = {
    action,
    item,
    decision,
    title: {
      cancel: "Cancelar intento",
      reconcile: "Consultar ARCA",
      retry: "Reintentar procesamiento",
      archive: "Guardar en Drive",
      email: "Enviar correo",
      "resolve-email": "Resolver envío de correo",
    }[action],
    description: descriptions[action],
    reasonRequired: ["cancel", "reconcile", "resolve-email"].includes(action),
  };
}
async function confirm(reason) {
  const { item, action, decision } = dialog.value;
  const result = await run(
    () =>
      post(`invoices/${item.id}/${action}/`, {
        reason,
        ...(decision ? { decision, confirm: true } : {}),
      }),
    "Acción registrada. Las tareas automáticas pueden tardar un momento.",
  );
  if (result.ok) dialog.value = null;
}
</script>
<template>
  <div class="page-title">
    <div>
      <p class="eyebrow">COMPROBANTES</p>
      <h1>Facturas</h1>
      <p>Seguí cada emisión, desde la programación hasta el envío.</p>
    </div>
    <div class="button-group">
      <a class="button secondary" :href="exportUrl" download>Exportar CSV</a>
      <button class="button secondary" @click="go('/lotes')">
        Importar CSV</button
      ><button class="button" @click="create">+ Nueva factura</button>
    </div>
  </div>
  <UiCard
    v-if="open"
    :title="editing ? `Corregir factura #${editing}` : 'Programar una factura'"
    description="Importes netos en pesos. IVA exento por defecto; la opción 21% se suma al neto."
    ><form @submit.prevent="save">
      <InvoiceFields v-model="form" :clients="data.clients" /><label
        v-if="editing"
        class="full"
        >Motivo de la corrección<input v-model="reason" minlength="5" required
      /></label>
      <div class="form-actions full">
        <button type="button" class="button secondary" @click="open = false">
          Cerrar</button
        ><button class="button" :disabled="busy">
          {{ editing ? "Guardar corrección" : "Programar factura" }}
        </button>
      </div>
    </form></UiCard
  >
  <UiCard title="Todos los comprobantes"
    ><div class="filters">
      <label class="search-field"
        >Buscar<input
          type="search"
          v-model="filters.search"
          placeholder="Cliente, concepto, número o CAE" /></label
      ><label
        >Estado<select v-model="filters.status">
          <option value="">Todos los estados</option>
          <option value="pending">Programadas</option>
          <option value="authorized">Autorizadas</option>
          <option value="processing">Procesando</option>
          <option value="rejected">Rechazadas</option>
          <option value="blocked">Requieren revisión</option>
          <option value="uncertain">Inciertas</option>
          <option value="cancelled">Canceladas</option>
        </select></label
      ><label
        >Mes de emisión<input type="month" v-model="filters.month" /></label
      ><label
        >Cliente<select v-model="filters.client">
          <option value="">Todos los clientes</option>
          <option
            v-for="client in data.clients"
            :key="client.id"
            :value="client.id"
          >
            {{ client.name }}
          </option>
        </select></label
      ><button
        class="text-button"
        @click="filters = { search: '', status: '', month: '', client: '' }"
      >
        Limpiar
      </button>
    </div>
    <p class="muted">{{ filtered.length }} resultados</p>
    <InvoiceTable :invoices="filtered" @select="selected = $event.id"
  /></UiCard>
  <UiCard v-if="detail" :title="`Detalle de factura #${detail.id}`"
    ><template #actions
      ><button class="text-button" @click="selected = null">
        Cerrar detalle
      </button></template
    >
    <div class="detail-grid">
      <div>
        <span>Cantidad y unidad</span
        ><strong>{{
          detail.hours ? `${detail.hours} horas` : "1 servicio"
        }}</strong>
      </div>
      <div>
        <span>Precio unitario neto</span
        ><strong>{{ money(detail.hourly_rate || detail.net_amount) }}</strong>
      </div>
      <div>
        <span>Lugar del servicio</span
        ><strong>{{ detail.service_location || "No indicado" }}</strong>
      </div>
      <div>
        <span>Contrato / orden</span
        ><strong>{{ detail.contract_reference || "No indicado" }}</strong>
      </div>
      <div>
        <span>Condición de venta</span
        ><strong>{{ detail.payment_terms || "No informada" }}</strong>
      </div>
      <div>
        <span>Cliente</span><strong>{{ detail.customer_snapshot.name }}</strong>
      </div>
      <div>
        <span>Concepto</span><strong>{{ detail.concept }}</strong>
      </div>
      <div>
        <span>Fecha programada</span
        ><strong>{{ formatDate(detail.scheduled_at) }}</strong>
      </div>
      <div>
        <span>Total</span><strong>{{ money(detail.total_amount) }}</strong>
      </div>
      <div>
        <span>Estado fiscal</span><StatusBadge :status="detail.status" />
      </div>
      <div>
        <span>Correo</span><StatusBadge :status="detail.email_status" />
      </div>
      <div>
        <span>CAE</span><strong>{{ detail.cae || "Sin autorización" }}</strong>
      </div>
      <div>
        <span>Destinatario del envío</span
        ><strong>{{ detail.email_recipient || "Pendiente" }}</strong>
      </div>
    </div>
    <p
      v-if="detail.last_error || detail.archive_error || detail.email_error"
      class="feedback error"
      role="alert"
    >
      {{ detail.last_error }} {{ detail.archive_error }}
      {{ detail.email_error }}
    </p>
    <div class="button-group wrap">
      <a
        v-if="detail.status === 'authorized'"
        class="button secondary"
        :href="`/api/invoices/${detail.id}/pdf/`"
        >Descargar PDF</a
      ><a
        v-if="detail.drive_url"
        class="button secondary"
        :href="detail.drive_url"
        target="_blank"
        rel="noopener"
        >Abrir en Drive</a
      ><button
        v-else-if="detail.status === 'authorized'"
        class="button secondary"
        :disabled="busy"
        @click="ask('archive')"
      >
        Guardar en Drive</button
      ><button
        v-if="
          detail.status === 'authorized' &&
          ['pending', 'not_configured', 'error'].includes(detail.email_status)
        "
        class="button secondary"
        @click="ask('email')"
      >
        Enviar correo</button
      ><button
        v-if="['pending', 'processing', 'uncertain'].includes(detail.status)"
        class="button secondary"
        @click="ask('retry')"
      >
        Reintentar</button
      ><button
        v-if="['pending', 'rejected', 'blocked'].includes(detail.status)"
        class="button secondary"
        @click="edit(detail)"
      >
        Corregir / reprogramar</button
      ><button
        v-if="
          detail.number &&
          ['uncertain', 'blocked', 'rejected'].includes(detail.status)
        "
        class="button secondary"
        @click="ask('reconcile')"
      >
        Consultar ARCA</button
      ><button
        v-if="
          ['pending', 'blocked', 'rejected', 'uncertain'].includes(
            detail.status,
          )
        "
        class="button danger"
        @click="ask('cancel')"
      >
        Cancelar intento</button
      ><button
        v-if="detail.email_status === 'sent'"
        class="button secondary"
        @click="ask('resolve-email', detail, 'resend')"
      >
        Reenviar copia</button
      ><template v-if="['uncertain', 'sending'].includes(detail.email_status)"
        ><button
          class="button secondary"
          @click="ask('resolve-email', detail, 'confirmed_sent')"
        >
          Confirmar correo enviado</button
        ><button
          class="button secondary"
          @click="ask('resolve-email', detail, 'confirmed_not_sent')"
        >
          Confirmar correo no enviado
        </button></template
      >
    </div></UiCard
  >
  <ActionDialog
    v-if="dialog"
    v-bind="dialog"
    :busy="busy"
    @close="dialog = null"
    @confirm="confirm"
  />
</template>
