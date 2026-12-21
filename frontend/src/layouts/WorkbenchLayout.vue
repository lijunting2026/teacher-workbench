<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import AppIcon from '../components/AppIcon.vue'
import NotificationCenter from '../components/NotificationCenter.vue'
import StatusCapsule from '../components/StatusCapsule.vue'
import { usePresence } from '../composables/usePresence'
import { useAuthStore } from '../stores/auth'

interface NavItem {
  name: string
  label: string
  icon: string
}

const navItems: NavItem[] = [
  { name: 'today', label: '今日', icon: 'today' },
  { name: 'teaching', label: '教学', icon: 'teaching' },
  { name: 'class', label: '班级', icon: 'class' },
  { name: 'growth', label: '成长', icon: 'growth' },
  { name: 'application', label: '申报', icon: 'application' },
  { name: 'knowledge', label: '知识库', icon: 'knowledge' },
  { name: 'settings', label: '设置', icon: 'settings' },
]

const SIDEBAR_STORAGE_KEY = 'teacherWorkbenchSidebarCollapsed'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

usePresence()

const collapsed = ref(localStorage.getItem(SIDEBAR_STORAGE_KEY) === '1')
const currentTitle = computed(() => route.meta.title ?? '今日')

function toggleSidebar(): void {
  collapsed.value = !collapsed.value
  localStorage.setItem(SIDEBAR_STORAGE_KEY, collapsed.value ? '1' : '0')
}

function goTo(name: string): void {
  if (route.name !== name) {
    void router.push({ name })
  }
}

async function handleLogout(): Promise<void> {
  await auth.logout()
  await router.replace({ name: 'login' })
}
</script>

<template>
  <div class="app-shell" :class="{ 'is-collapsed': collapsed }">
    <aside class="sidebar" aria-label="主导航">
      <div class="sidebar-brand">
        <div class="brand-mark" aria-hidden="true"><span></span><span></span><span></span></div>
        <div v-if="!collapsed" class="brand-copy">
          <strong>教师工作台</strong>
          <small>TEACHER DESK</small>
        </div>
        <button
          class="sidebar-toggle"
          type="button"
          :aria-label="collapsed ? '展开菜单' : '收起菜单'"
          :title="collapsed ? '展开菜单' : '收起菜单'"
          @click="toggleSidebar"
        >
          <AppIcon :name="collapsed ? 'chevron-right' : 'chevron-left'" :size="16" />
        </button>
      </div>

      <nav class="sidebar-nav">
        <button
          v-for="item in navItems"
          :key="item.name"
          type="button"
          class="nav-item"
          :class="{ active: route.name === item.name }"
          :title="collapsed ? item.label : undefined"
          :aria-current="route.name === item.name ? 'page' : undefined"
          @click="goTo(item.name)"
        >
          <AppIcon :name="item.icon" :size="19" />
          <span v-if="!collapsed">{{ item.label }}</span>
        </button>
      </nav>

      <div class="sidebar-foot">
        <div class="local-status" :title="collapsed ? '本地数据，仅保存在此设备' : undefined">
          <span class="status-dot"></span>
          <div v-if="!collapsed">
            <strong>本地数据</strong>
            <small>仅保存在此设备</small>
          </div>
        </div>
        <button
          v-if="!collapsed && auth.user"
          class="sidebar-user"
          type="button"
          @click="goTo('settings')"
        >
          <span class="avatar">{{ (auth.user.display_name || auth.user.username).slice(0, 1) }}</span>
          <span class="sidebar-user-copy">
            <strong>{{ auth.user.display_name || auth.user.username }}</strong>
            <small>教师账号</small>
          </span>
        </button>
      </div>
    </aside>

    <div class="main">
      <header class="topbar">
        <div class="topbar-left">
          <span class="crumb">教师工作台 <span>/</span> <strong>{{ currentTitle }}</strong></span>
        </div>
        <div class="topbar-right">
          <StatusCapsule />
          <NotificationCenter />
          <span class="local-pill">本地单机版</span>
          <button class="topbar-user" type="button" title="账号与设置" @click="goTo('settings')">
            {{ auth.user?.display_name || auth.user?.username || '教师' }}
          </button>
          <button class="logout-btn" type="button" @click="handleLogout">退出</button>
        </div>
      </header>

      <main class="content">
        <router-view v-slot="{ Component }">
          <transition name="page" mode="out-in">
            <component :is="Component" />
          </transition>
        </router-view>
      </main>
    </div>
  </div>
