<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { NButton, NInput } from 'naive-ui'

import AppIcon from '../components/AppIcon.vue'
import { ApiError } from '../api/client'
import { fetchAiStatus, type AiStatus } from '../api/teaching'
import { useAuthStore } from '../stores/auth'

interface SettingCategory {
  key: string
  title: string
  description: string
  icon: string
  status: string
}

const auth = useAuthStore()

const joinedAt = computed(() => {
  if (!auth.user) {
    return ''
  }
  return new Date(auth.user.created_at).toLocaleString('zh-CN', { hour12: false })
})

const passwordForm = reactive({
  current: '',
  next: '',
  confirm: '',
})
const submitting = ref(false)
const formError = ref('')
const formSuccess = ref('')

const aiStatus = ref<AiStatus | null>(null)
const aiStatusError = ref('')

const aiStatusText = computed(() => {
  if (aiStatusError.value) {
    return '状态未知'
  }
  if (!aiStatus.value) {
    return '检查中…'
  }
  return aiStatus.value.available ? '已配置（后端环境变量）' : '未配置 · 提示词可用'
})

const aiStatusMessage = computed(() => {
  if (aiStatusError.value) {
    return aiStatusError.value
  }
  if (!aiStatus.value) {
    return '正在检测后端 AI 配置…'
  }
  return aiStatus.value.message
})

const categories = computed<SettingCategory[]>(() => [
  { key: 'import', title: '导入中心', description: '名册、课表、成绩与错题的预览、字段映射和回滚。', icon: 'teaching', status: '后续接入' },
  { key: 'backup', title: '备份与恢复', description: '自动备份、手动备份、恢复和全量导出。', icon: 'application', status: '后续接入' },
  { key: 'notifications', title: '通知中心', description: '健康、天气、待办与申报提醒统一管理。', icon: 'today', status: '后续接入' },
  { key: 'wellness', title: '健康提醒', description: '久坐、喝水、深夜提醒与免打扰状态。', icon: 'growth', status: '后续接入' },
  { key: 'weather', title: '天气', description: '城市、天气源、提醒规则与缓存策略。', icon: 'today', status: '后续接入' },
  { key: 'ai', title: 'AI 与隐私', description: 'DeepSeek Key 仅存后端环境变量；学生姓名默认脱敏，所有输出先作为草稿确认。', icon: 'knowledge', status: aiStatusText.value },
  { key: 'appearance', title: '外观与快捷键', description: '界面风格、桌面主页开关和全局快捷键。', icon: 'settings', status: '后续接入' },
  { key: 'about', title: '关于与更新', description: '版本信息、数据目录和更新检查。', icon: 'class', status: '后续接入' },
])

async function loadAiStatus(): Promise<void> {
  aiStatusError.value = ''
  try {
    aiStatus.value = await fetchAiStatus()
  } catch (error) {
    aiStatus.value = null
    aiStatusError.value = error instanceof ApiError ? error.message : '读取 AI 状态失败'
  }
}

onMounted(() => {
  void loadAiStatus()
})

