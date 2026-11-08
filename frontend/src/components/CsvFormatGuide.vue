<script setup>
import { ref } from "vue";
import { api } from "../lib/api";
import { useBilling } from "../composables/useBilling";
const props = defineProps({ resource: String });
const { run, busy } = useBilling();
const open = ref(false),
  guide = ref(null);
async function toggle() {
  if (open.value) {
    open.value = false;
    return;
  }
  if (!guide.value) {
    const result = await run(
      () => api(`${props.resource}/csv-format/`),
      "",
      false,
    );
    if (!result.ok) return;
    guide.value = result.result;
  }
  open.value = true;
}
</script>
<template>
  <div class="csv-format-guide">
    <button
      type="button"
      class="text-button"
      :disabled="busy"
      :aria-expanded="open"
      @click="toggle"
    >
      {{ open ? "Ocultar formato y ejemplo" : "Ver formato y ejemplo" }}
    </button>
    <div v-if="open && guide" class="import-preview">
      <h3>Formato aceptado</h3>
      <p class="muted">
        UTF-8 · separador coma o punto y coma · punto decimal · hasta
        {{ guide.max_rows }} filas y 2 MB. Las columnas obligatorias van
        primero, en el orden indicado; las opcionales pueden agregarse al final.
      </p>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Columna CSV</th>
              <th>Campo</th>
              <th>Obligatorio</th>
              <th>Cómo completarlo</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="column in guide.columns" :key="column.key">
              <td>
                <code>{{ column.key }}</code>
              </td>
              <td>{{ column.label }}</td>
              <td>
                {{ column.required ? "Sí" : "Opcional / según modalidad" }}
              </td>
              <td>{{ column.description }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <h3 class="example-heading">Ejemplo de archivo</h3>
      <p class="muted">{{ guide.note }}</p>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th v-for="column in guide.columns" :key="column.key">
                {{ column.key }}
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(row, index) in guide.sample_rows" :key="index">
              <td v-for="column in guide.columns" :key="column.key">
                {{ row[column.key] || "—" }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <details>
        <summary>Ver CSV como texto</summary>
        <pre class="csv-example-text">{{ guide.csv }}</pre>
      </details>
      <a
        class="button secondary small"
        :href="`/api/${resource}/csv-template/`"
        download
        >Descargar este ejemplo</a
      >
    </div>
  </div>
</template>
