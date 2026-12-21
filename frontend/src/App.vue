<script setup lang="ts">
import {
  NConfigProvider,
  NMessageProvider,
  dateZhCN,
  zhCN,
  type GlobalThemeOverrides,
} from 'naive-ui'

const themeOverrides: GlobalThemeOverrides = {
  common: {
    primaryColor: '#1f5b52',
    primaryColorHover: '#2e7567',
    primaryColorPressed: '#17473f',
    primaryColorSuppl: '#2e7567',
    borderRadius: '10px',
    fontFamily: '"Microsoft YaHei", "PingFang SC", "Noto Sans SC", sans-serif',
    fontSize: '15px',
  },
}
</script>

<template>
  <n-config-provider :theme-overrides="themeOverrides" :locale="zhCN" :date-locale="dateZhCN">
    <n-message-provider>
      <router-view />
    </n-message-provider>
  </n-config-provider>
</template>
