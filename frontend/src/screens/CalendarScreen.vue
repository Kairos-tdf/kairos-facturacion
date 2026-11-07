<script setup>
import { computed, ref } from "vue";
import { useBilling } from "../composables/useBilling";
import { useNavigation } from "../composables/useNavigation";
import { dateKey, formatDate } from "../lib/dates";
import { calendarEvents } from "../lib/calendar";
import UiCard from "../components/UiCard.vue";
import BillingCalendar from "../components/BillingCalendar.vue";
import StatusBadge from "../components/StatusBadge.vue";
import EmptyState from "../components/EmptyState.vue";
const { data } = useBilling(),
  { go } = useNavigation();
const selected = ref(dateKey()),
  kind = ref("all");
const events = computed(() =>
  calendarEvents(data.invoices, data.batches, data.plans).filter(
    (event) => kind.value === "all" || event.kind === kind.value,
  ),
);
const agenda = computed(() =>
  events.value.filter((event) => event.date === selected.value),
);
function open(event) {
  if (event.kind === "invoice") go("/facturas", { invoice: event.record });
  else if (event.kind === "batch") go("/lotes", { batch: event.record });
  else go("/recurrencias", { plan: event.record });
}
</script>
<template>
  <div class="page-title">
    <div>
      <p class="eyebrow">PLANIFICACIÓN</p>
      <h1>Calendario de facturación</h1>
      <p>Elegí un día para revisar sus eventos o programar una factura.</p>
    </div>
    <button class="button" @click="go('/facturas', { date: selected })">
      + Programar el {{ selected.split("-").reverse().join("/") }}
    </button>
  </div>
  <div class="calendar-layout">
    <UiCard
      ><div class="row section-toolbar">
        <div class="calendar-legend">
          <span class="legend-invoice">Facturas</span
          ><span class="legend-batch">Lotes borrador</span
          ><span class="legend-plan">Reglas mensuales</span>
        </div>
        <label class="sr-only" for="calendar-kind">Filtrar eventos</label
        ><select id="calendar-kind" v-model="kind">
          <option value="all">Todos los eventos</option>
          <option value="invoice">Sólo facturas</option>
          <option value="batch">Sólo borradores</option>
          <option value="plan">Sólo reglas mensuales</option>
        </select>
      </div>
      <BillingCalendar
        :events="events"
        v-model="selected"
        @select-event="open"
      />
      <p class="muted caption">
        Hora de Argentina. Los lotes borrador no emiten hasta aprobarse. Las
        reglas muestran sólo su próxima ejecución; las facturas canceladas no se
        muestran.
      </p></UiCard
    ><UiCard :title="`Agenda · ${selected.split('-').reverse().join('/')}`"
      ><div v-if="agenda.length" class="agenda">
        <button
          v-for="event in agenda"
          :key="event.id"
          class="agenda-event"
          @click="open(event)"
        >
          <span class="eyebrow">{{
            {
              invoice: "Factura",
              batch: "Lote por aprobar",
              plan: "Regla mensual",
            }[event.kind]
          }}</span
          ><strong>{{ event.title }}</strong
          ><span>{{ event.subtitle }}</span
          ><small>{{ formatDate(event.at) }}</small
          ><StatusBadge :status="event.status" />
        </button>
      </div>
      <EmptyState
        v-else
        icon="calendar"
        title="Día sin eventos"
        text="Podés programar una nueva factura para esta fecha."
      /><button
        class="button secondary full-width"
        @click="go('/facturas', { date: selected })"
      >
        Programar factura
      </button></UiCard
    >
  </div>
</template>