</template>

<style scoped>
.app-shell {
  --sidebar-space: 272px;
  display: grid;
  grid-template-columns: var(--sidebar-space) minmax(0, 1fr);
  min-height: 100vh;
  transition: grid-template-columns var(--motion-base) var(--ease-out);
}

.app-shell.is-collapsed {
  --sidebar-space: 116px;
}

.sidebar {
  position: fixed;
  top: 16px;
  left: 16px;
  bottom: 16px;
  z-index: 40;
  display: flex;
  flex-direction: column;
  width: 240px;
  padding: 20px 14px 16px;
  overflow-x: hidden;
  overflow-y: auto;
  color: #eef5f0;
  background:
    radial-gradient(circle at 20% 0%, rgba(185, 122, 46, 0.2), transparent 30%),
    linear-gradient(180deg, #173b35 0%, #122b27 58%, #0f2421 100%);
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 22px;
  box-shadow: var(--shadow-sidebar);
  transition:
    width var(--motion-base) var(--ease-out),
    padding var(--motion-base) var(--ease-out);
  scrollbar-width: none;
}

.sidebar::-webkit-scrollbar {
  width: 0;
}

.is-collapsed .sidebar {
  align-items: center;
  width: 84px;
  padding: 16px 10px;
}

.sidebar-brand {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 0 2px 18px;
  width: 100%;
}

.is-collapsed .sidebar-brand {
  flex-direction: column;
  gap: 12px;
  padding-bottom: 14px;
}

.brand-mark {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 3px;
  width: 40px;
  height: 40px;
  padding: 8px;
  border-radius: 13px;
  background: var(--color-accent-2);
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.35);
  flex: none;
}

.brand-mark span {
  display: block;
  border-radius: 2px;
  background: #173b35;
}

.brand-mark span:nth-child(1) {
  height: 60%;
  align-self: end;
}

.brand-mark span:nth-child(2) {
  height: 100%;
}

.brand-mark span:nth-child(3) {
  height: 75%;
  align-self: end;
}

.brand-copy {
  min-width: 0;
  flex: 1;
}

.brand-copy strong {
  display: block;
  font-size: 17px;
  letter-spacing: 0.04em;
}

.brand-copy small {
  display: block;
  margin-top: 2px;
  color: rgba(238, 245, 240, 0.58);
  font-size: 11px;
  letter-spacing: 0.12em;
}

.sidebar-toggle {
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  padding: 0;
  margin-left: auto;
  border: 1px solid rgba(255, 255, 255, 0.14);
  border-radius: 9px;
  background: rgba(255, 255, 255, 0.06);
  color: rgba(238, 245, 240, 0.72);
  flex: none;
  transition: background var(--motion-fast) var(--ease-out), color var(--motion-fast) var(--ease-out);
}

.is-collapsed .sidebar-toggle {
  margin-left: 0;
}

.sidebar-toggle:hover {
  background: rgba(255, 255, 255, 0.13);
  color: #fff;
}

.sidebar-nav {
  display: flex;
  flex-direction: column;
  gap: 6px;
  width: 100%;
}

.nav-item {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
  min-height: 44px;
  padding: 9px 13px;
  border: 1px solid transparent;
  border-radius: 12px;
  background: transparent;
  color: rgba(238, 245, 240, 0.7);
  font-size: var(--text-base);
  text-align: left;
  transition: background var(--motion-fast) var(--ease-out), color var(--motion-fast) var(--ease-out);
}

.is-collapsed .nav-item {
  justify-content: center;
  padding: 10px;
}

.nav-item:hover {
  color: #fff;
  background: rgba(255, 255, 255, 0.06);
}

.nav-item.active {
  color: #fff;
  background: rgba(255, 255, 255, 0.11);
  border-color: rgba(255, 255, 255, 0.11);
  box-shadow: inset 3px 0 0 var(--color-accent-2);
}

.nav-item.active svg {
  color: #e7c98e;
}

