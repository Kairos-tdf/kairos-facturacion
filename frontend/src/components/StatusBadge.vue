<script setup>
defineProps({ status: String });
const labels = {
  pending: "Programada",
  processing: "Procesando",
  authorized: "Autorizada",
  rejected: "Rechazada",
  uncertain: "Por confirmar",
  blocked: "Requiere revisión",
  cancelled: "Cancelada",
  draft: "Borrador",
  approved: "Aprobado",
  active: "Activa",
  paused: "Pausada",
  sent: "Enviado",
  sending: "Enviando",
  not_configured: "Faltan datos",
  error: "Error",
  uploaded: "Archivado",
};
</script>
<template>
  <span class="badge" :class="`badge-${status}`">{{
    labels[status] || status
  }}</span>
</template>
