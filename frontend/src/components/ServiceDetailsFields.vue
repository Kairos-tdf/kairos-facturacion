<script setup>
import { useId } from "vue";
defineProps({ modelValue: Object });
const emit = defineEmits(["update:modelValue"]);
const termsId = useId();
</script>
<template>
  <label
    >Lugar del servicio · opcional<input
      :value="modelValue.service_location"
      maxlength="240"
      placeholder="Ej.: oficinas, sede Centro"
      @input="
        emit('update:modelValue', {
          ...modelValue,
          service_location: $event.target.value,
        })
      "
    /><small>Puede ser distinto del domicilio fiscal del cliente.</small></label
  >
  <label
    >Contrato / orden de compra · opcional<input
      :value="modelValue.contract_reference"
      maxlength="100"
      placeholder="Ej.: LIM-001"
      @input="
        emit('update:modelValue', {
          ...modelValue,
          contract_reference: $event.target.value,
        })
      "
  /></label>
  <label
    >Condición de venta · recomendada<input
      :value="modelValue.payment_terms"
      maxlength="120"
      :list="termsId"
      placeholder="Ej.: Contado o Cuenta corriente"
      @input="
        emit('update:modelValue', {
          ...modelValue,
          payment_terms: $event.target.value,
        })
      "
    /><datalist :id="termsId">
      <option value="Contado" />
      <option value="Cuenta corriente" /></datalist
    ><small>Se muestra en la factura. No registra cobros.</small></label
  >
</template>
