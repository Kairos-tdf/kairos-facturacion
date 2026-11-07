<script setup>
import { ref } from "vue";
import { post, patch } from "../lib/api";
import { useBilling } from "../composables/useBilling";
import { defaultSubject, defaultBody, variables } from "../lib/messages";
import UiCard from "../components/UiCard.vue";
import EmptyState from "../components/EmptyState.vue";
import StatusBadge from "../components/StatusBadge.vue";
const { data, run, busy } = useBilling();
const editing = ref(null),
  open = ref(false),
  preview = ref(null);
const fresh = () => ({
  name: "",
  subject: defaultSubject,
  body: defaultBody,
  active: true,
});
const form = ref(fresh());
function edit(template = null) {
  editing.value = template?.id || null;
  form.value = template
    ? {
        name: template.name,
        subject: template.subject,
        body: template.body,
        active: template.active,
      }
    : fresh();
  open.value = true;
  preview.value = null;
}
async function inspect() {
  const result = await run(() => post("email-templates/preview/", form.value));
  if (result.ok) preview.value = result.result;
}
async function save() {
  const result = await run(
    () =>
      editing.value
        ? patch(`email-templates/${editing.value}/`, form.value)
        : post("email-templates/", form.value),
    "Plantilla guardada. Los mensajes de facturas ya preparadas no cambian.",
  );
  if (result.ok) open.value = false;
}
</script>
<template>
  <div class="page-title">
    <div>
      <p class="eyebrow">COMUNICACIÓN</p>
      <h1>Plantillas de correo</h1>
      <p>Mensajes consistentes, con espacio para un trato personal.</p>
    </div>
    <button class="button" @click="edit()">+ Nueva plantilla</button>
  </div>
  <UiCard v-if="open" :title="editing ? 'Editar plantilla' : 'Crear plantilla'"
    ><form @submit.prevent="save">
      <label class="span-2"
        >Nombre de la plantilla<input
          v-model="form.name"
          maxlength="120"
          required /></label
      ><label class="checkbox-label"
        ><input type="checkbox" v-model="form.active" /> Disponible para
        usar</label
      ><label class="full"
        >Asunto<input v-model="form.subject" maxlength="180" required /></label
      ><label class="full"
        >Mensaje<textarea
          v-model="form.body"
          rows="8"
          maxlength="10000"
          required
        />
      </label>
      <p class="muted full">
        Variables disponibles:
        <code
          v-for="variable in variables"
          :key="variable"
          class="template-variable"
          v-text="'{{' + variable + '}}'"
        ></code
        >. El PDF se adjunta automáticamente. La marca de homologación siempre
        se conserva.
      </p>
      <div class="form-actions full">
        <button
          type="button"
          class="text-button"
          :disabled="busy"
          @click="inspect"
        >
          Vista previa con datos de ejemplo</button
        ><button type="button" class="button secondary" @click="open = false">
          Cerrar</button
        ><button class="button" :disabled="busy">Guardar plantilla</button>
      </div>
    </form>
    <div v-if="preview" class="mail-preview">
      <strong>{{ preview.subject }}</strong>
      <pre>{{ preview.body }}</pre>
    </div></UiCard
  ><UiCard title="Plantillas guardadas"
    ><div v-if="data.templates.length" class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Plantilla</th>
            <th>Asunto</th>
            <th>Estado</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="template in data.templates" :key="template.id">
            <td>
              <strong>{{ template.name }}</strong>
            </td>
            <td>{{ template.subject }}</td>
            <td>
              <StatusBadge :status="template.active ? 'active' : 'paused'" />
            </td>
            <td>
              <button class="text-button" @click="edit(template)">
                Editar
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <EmptyState
      v-else
      title="Todavía no hay plantillas"
      text="Creá un mensaje para reutilizarlo en facturas, lotes o reglas mensuales."
  /></UiCard>
</template>