.sidebar-foot {
  width: 100%;
  margin-top: auto;
  padding-top: 18px;
}

.local-status {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 0 8px;
}

.is-collapsed .local-status {
  justify-content: center;
  padding: 0;
}

.status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #74b78f;
  box-shadow: 0 0 0 4px rgba(116, 183, 143, 0.12);
  flex: none;
}

.local-status strong {
  display: block;
  font-size: 12.5px;
  font-weight: 600;
}

.local-status small {
  display: block;
  margin-top: 1px;
  color: rgba(238, 245, 240, 0.48);
  font-size: 11px;
}

.sidebar-user {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  margin-top: 14px;
  padding: 9px 8px;
  border: 0;
  border-top: 1px solid rgba(255, 255, 255, 0.1);
  background: transparent;
  color: inherit;
  text-align: left;
}

.avatar {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  border-radius: 50%;
  background: var(--color-accent-2);
  color: #173b35;
  font-weight: 700;
  flex: none;
}

.sidebar-user-copy {
  min-width: 0;
}

.sidebar-user-copy strong {
  display: block;
  overflow: hidden;
  font-size: 13px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.sidebar-user-copy small {
  display: block;
  color: rgba(238, 245, 240, 0.48);
  font-size: 11px;
}

.main {
  grid-column: 2;
  min-width: 0;
}

.topbar {
  position: sticky;
  top: 0;
  z-index: 20;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
  min-height: var(--topbar-height);
  padding: 10px 34px;
  background: rgba(242, 239, 231, 0.82);
  backdrop-filter: blur(18px);
  border-bottom: 1px solid rgba(222, 215, 202, 0.75);
}

.topbar-left,
.topbar-right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.crumb {
  color: var(--color-muted);
  font-size: 13.5px;
  letter-spacing: 0.02em;
}

.crumb span {
  margin: 0 7px;
  color: #b2aa9b;
}

.crumb strong {
  color: var(--color-ink);
  font-weight: 600;
}

.local-pill {
  padding: 4px 10px;
  border: 1px solid #d8c39d;
  border-radius: 999px;
  background: #f7edd9;
  color: #7d5b27;
  font-size: 12px;
  line-height: 1.5;
  white-space: nowrap;
}

.topbar-user,
.logout-btn {
  min-height: 34px;
  padding: 5px 12px;
  border: 1px solid var(--color-line);
  border-radius: 10px;
  background: rgba(255, 253, 248, 0.74);
  color: var(--color-ink-2);
  font-size: 13.5px;
  font-weight: 600;
  transition: border-color var(--motion-fast) var(--ease-out), background var(--motion-fast) var(--ease-out);
}

.topbar-user:hover,
.logout-btn:hover {
  border-color: #c9bda9;
  background: var(--color-card);
}

.logout-btn {
  color: var(--color-muted);
}

.content {
  width: min(1480px, 100%);
  margin: 0 auto;
  padding: 28px 36px 36px;
}

@media (max-width: 1100px) {
  .topbar-right {
    gap: 8px;
  }

  .app-shell {
    --sidebar-space: 112px;
  }
  .sidebar {
    width: 80px;
    padding: 16px 10px;
  }
  .brand-copy,
  .nav-item span,
  .local-status div,
  .sidebar-user-copy {
    display: none;
  }
  .sidebar-brand {
    flex-direction: column;
    gap: 12px;
  }
  .sidebar-toggle {
    margin-left: 0;
  }
  .nav-item {
    justify-content: center;
    padding: 10px;
  }
  .local-status {
    justify-content: center;
    padding: 0;
  }
  .content {
    padding: 26px 24px 46px;
  }
  .topbar {
    padding: 10px 22px;
  }
}

@media (max-width: 720px) {
  .crumb {
    display: none;
  }

  .app-shell,
  .app-shell.is-collapsed {
    --sidebar-space: 0px;
    grid-template-columns: 1fr;
  }
  .sidebar,
  .is-collapsed .sidebar {
    display: none;
  }
  .main {
    grid-column: 1;
  }
  .content {
    padding: 20px 16px 40px;
  }
  .local-pill {
    display: none;
  }
  .topbar {
    padding: 10px 16px;
  }
}
</style>
