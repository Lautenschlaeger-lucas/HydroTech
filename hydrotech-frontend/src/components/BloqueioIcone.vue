<template>
  <!-- Cavalete de interdição -->
  <svg :width="size" :height="size" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <rect x="2" y="7" width="20" height="7" rx="1.5" />
    <path d="m6 7 4 7M12 7l4 7M18 7l3 5" />
    <path d="M5 14v6M19 14v6" />
  </svg>
</template>

<script setup>
defineProps({ size: { type: Number, default: 20 } })
</script>
