<script setup>
import { computed, ref } from "vue";
import { useBilling } from "../composables/useBilling";
import UiCard from "../components/UiCard.vue";
import EmptyState from "../components/EmptyState.vue";
import { formatDate } from "../lib/dates";
const { data } = useBilling(),
  search = ref("");
const filtered = computed(() =>
  data.audit.filter((event) =>
    `${event.action} ${event.object_type} ${event.object_id} ${JSON.stringify(event.details)}`
      .toLowerCase()
      .includes(search.value.toLowerCase()),
  ),
);
</script>
<template>
  <div class="page-title">
    <div>
      <p class="eyebrow">TRAZABILIDAD</p>
      <h1>Avisos e historial</h1>
      <p>Información pendiente y decisiones registradas en la operación.</p>
    </div>
  </div>
  <UiCard
    title="Avisos pendientes"
    description="Si faltan datos, no se emite ni se envía. Estos avisos aparecen en la aplicación."
    ><ul v-if="data.alerts.length" class="alert-list">
      <li v-for="alert in data.alerts" :key="alert.id">
        <span class="alert-marker">!</span>
        <div>
          <strong>{{ alert.message }}</strong
          ><small>{{ formatDate(alert.updated_at) }}</small>
        </div>
      </li>
    </ul>
    <EmptyState
      v-else
      icon="check"
      title="No hay avisos pendientes"
      text="Cuando una operación requiera revisión, aparecerá acá." /></UiCard
  ><UiCard title="Historial de actividad"
    ><div class="filters">
      <label class="search-field"
        >Buscar en el historial<input
          type="search"
          v-model="search"
          placeholder="Acción, registro o motivo" /></label
      ><span class="result-count">{{ filtered.length }} eventos</span>
    </div>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Fecha</th>
            <th>Acción</th>
            <th>Registro</th>
            <th>Usuario</th>
            <th>Detalle</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="event in filtered" :key="event.id">
            <td>{{ formatDate(event.created_at) }}</td>
            <td>{{ event.action }}</td>
            <td>{{ event.object_type }} #{{ event.object_id }}</td>
            <td>{{ event.actor ? `Usuario #${event.actor}` : "Sistema" }}</td>
            <td>
              <details>
                <summary>Ver datos</summary>
                <pre>{{ JSON.stringify(event.details, null, 2) }}</pre>
              </details>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <EmptyState
      v-if="!filtered.length"
      icon="history"
      title="Sin eventos"
      text="Las acciones y decisiones se registrarán en este historial."
  /></UiCard>
</template>
