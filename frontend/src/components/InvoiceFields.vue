<script setup>
import { computed } from "vue";
import { money } from "../lib/dates";
import MessageEditor from "./MessageEditor.vue";
const props = defineProps({
  modelValue: Object,
  clients: Array,
  hideClient: Boolean,
});
const emit = defineEmits(["update:modelValue"]);
const total = computed(
  () =>
    Number(props.modelValue.net_amount || 0) *
    (props.modelValue.vat_treatment === "vat_21" ? 1.21 : 1),
);
function set(key, value) {
  const next = { ...props.modelValue, [key]: value };
  if (key === "scheduled_at") next.issue_date = value.slice(0, 10);
  emit("update:modelValue", next);
}
</script>
<template>
  <label v-if="!hideClient"
    >Cliente<select
      :value="modelValue.client"
      required
      @change="set('client', Number($event.target.value))"
    >
      <option value="" disabled>Seleccionar cliente</option>
      <option
        v-for="client in clients.filter((c) => c.active)"
        :key="client.id"
        :value="client.id"
      >
        {{ client.name }}
      </option>
    </select></label
  >
  <label
    >Comprobante<select
      :value="modelValue.invoice_type"
      @change="set('invoice_type', Number($event.target.value))"
    >
      <option :value="6">Factura B</option>
      <option :value="1">Factura A</option>
    </select></label
  >
  <label class="span-2"
    >Concepto<input
      :value="modelValue.concept"
      required
      maxlength="200"
      @input="set('concept', $event.target.value)"
  /></label>
  <label
    >Período del servicio<input
      type="month"
      :value="modelValue.period"
      required
      @input="set('period', $event.target.value)"
  /></label>
  <label
    >Importe neto · ARS<input
      type="number"
      step="0.01"
      min="0.01"
      :value="modelValue.net_amount"
      :required="!hideClient"
      @input="set('net_amount', $event.target.value)"
  /></label>
  <label
    >Tratamiento de IVA<select
      :value="modelValue.vat_treatment"
      @change="set('vat_treatment', $event.target.value)"
    >
      <option value="exempt">Exento</option>
      <option value="vat_21">Agregar IVA 21%</option>
    </select></label
  >
  <label
    >Programar emisión<input
      type="datetime-local"
      :value="modelValue.scheduled_at"
      required
      @input="set('scheduled_at', $event.target.value)"
    /><small>Hora de Argentina · la fecha de emisión se ajusta.</small></label
  >
  <label
    >Servicio desde<input
      type="date"
      :value="modelValue.service_from"
      required
      @input="set('service_from', $event.target.value)"
  /></label>
  <label
    >Servicio hasta<input
      type="date"
      :value="modelValue.service_to"
      required
      @input="set('service_to', $event.target.value)"
  /></label>
  <label
    >Vencimiento de pago<input
      type="date"
      :value="modelValue.due_date"
      required
      @input="set('due_date', $event.target.value)"
  /></label>
  <div class="estimate">
    <span>Total estimado{{ hideClient ? " por importe base" : "" }}</span
    ><strong>{{ money(total) }}</strong
    ><small>{{
      modelValue.vat_treatment === "exempt"
        ? "Operación exenta"
        : "Neto + IVA 21%"
    }}</small>
  </div>
  <MessageEditor
    :model-value="modelValue"
    :context="{
      cliente:
        clients.find((c) => c.id === Number(modelValue.client))?.name ||
        'Cliente de ejemplo',
      periodo: modelValue.period,
      vencimiento:
        modelValue.due_date?.split('-').reverse().join('/') ||
        '(vencimiento pendiente)',
      concepto: modelValue.concept,
      total: money(total),
    }"
    @update:model-value="emit('update:modelValue', $event)"
  />
</template>
