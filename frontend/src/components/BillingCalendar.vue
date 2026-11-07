<script setup>
import { computed, ref } from "vue";
import { dateKey, monthCells } from "../lib/dates";
const props = defineProps({ events: Array, modelValue: String });
const emit = defineEmits(["update:modelValue", "select-event"]);
const initial = props.modelValue || dateKey();
const month = ref(new Date(`${initial.slice(0, 7)}-01T12:00:00Z`));
const title = computed(() =>
  new Intl.DateTimeFormat("es-AR", {
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  }).format(month.value),
);
const cells = computed(() =>
  monthCells(month.value.getUTCFullYear(), month.value.getUTCMonth()),
);
const byDay = computed(() => {
  const map = {};
  for (const event of props.events) (map[event.date] ||= []).push(event);
  return map;
});
function move(offset) {
  month.value = new Date(
    Date.UTC(
      month.value.getUTCFullYear(),
      month.value.getUTCMonth() + offset,
      1,
    ),
  );
}
function today() {
  const key = dateKey();
  month.value = new Date(`${key.slice(0, 7)}-01T12:00:00Z`);
  emit("update:modelValue", key);
}
</script>
<template>
  <div class="calendar-toolbar">
    <div class="button-group">
      <button
        class="button secondary square"
        aria-label="Mes anterior"
        @click="move(-1)"
      >
        ‹
      </button>
      <h2>{{ title }}</h2>
      <button
        class="button secondary square"
        aria-label="Mes siguiente"
        @click="move(1)"
      >
        ›
      </button>
    </div>
    <button class="button secondary small" @click="today">Hoy</button>
  </div>
  <div class="calendar-scroll">
    <div
      class="calendar-grid"
      role="group"
      aria-label="Calendario de facturación"
    >
      <div
        v-for="day in ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom']"
        :key="day"
        class="weekday"
      >
        {{ day }}
      </div>
      <div
        v-for="day in cells"
        :key="day.key"
        class="calendar-cell"
        :class="{
          outside: !day.current,
          selected: day.key === modelValue,
          today: day.key === dateKey(),
        }"
      >
        <button
          class="day-number"
          :aria-label="`Seleccionar ${day.key}`"
          :aria-pressed="day.key === modelValue"
          @click="emit('update:modelValue', day.key)"
        >
          {{ day.day }}</button
        ><button
          v-for="event in (byDay[day.key] || []).slice(0, 3)"
          :key="event.id"
          class="calendar-event"
          :class="`event-${event.kind} status-${event.status}`"
          :title="`${event.title} · ${event.subtitle}`"
          @click="
            emit('update:modelValue', day.key);
            emit('select-event', event);
          "
        >
          {{ event.title }}</button
        ><button
          v-if="(byDay[day.key]?.length || 0) > 3"
          class="more-events"
          @click="emit('update:modelValue', day.key)"
        >
          +{{ byDay[day.key].length - 3 }} más
        </button>
      </div>
    </div>
  </div>
</template>
