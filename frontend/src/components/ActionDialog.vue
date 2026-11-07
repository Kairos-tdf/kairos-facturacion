<script setup>
import { ref, onMounted, onUnmounted } from "vue";
defineProps({
  title: String,
  description: String,
  confirmLabel: { type: String, default: "Confirmar" },
  reasonRequired: Boolean,
  busy: Boolean,
});
const emit = defineEmits(["confirm", "close"]);
const reason = ref("");
const panel = ref(null);
let previousFocus;
function trap(event) {
  if (event.key !== "Tab") return;
  const controls = [
    ...panel.value.querySelectorAll("button:not(:disabled),textarea,input"),
  ];
  if (!controls.length) return;
  const first = controls[0],
    last = controls.at(-1);
  if (event.shiftKey && document.activeElement === first) {
    event.preventDefault();
    last.focus();
  } else if (!event.shiftKey && document.activeElement === last) {
    event.preventDefault();
    first.focus();
  }
}
onMounted(() => {
  previousFocus = document.activeElement;
  panel.value.querySelector("textarea,button")?.focus();
});
onUnmounted(() => previousFocus?.focus());
</script>
<template>
  <Teleport to="body"
    ><div class="modal-backdrop" @click.self="!busy && emit('close')">
      <section
        ref="panel"
        role="dialog"
        aria-modal="true"
        :aria-label="title"
        class="modal"
        @keydown="trap"
        @keydown.esc="!busy && emit('close')"
      >
        <h2>{{ title }}</h2>
        <p>{{ description }}</p>
        <form @submit.prevent="emit('confirm', reason)">
          <label v-if="reasonRequired" class="full"
            >Motivo de la acción<textarea
              v-model="reason"
              required
              minlength="5"
              rows="3"
            />
          </label>
          <div class="form-actions full">
            <button
              type="button"
              class="button secondary"
              :disabled="busy"
              @click="emit('close')"
            >
              Volver</button
            ><button class="button" :disabled="busy">
              {{ busy ? "Guardando…" : confirmLabel }}
            </button>
          </div>
        </form>
      </section>
    </div></Teleport
  >
</template>
