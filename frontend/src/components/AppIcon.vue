<script setup lang="ts">
withDefaults(
  defineProps<{
    name: string
    size?: number
  }>(),
  { size: 20 },
)
</script>

<template>
  <svg
    :width="size"
    :height="size"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    stroke-width="1.7"
    stroke-linecap="round"
    stroke-linejoin="round"
    aria-hidden="true"
  >
    <template v-if="name === 'today'">
      <circle cx="12" cy="12" r="4.2" />
      <path d="M12 2.5v2.2M12 19.3v2.2M2.5 12h2.2M19.3 12h2.2M5.3 5.3l1.6 1.6M17.1 17.1l1.6 1.6M18.7 5.3l-1.6 1.6M6.9 17.1l-1.6 1.6" />
    </template>
    <template v-else-if="name === 'teaching'">
      <rect x="3.5" y="5" width="17" height="15" rx="2.5" />
      <path d="M3.5 9.5h17M8 3v4M16 3v4M8 13.5h3M8 16.8h6" />
    </template>
    <template v-else-if="name === 'class'">
      <circle cx="9" cy="8.5" r="3" />
      <path d="M3.5 19c.4-3.2 2.3-5 5.5-5s5.1 1.8 5.5 5" />
      <path d="M16 6.2a2.7 2.7 0 0 1 0 5.2M17.2 14.4c1.9.5 3 1.9 3.3 4.1" />
    </template>
    <template v-else-if="name === 'growth'">
      <path d="M5 19c1.5-4.8 4.2-7.6 8-8.6 2.4-.6 4.4-.4 6 .3" />
      <path d="M13 10.4c.2-3.3 2.1-5.4 5.7-6.2.3 3.8-1.3 6.4-5.7 6.2Z" />
      <path d="M8.8 14.6c-2.2-.5-3.7-2-4.3-4.5 2.4-.1 4.1.8 5.1 2.6" />
    </template>
    <template v-else-if="name === 'application'">
      <path d="M3.8 7.2a2 2 0 0 1 2-2h4l1.8 2h6.6a2 2 0 0 1 2 2v8.6a2 2 0 0 1-2 2H5.8a2 2 0 0 1-2-2V7.2Z" />
      <path d="M8.5 13.2l2.4 2.4 4.6-4.7" />
    </template>
    <template v-else-if="name === 'knowledge'">
      <path d="M4 5.5c2.8-.6 5.5 0 8 1.7v12c-2.5-1.7-5.2-2.3-8-1.7v-12Z" />
      <path d="M20 5.5c-2.8-.6-5.5 0-8 1.7v12c2.5-1.7 5.2-2.3 8-1.7v-12Z" />
    </template>
    <template v-else-if="name === 'settings'">
      <path d="M4 7h10M18 7h2M4 17h2M10 17h10M4 12h4M12 12h8" />
      <circle cx="16" cy="7" r="2" />
      <circle cx="8" cy="17" r="2" />
      <circle cx="10" cy="12" r="2" />
    </template>
    <template v-else-if="name === 'chevron-left'">
      <path d="M14.5 6l-6 6 6 6" />
    </template>
    <template v-else-if="name === 'chevron-right'">
      <path d="M9.5 6l6 6-6 6" />
    </template>
    <template v-else>
      <circle cx="12" cy="12" r="3" />
    </template>
  </svg>
</template>
