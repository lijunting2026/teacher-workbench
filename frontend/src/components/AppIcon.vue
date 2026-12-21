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
    <template v-else-if="name === 'bell'">
      <path d="M18 9.5a6 6 0 0 0-12 0c0 6.5-2.5 6.5-2.5 6.5h17S18 16 18 9.5Z" />
      <path d="M9.8 19.5a2.3 2.3 0 0 0 4.4 0" />
    </template>
    <template v-else-if="name === 'sun'">
      <circle cx="12" cy="12" r="4" />
      <path d="M12 2.8v2.1M12 19.1v2.1M2.8 12h2.1M19.1 12h2.1M5.5 5.5l1.5 1.5M17 17l1.5 1.5M18.5 5.5 17 7M7 17l-1.5 1.5" />
    </template>
    <template v-else-if="name === 'cloud'">
      <path d="M6.6 18h10.5a3.6 3.6 0 0 0 .7-7.1 6 6 0 0 0-11.6 1.2A3.2 3.2 0 0 0 6.6 18Z" />
    </template>
    <template v-else-if="name === 'rain'">
      <path d="M6.6 15.5h10.5a3.6 3.6 0 0 0 .7-7.1 6 6 0 0 0-11.6 1.2 3.2 3.2 0 0 0 .4 5.9Z" />
      <path d="M8 19.2v1.3M12 18.5v1.8M16 19.2v1.3" />
    </template>
    <template v-else-if="name === 'snow'">
      <path d="M6.6 15.5h10.5a3.6 3.6 0 0 0 .7-7.1 6 6 0 0 0-11.6 1.2 3.2 3.2 0 0 0 .4 5.9Z" />
      <path d="M8 19.4v.2M12 18.4v.2M16 19.4v.2M10 21v.2M14 21v.2" />
    </template>
    <template v-else-if="name === 'fog'">
      <path d="M5 10h14M3.5 14h17M7 18h10" />
    </template>
    <template v-else-if="name === 'thunder'">
      <path d="M6.6 15.5h10.5a3.6 3.6 0 0 0 .7-7.1 6 6 0 0 0-11.6 1.2 3.2 3.2 0 0 0 .4 5.9Z" />
      <path d="M13 14.5 10.6 18h2.8l-1.2 3.5 3.8-4.5h-2.8l.8-2.5Z" />
    </template>
    <template v-else-if="name === 'wind'">
      <path d="M3 8h10a3 3 0 1 0-3-3M3 12h15.5a3 3 0 1 1-3 3M3 16h7a2.5 2.5 0 1 1-2.5 2.5" />
    </template>
    <template v-else-if="name === 'clock'">
      <circle cx="12" cy="12" r="8.5" />
      <path d="M12 7v5l3.2 2" />
    </template>
    <template v-else-if="name === 'alert'">
      <path d="M12 3.5 21 19H3L12 3.5Z" />
      <path d="M12 9v4.5M12 16.5v.1" />
    </template>
    <template v-else-if="name === 'check'">
      <path d="m5 12.5 4.5 4.5L19 7" />
    </template>
    <template v-else-if="name === 'plus'">
      <path d="M12 5v14M5 12h14" />
    </template>
    <template v-else-if="name === 'trash'">
      <path d="M4 7h16M9 7V4.5h6V7M6.5 7l1 13h9l1-13M10 11v5M14 11v5" />
    </template>
    <template v-else-if="name === 'refresh'">
      <path d="M20 11a8 8 0 0 0-14.7-3L4 10M4 5v5h5M4 13a8 8 0 0 0 14.7 3L20 14M20 19v-5h-5" />
    </template>
    <template v-else-if="name === 'inbox'">
      <path d="M4 5h16l1.5 9v4.5a1.5 1.5 0 0 1-1.5 1.5H4a1.5 1.5 0 0 1-1.5-1.5V14L4 5Z" />
      <path d="M2.5 14h6l1.5 2.5h4l1.5-2.5h6" />
    </template>
    <template v-else-if="name === 'document'">
      <path d="M6 3.5h8l4 4V20a1.5 1.5 0 0 1-1.5 1.5h-11A1.5 1.5 0 0 1 4 20V5a1.5 1.5 0 0 1 1.5-1.5Z" />
      <path d="M14 3.5V8h4M8 12h8M8 15.5h8M8 9h3" />
    </template>
    <template v-else-if="name === 'droplet'">
      <path d="M12 3.5c3.3 4.2 5.5 7.1 5.5 10.2a5.5 5.5 0 0 1-11 0C6.5 10.6 8.7 7.7 12 3.5Z" />
    </template>
    <template v-else-if="name === 'activity'">
      <path d="M3 12h4l2.2-6 4 12 2.3-6H21" />
    </template>
    <template v-else-if="name === 'calendar'">
      <rect x="3.5" y="5" width="17" height="15" rx="2.5" />
      <path d="M3.5 9.5h17M8 3v4M16 3v4" />
    </template>
    <template v-else-if="name === 'chevron-down'">
      <path d="m6 9.5 6 6 6-6" />
    </template>
    <template v-else-if="name === 'close'">
      <path d="M6 6l12 12M18 6 6 18" />
    </template>
    <template v-else-if="name === 'chevron-left'">
      <path d="M14.5 6l-6 6 6 6" />
    </template>
    <template v-else-if="name === 'chevron-right'">
      <path d="M9.5 6l6 6-6 6" />
    </template>
    <template v-else-if="name === 'seat'">
      <rect x="4" y="5" width="6" height="5" rx="1.6" />
      <rect x="14" y="5" width="6" height="5" rx="1.6" />
      <rect x="4" y="14" width="6" height="5" rx="1.6" />
      <rect x="14" y="14" width="6" height="5" rx="1.6" />
    </template>
    <template v-else-if="name === 'print'">
      <path d="M7 8V4h10v4" />
      <path d="M7 17H5a2 2 0 0 1-2-2v-4a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v4a2 2 0 0 1-2 2h-2" />
      <rect x="7" y="14" width="10" height="6" rx="1" />
    </template>
    <template v-else-if="name === 'projector'">
      <rect x="3.5" y="4.5" width="17" height="11" rx="2" />
      <path d="M12 15.5V20M8 20h8M8 9.5h8M8 12h5" />
    </template>
    <template v-else-if="name === 'chat'">
      <path d="M4 5.5h16A1.5 1.5 0 0 1 21.5 7v8a1.5 1.5 0 0 1-1.5 1.5H9l-4.5 3.5v-3.5H4A1.5 1.5 0 0 1 2.5 15V7A1.5 1.5 0 0 1 4 5.5Z" />
    </template>
    <template v-else-if="name === 'edit'">
      <path d="M4 20h4L18.5 9.5l-4-4L4 16v4Z" />
      <path d="m13 7 4 4" />
    </template>
    <template v-else-if="name === 'download'">
      <path d="M12 4v11M7.5 11.5 12 16l4.5-4.5M5 20h14" />
    </template>
    <template v-else>
      <circle cx="12" cy="12" r="3" />
    </template>
  </svg>
</template>
