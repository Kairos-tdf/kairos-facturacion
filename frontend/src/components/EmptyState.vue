<script setup>
import AppIcon from "./AppIcon.vue";
defineProps({
  title: String,
  text: String,
  icon: { type: String, default: "invoice" },
});
</script>
<template>
  <div class="empty-state">
    <AppIcon :name="icon" />
    <h3>{{ title }}</h3>
    <p>{{ text }}</p>
    <slot />
  </div>
</template>
