<script setup>
import { computed, ref } from "vue";
import { useBilling } from "../composables/useBilling";
import {
  previewMessage,
  variables,
  defaultSubject,
  defaultBody,
} from "../lib/messages";
const props = defineProps({
  modelValue: Object,
  context: { type: Object, default: () => ({}) },
});
const emit = defineEmits(["update:modelValue"]);
const { data } = useBilling();
const templateId = ref(
    props.modelValue.email_subject || props.modelValue.email_body
      ? "custom"
      : "",
  ),
  showPreview = ref(false);
const preview = computed(() =>
  previewMessage(
    props.modelValue.email_subject,
    props.modelValue.email_body,
    props.context,
  ),
);
function set(key, value) {
  templateId.value = "custom";
  emit("update:modelValue", { ...props.modelValue, [key]: value });
}
function select() {
  const template = data.templates.find(
    (item) => item.id === Number(templateId.value),
  );
  emit("update:modelValue", {
    ...props.modelValue,
    email_subject: template?.subject || "",
    email_body: template?.body || "",
  });
}
</script>
<template>
  <details class="message-editor full">
    <summary>Personalizar mensaje de correo</summary>
    <p class="muted">
      Podés usar una plantilla y ajustar el texto. Se guarda una copia del
      mensaje para esta facturación.
    </p>
    <div class="form-grid">
      <label class="full"
        >Plantilla<select v-model="templateId" @change="select">
          <option value="">Mensaje estándar</option>
          <option value="custom" disabled>Mensaje personalizado</option>
          <option
            v-for="template in data.templates.filter((item) => item.active)"
            :key="template.id"
            :value="template.id"
          >
            {{ template.name }}
          </option>
        </select></label
      ><label class="full"
        >Asunto<input
          :value="modelValue.email_subject || ''"
          :placeholder="defaultSubject"
          maxlength="180"
          @input="set('email_subject', $event.target.value)" /></label
      ><label class="full"
        >Mensaje<textarea
          rows="6"
          :value="modelValue.email_body || ''"
          :placeholder="defaultBody"
          maxlength="10000"
          @input="set('email_body', $event.target.value)"
        />
      </label>
    </div>
    <p class="muted">
      Variables:
      <code
        v-for="variable in variables"
        :key="variable"
        class="template-variable"
        v-text="'{{' + variable + '}}'"
      ></code>
    </p>
    <button
      type="button"
      class="text-button"
      @click="showPreview = !showPreview"
    >
      {{ showPreview ? "Ocultar vista previa" : "Ver vista previa del correo" }}
    </button>
    <div v-if="showPreview" class="mail-preview">
      <strong>{{ preview.subject }}</strong>
      <pre>{{ preview.body }}</pre>
      <small
        >Vista previa. Número definitivo al autorizar. El PDF se adjunta
        automáticamente.</small
      >
    </div>
  </details>
</template>