async function handleChangePassword(): Promise<void> {
  if (submitting.value) {
    return
  }
  formError.value = ''
  formSuccess.value = ''
  if (!passwordForm.current || !passwordForm.next) {
    formError.value = '请填写当前密码和新密码'
    return
  }
  if (passwordForm.next.length < 8) {
    formError.value = '新密码至少需要 8 个字符'
    return
  }
  if (passwordForm.next !== passwordForm.confirm) {
    formError.value = '两次输入的新密码不一致'
    return
  }
  if (passwordForm.next === passwordForm.current) {
    formError.value = '新密码不能与当前密码相同'
    return
  }
  submitting.value = true
  try {
    const message = await auth.changePassword(passwordForm.current, passwordForm.next)
    formSuccess.value = `${message}，下次登录请使用新密码。`
    passwordForm.current = ''
    passwordForm.next = ''
    passwordForm.confirm = ''
  } catch (error) {
    formError.value = error instanceof ApiError ? error.message : '修改密码失败，请稍后重试'
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <section class="workbench-page settings-page">
    <header class="workbench-head">
      <div>
        <p class="eyebrow">SETTINGS · 系统设置</p>
        <h1>设置</h1>
        <p class="sub">账号安全、导入备份、提醒偏好与隐私设置。</p>
      </div>
    </header>

    <div class="settings-grid">
      <article class="settings-card">
        <h2>账号信息</h2>
        <dl class="account-list">
          <div>
            <dt>姓名</dt>
            <dd>{{ auth.user?.display_name || '未设置' }}</dd>
          </div>
          <div>
            <dt>账号</dt>
            <dd>{{ auth.user?.username || '-' }}</dd>
          </div>
          <div>
            <dt>角色</dt>
            <dd>{{ auth.user?.role === 'teacher' ? '教师' : auth.user?.role || '-' }}</dd>
          </div>
          <div>
            <dt>创建时间</dt>
            <dd>{{ joinedAt || '-' }}</dd>
          </div>
        </dl>
        <p class="settings-hint">账号与数据都保存在本机，不会自动上传到云端。</p>
      </article>

      <article class="settings-card">
        <h2>修改密码</h2>
        <p class="settings-hint">建议首次登录后立即修改初始密码；新密码至少 8 个字符。</p>
        <form class="password-form" @submit.prevent="handleChangePassword">
          <div class="field">
            <span>当前密码</span>
            <n-input
              v-model:value="passwordForm.current"
              type="password"
              show-password-on="click"
              placeholder="请输入当前密码"
              autocomplete="current-password"
              :disabled="submitting"
            />
          </div>
          <div class="form-row">
            <div class="field">
              <span>新密码</span>
              <n-input
                v-model:value="passwordForm.next"
                type="password"
                show-password-on="click"
                placeholder="至少 8 个字符"
                autocomplete="new-password"
                :disabled="submitting"
              />
            </div>
            <div class="field">
              <span>确认新密码</span>
              <n-input
                v-model:value="passwordForm.confirm"
                type="password"
                show-password-on="click"
                placeholder="再次输入新密码"
                autocomplete="new-password"
                :disabled="submitting"
              />
            </div>
          </div>
          <p v-if="formError" class="form-error" role="alert">{{ formError }}</p>
          <p v-if="formSuccess" class="form-success" role="status">{{ formSuccess }}</p>
          <div class="form-actions">
            <n-button attr-type="submit" type="primary" :loading="submitting" :disabled="submitting">
              更新密码
            </n-button>
          </div>
        </form>
      </article>
    </div>

    <div class="ai-status-banner" :class="{ ready: aiStatus?.available }">
      <span class="setting-item-icon"><AppIcon name="knowledge" :size="18" /></span>
      <div>
        <strong>AI 可选增强：{{ aiStatusText }}</strong>
        <p>{{ aiStatusMessage }}</p>
      </div>
    </div>

    <h2 class="section-title">设置分类</h2>
    <div class="setting-item-grid">
      <article v-for="category in categories" :key="category.key" class="setting-item">
        <span class="setting-item-icon"><AppIcon :name="category.icon" :size="18" /></span>
        <div class="setting-item-copy">
          <div class="setting-item-title">
            <h3>{{ category.title }}</h3>
            <span class="setting-item-status">{{ category.status }}</span>
          </div>
          <p>{{ category.description }}</p>
        </div>
      </article>
    </div>
  </section>
</template>

<style scoped>
.settings-grid {
  display: grid;
  grid-template-columns: minmax(260px, 0.8fr) minmax(340px, 1.2fr);
  gap: 16px;
  margin-bottom: 30px;
}

.settings-card {
  padding: 22px 24px;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-lg);
  background: rgba(255, 253, 248, 0.86);
  box-shadow: 0 12px 32px rgba(23, 34, 31, 0.035);
}

.settings-card h2 {
  font-family: var(--font-display);
  font-size: 21px;
  line-height: 1.3;
}

.settings-hint {
  margin-top: 8px;
  color: var(--color-muted);
  font-size: 14px;
  line-height: 1.6;
}

.account-list {
  margin: 16px 0 0;
}

.account-list > div {
  display: flex;
  justify-content: space-between;
  gap: 18px;
  padding: 9px 0;
  border-bottom: 1px solid var(--color-line-soft);
}

.account-list > div:last-child {
  border-bottom: 0;
}

.account-list dt {
  color: var(--color-muted);
  font-size: 14px;
}

.account-list dd {
  margin: 0;
  color: var(--color-ink);
  font-size: 14px;
  font-weight: 600;
  text-align: right;
}

.password-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
  margin-top: 16px;
}

.form-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.field > span {
  color: var(--color-ink-2);
  font-size: 14px;
  font-weight: 600;
}

.form-error,
.form-success {
  padding: 9px 12px;
  border-radius: 10px;
  font-size: 14px;
  line-height: 1.5;
}

.form-error {
  border: 1px solid #e5c4bd;
  background: var(--color-danger-soft);
  color: #7f3a31;
}

.form-success {
  border: 1px solid #bfd9cf;
  background: var(--color-primary-soft);
  color: #245f54;
}

.form-actions {
  display: flex;
}

.ai-status-banner {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  margin-bottom: 20px;
  padding: 14px 16px;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-md);
  background: rgba(255, 253, 248, 0.72);
}

.ai-status-banner.ready {
  border-color: rgba(31, 91, 82, 0.28);
  background: linear-gradient(135deg, rgba(220, 235, 229, 0.7), rgba(255, 253, 248, 0.92));
}

.ai-status-banner strong {
  display: block;
  color: var(--color-ink);
  font-size: 15px;
  line-height: 1.45;
}

.ai-status-banner p {
  margin: 3px 0 0;
  color: var(--color-muted);
  font-size: 14px;
  line-height: 1.55;
}

.section-title {
  margin-bottom: 14px;
  font-family: var(--font-display);
  font-size: 20px;
}

.setting-item-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: 12px;
}

.setting-item {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 15px 16px;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-md);
  background: rgba(255, 253, 248, 0.72);
}

.setting-item-icon {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  border-radius: 10px;
  background: var(--color-primary-soft);
  color: var(--color-primary);
  flex: none;
}

.setting-item-copy {
  min-width: 0;
  flex: 1;
}

.setting-item-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.setting-item h3 {
  font-size: 15px;
  line-height: 1.5;
}

.setting-item-status {
  color: var(--color-muted-2);
  font-size: 12px;
  white-space: nowrap;
}

.setting-item p {
  margin-top: 4px;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.55;
}

@media (max-width: 960px) {
  .settings-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 560px) {
  .form-row {
    grid-template-columns: 1fr;
  }
}
</style>
