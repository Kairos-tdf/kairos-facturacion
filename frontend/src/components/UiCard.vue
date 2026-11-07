<script setup>
defineProps({ title: String, description: String });
</script>
<template>
  <section class="card">
    <div v-if="title" class="card-heading">
      <div>
        <h2>{{ title }}</h2>
        <p v-if="description" class="muted">{{ description }}</p>
      </div>
      <slot name="actions" />
    </div>
    <slot />
  </section>
</template>
