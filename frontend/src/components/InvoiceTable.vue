<script setup>
import { computed, ref, watch } from "vue";
import StatusBadge from "./StatusBadge.vue";
import EmptyState from "./EmptyState.vue";
import { formatDate, money } from "../lib/dates";
const props = defineProps({ invoices: Array, compact: Boolean });
const emit = defineEmits(["select"]);
const page = ref(1);
const pages = computed(() =>
  Math.max(1, Math.ceil(props.invoices.length / 25)),
);
const visible = computed(() =>
  props.compact
    ? props.invoices.slice(0, 6)
    : props.invoices.slice((page.value - 1) * 25, page.value * 25),
);
watch(
  () => props.invoices,
  () => {
    page.value = 1;
  },
);
</script>
<template>
  <div v-if="invoices.length">
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Cliente / concepto</th>
            <th>Programación</th>
            <th>Total</th>
            <th>Estado</th>
            <th>Comprobante</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="invoice in visible" :key="invoice.id">
            <td>
              <strong>{{ invoice.customer_snapshot?.name }}</strong
              ><small>{{ invoice.concept }} · {{ invoice.period }}</small>
            </td>
            <td>{{ formatDate(invoice.scheduled_at) }}</td>
            <td class="nowrap">
              {{ money(invoice.total_amount)
              }}<small>{{
                invoice.vat_treatment === "exempt" ? "Exento" : "IVA 21%"
              }}</small>
            </td>
            <td><StatusBadge :status="invoice.status" /></td>
            <td>
              {{
                invoice.number
                  ? `${invoice.invoice_type === 1 ? "A" : "B"} ${String(invoice.point_of_sale).padStart(5, "0")}-${String(invoice.number).padStart(8, "0")}`
                  : "Sin emitir"
              }}
            </td>
            <td>
              <button class="text-button" @click="emit('select', invoice)">
                Ver detalle →
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <nav
      v-if="!compact && pages > 1"
      class="pagination"
      aria-label="Páginas de comprobantes"
    >
      <button
        class="button secondary small"
        :disabled="page === 1"
        @click="page--"
      >
        Anterior</button
      ><span>Página {{ page }} de {{ pages }}</span
      ><button
        class="button secondary small"
        :disabled="page === pages"
        @click="page++"
      >
        Siguiente
      </button>
    </nav>
  </div>
  <EmptyState
    v-else
    title="No hay comprobantes para mostrar"
    text="Probá otros filtros o programá una factura."
  />
</template>
