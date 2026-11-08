<script setup>
import { computed, ref } from "vue";
import { api, post } from "../lib/api";
import { useBilling } from "../composables/useBilling";
import { useNavigation } from "../composables/useNavigation";
import UiCard from "../components/UiCard.vue";
import CsvImport from "../components/CsvImport.vue";
import InvoiceTable from "../components/InvoiceTable.vue";
import EmptyState from "../components/EmptyState.vue";
import StatusBadge from "../components/StatusBadge.vue";
const { data, run, busy } = useBilling(),
  { go } = useNavigation();
const search = ref(""),
  state = ref("active"),
  editing = ref(null),
  open = ref(false),
  history = ref(null);
const fresh = () => ({
  name: "",
  document_type: 80,
  document_number: "",
  vat_condition: 1,
  address: "",
  email: "",
  active: true,
});
const form = ref(fresh());
const exportUrl = computed(
  () =>
    "/api/clients/export-csv/?" +
    new URLSearchParams({
      search: search.value,
      ...(state.value === "all"
        ? {}
        : { active: String(state.value === "active") }),
    }),
);
const filtered = computed(() =>
  data.clients.filter(
    (c) =>
      (state.value === "all" || c.active === (state.value === "active")) &&
      `${c.name} ${c.document_number} ${c.email}`
        .toLowerCase()
        .includes(search.value.toLowerCase()),
  ),
);
const invoices = computed(() =>
  data.invoices.filter((i) => i.client === history.value?.id),
);
function edit(customer = null) {
  editing.value = customer?.id || null;
  form.value = customer ? { ...customer } : fresh();
  open.value = true;
}
function documentChanged() {
  if (form.value.document_type === 99) {
    form.value.document_number = "0";
    form.value.vat_condition = 5;
  } else if (form.value.document_number === "0")
    form.value.document_number = "";
}
async function save() {
  const result = await run(
    () =>
      editing.value
        ? api(`clients/${editing.value}/`, {
            method: "PUT",
            body: JSON.stringify(form.value),
          })
        : post("clients/", form.value),
    "Cliente guardado. Los comprobantes existentes conservan sus datos originales.",
  );
  if (result.ok) {
    open.value = false;
    editing.value = null;
    form.value = fresh();
  }
}
</script>
<template>
  <div class="page-title">
    <div>
      <p class="eyebrow">DIRECTORIO</p>
      <h1>Clientes</h1>
      <p>Datos completos para una facturación sin interrupciones.</p>
    </div>
    <button class="button" @click="edit()">+ Nuevo cliente</button>
  </div>
  <UiCard v-if="open" :title="editing ? 'Editar cliente' : 'Agregar cliente'"
    ><form @submit.prevent="save">
      <label class="span-2"
        >Nombre o razón social<input
          v-model="form.name"
          maxlength="160"
          required /></label
      ><label
        >Documento<select
          v-model.number="form.document_type"
          @change="documentChanged"
        >
          <option :value="80">CUIT</option>
          <option :value="96">DNI</option>
          <option :value="99">Consumidor final sin identificar</option>
        </select></label
      ><label
        >Número<input
          v-model="form.document_number"
          required
          :readonly="form.document_type === 99" /></label
      ><label
        >Condición IVA · código ARCA<input
          type="number"
          min="1"
          v-model.number="form.vat_condition"
          required /></label
      ><label class="span-2"
        >Domicilio<input
          v-model="form.address"
          maxlength="240"
          required /></label
      ><label>Correo<input type="email" v-model="form.email" required /></label
      ><label class="checkbox-label"
        ><input type="checkbox" v-model="form.active" /> Cliente activo</label
      >
      <div class="form-actions full">
        <button class="button secondary" type="button" @click="open = false">
          Cerrar</button
        ><button class="button" :disabled="busy">Guardar cliente</button>
      </div>
    </form></UiCard
  >
  <UiCard title="Directorio de clientes"
    ><template #actions
      ><a class="button secondary small" :href="exportUrl" download
        >Exportar resultados CSV</a
      ></template
    >
    <div class="filters">
      <label class="search-field"
        >Buscar<input
          type="search"
          v-model="search"
          placeholder="Nombre, CUIT, DNI o correo" /></label
      ><label
        >Estado<select v-model="state">
          <option value="active">Activos</option>
          <option value="inactive">Inactivos</option>
          <option value="all">Todos</option>
        </select></label
      ><span class="result-count">{{ filtered.length }} resultados</span>
    </div>
    <div v-if="filtered.length" class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Cliente</th>
            <th>Identificación</th>
            <th>Contacto</th>
            <th>Estado</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="client in filtered" :key="client.id">
            <td>
              <strong>{{ client.name }}</strong
              ><small>{{ client.address }}</small>
            </td>
            <td>
              {{
                client.document_type === 80
                  ? "CUIT"
                  : client.document_type === 96
                    ? "DNI"
                    : "Consumidor final"
              }}<small>{{ client.document_number }}</small>
            </td>
            <td>{{ client.email }}</td>
            <td>
              <StatusBadge :status="client.active ? 'active' : 'paused'" />
            </td>
            <td>
              <div class="table-actions">
                <button class="text-button" @click="edit(client)">Editar</button
                ><button class="text-button" @click="history = client">
                  Historial
                </button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <EmptyState
      v-else
      icon="clients"
      title="No encontramos clientes"
      text="Cambiá los filtros o agregá un cliente nuevo."
  /></UiCard>
  <UiCard v-if="history" :title="`Comprobantes de ${history.name}`"
    ><template #actions
      ><button class="text-button" @click="history = null">
        Cerrar
      </button></template
    ><InvoiceTable
      :invoices="invoices"
      @select="go('/facturas', { invoice: $event })"
  /></UiCard>
  <UiCard
    ><CsvImport
      title="Importar clientes"
      resource="clients"
      template="/templates/clientes.csv"
  /></UiCard>
</template>
