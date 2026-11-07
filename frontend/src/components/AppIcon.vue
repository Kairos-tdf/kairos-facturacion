<script setup>
defineProps({ name: String });
const paths = {
  mail: "M3 5h18v14H3Z M3 5l9 8 9-8",
  home: "M3 10 12 3l9 7v10H3Z M9 20v-7h6v7",
  clients:
    "M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2 M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8 M22 21v-2a4 4 0 0 0-3-3.87 M16 3.13a4 4 0 0 1 0 7.75",
  invoice: "M6 3h9l4 4v14H5V3Z M14 3v5h5 M8 12h8 M8 16h8",
  calendar: "M4 5h16v16H4Z M16 3v4 M8 3v4 M4 10h16 M8 14h2 M14 14h2 M8 17h2",
  batch: "M4 3h13v14H4Z M8 17v4h13V7h-4 M7 7h7 M7 11h7",
  repeat:
    "M20 7H7a4 4 0 0 0-4 4 M17 4l3 3-3 3 M4 17h13a4 4 0 0 0 4-4 M7 14l-3 3 3 3",
  history: "M3 11a9 9 0 1 1 2.6 7 M3 4v7h7 M12 7v5l3 2",
  arrow: "M5 12h14 M13 6l6 6-6 6",
  plus: "M12 5v14 M5 12h14",
  upload: "M12 16V3 M7 8l5-5 5 5 M3 16v5h18v-5",
  search: "M21 21l-5-5 M10 18a8 8 0 1 0 0-16 8 8 0 0 0 0 16",
  check: "M5 12l4 4L19 6",
};
</script>
<template>
  <svg
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    stroke-width="1.7"
    stroke-linecap="round"
    stroke-linejoin="round"
    aria-hidden="true"
  >
    <path :d="paths[name] || paths.invoice" />
  </svg>
</template>
