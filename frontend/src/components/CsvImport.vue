<script setup>
import { ref } from "vue";
import { api } from "../lib/api";
import { useBilling } from "../composables/useBilling";
import AppIcon from "./AppIcon.vue";
import { money } from "../lib/dates";
import CsvFormatGuide from "./CsvFormatGuide.vue";
const props = defineProps({
  resource: String,
  template: String,
  extra: { type: Object, default: () => ({}) },
  title: String,
});
const emit = defineEmits(["imported"]);
const { run, busy } = useBilling();
const file = ref(null),
  preview = ref(null),
  previewPayload = ref(null),
  input = ref(null);
function choose(event) {
  file.value = event.target.files[0] || null;
  preview.value = null;
}
function body() {
  const form = new FormData();
  form.append("file", file.value);
  Object.entries(props.extra).forEach(([key, value]) =>
    form.append(key, value),
  );
  return form;
}
async function inspect() {
  if (!file.value) return;
  preview.value = null;
  const payload = JSON.stringify(props.extra);
  const result = await run(() =>
    api(`${props.resource}/import-csv/?preview=true`, {
      method: "POST",
      body: body(),
    }),
  );
  if (result.ok) {
    preview.value = result.result;
    previewPayload.value = payload;
  }
}
async function commit() {
  if (previewPayload.value !== JSON.stringify(props.extra)) {
    preview.value = null;
    return;
  }
  const result = await run(
    () =>
      api(`${props.resource}/import-csv/`, { method: "POST", body: body() }),
    props.resource === "clients"
      ? "Clientes importados."
      : "Lote importado como borrador. Falta revisarlo y aprobarlo.",
  );
  if (result.ok) {
    emit("imported", result.result);
    preview.value = null;
    file.value = null;
    input.value.value = "";
  }
}
</script>
<template>
  <div class="csv-import">
    <div class="row">
      <div>
        <h3>{{ title }}</h3>
        <p class="muted">
          CSV UTF-8, con comas o punto y coma. Primero validamos todas las
          filas.
        </p>
      </div>
      <a
        class="button secondary small"
        :href="`/api/${resource}/csv-template/`"
        download
        >Descargar plantilla</a
      >
    </div>
    <CsvFormatGuide :resource="resource" />
    <slot />
    <div class="upload-zone">
      <AppIcon name="upload" /><label
        >Seleccionar archivo CSV<input
          ref="input"
          type="file"
          accept=".csv,text/csv"
          :disabled="busy"
          @change="choose" /></label
      ><span class="muted">{{
        file?.name || "Ningún archivo seleccionado"
      }}</span
      ><button
        class="button secondary"
        :disabled="!file || busy"
        @click="inspect"
      >
        Validar y ver previa
      </button>
    </div>
    <div
      v-if="preview && previewPayload === JSON.stringify(extra)"
      class="import-preview"
    >
      <div class="row">
        <h3>
          {{ preview.count }} filas válidas
          <span v-if="preview.total">· {{ money(preview.total) }}</span>
        </h3>
        <button class="button" :disabled="busy" @click="commit">
          {{
            resource === "clients"
              ? "Confirmar importación"
              : "Guardar lote borrador"
          }}
        </button>
      </div>
      <p class="muted">
        {{
          resource === "clients"
            ? "Se crearán clientes nuevos. Los documentos existentes no se reemplazan."
            : "Este paso no emite facturas. El lote necesitará aprobación."
        }}
      </p>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th v-for="key in Object.keys(preview.items[0] || {})" :key="key">
                {{ key }}
              </th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="(item, index) in preview.items.slice(0, 10)"
              :key="index"
            >
              <td v-for="(value, key) in item" :key="key">{{ value }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <small v-if="preview.count > 10"
        >Se muestran las primeras 10 filas. Todas las filas fueron
        validadas.</small
      >
    </div>
  </div>
</template>
