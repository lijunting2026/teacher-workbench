<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useMessage } from 'naive-ui'

import AppIcon from '../../components/AppIcon.vue'
import {
  createTeachingResource,
  fetchTeachingResources,
  updateTeachingResource,
  useTeachingResource,
  type TeachingResource,
} from '../../api/teaching'
import {
  RESOURCE_TYPE_LABELS,
  RESOURCE_TYPE_OPTIONS,
  errorMessage,
  formatDateTime,
} from './teaching-utils'

interface ResourceDraft {
  title: string
  resource_type: string
  subject_name: string
  grade_name: string
  description: string
  tags_text: string
  external_url: string
  local_path: string
  content: string
  favorite: boolean
}

const emit = defineEmits<{
  (event: 'changed'): void
}>()

const message = useMessage()
const resources = ref<TeachingResource[]>([])
const loading = ref(true)
const loadError = ref('')
const filterType = ref('')
const search = ref('')
const saving = ref(false)
const busyId = ref<string | null>(null)
const modalOpen = ref(false)
const editingId = ref<string | null>(null)
const presenting = ref<TeachingResource | null>(null)
const presentationLayer = ref<HTMLElement | null>(null)
const form = reactive<ResourceDraft>(emptyDraft())

const hasActiveFilter = computed(() => Boolean(filterType.value || search.value.trim()))

function emptyDraft(): ResourceDraft {
  return {
    title: '',
    resource_type: 'courseware',
    subject_name: '数学',
    grade_name: '',
    description: '',
    tags_text: '',
    external_url: '',
    local_path: '',
    content: '',
    favorite: false,
  }
}

function parseTags(value: string): string[] {
  const seen = new Set<string>()
  const result: string[] = []
  for (const raw of value.split(/[,，、\n]/)) {
    const tag = raw.trim()
    if (!tag || seen.has(tag)) {
      continue
    }
    seen.add(tag)
    result.push(tag)
  }
  return result
}

function statusLabel(item: TeachingResource): string {
  return RESOURCE_TYPE_LABELS[item.resource_type] ?? item.resource_type
}

function replaceResource(updated: TeachingResource): void {
  const index = resources.value.findIndex((item) => item.id === updated.id)
  if (index >= 0) {
    resources.value[index] = updated
  }
}

async function loadResources(): Promise<void> {
  loading.value = true
  loadError.value = ''
  try {
    resources.value = await fetchTeachingResources({
      type: filterType.value || undefined,
      search: search.value,
    })
  } catch (error) {
    loadError.value = errorMessage(error)
  } finally {
    loading.value = false
  }
}

function openCreate(): void {
  editingId.value = null
  Object.assign(form, emptyDraft())
  modalOpen.value = true
}

function openEdit(item: TeachingResource): void {
  editingId.value = item.id
  form.title = item.title
  form.resource_type = item.resource_type
  form.subject_name = item.subject_name
  form.grade_name = item.grade_name
  form.description = item.description
  form.tags_text = item.tags.join('，')
  form.external_url = item.external_url ?? ''
  form.local_path = item.local_path ?? ''
  form.content = item.content
  form.favorite = item.favorite
  modalOpen.value = true
}

function closeModal(): void {
  if (!saving.value) {
    modalOpen.value = false
  }
}

async function saveResource(): Promise<void> {
  if (saving.value) {
    return
  }
  const title = form.title.trim()
  if (!title) {
    message.info('请填写资源标题')
    return
  }
  const externalUrl = form.external_url.trim()
  if (externalUrl && !/^https?:\/\//i.test(externalUrl)) {
    message.info('外部链接需要以 http:// 或 https:// 开头')
    return
  }
  saving.value = true
  try {
    const payload = {
      title,
      resource_type: form.resource_type,
      subject_name: form.subject_name.trim(),
      grade_name: form.grade_name.trim(),
      description: form.description,
      tags: parseTags(form.tags_text),
      external_url: externalUrl || null,
      local_path: form.local_path.trim() || null,
      content: form.content,
      favorite: form.favorite,
    }
    const saved = editingId.value
      ? await updateTeachingResource(editingId.value, payload)
      : await createTeachingResource(payload)
    modalOpen.value = false
    await loadResources()
    message.success(editingId.value ? '教学资源已更新' : '教学资源已创建')
    emit('changed')
    void saved
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    saving.value = false
  }
}

async function toggleFavorite(item: TeachingResource): Promise<void> {
  if (busyId.value) {
    return
  }
  busyId.value = item.id
  try {
    const updated = await updateTeachingResource(item.id, { favorite: !item.favorite })
    replaceResource(updated)
    message.success(updated.favorite ? '已加入收藏' : '已取消收藏')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    busyId.value = null
  }
}

async function enterFullscreen(): Promise<void> {
  const layer = presentationLayer.value
  if (!layer?.requestFullscreen) {
    return
  }
  try {
    await layer.requestFullscreen()
  } catch {
    // 浏览器拒绝全屏时保留覆盖整个窗口的演示层
  }
}

async function openPresentation(item: TeachingResource): Promise<void> {
  presenting.value = item
  await nextTick()
  void enterFullscreen()
}

async function useResource(item: TeachingResource): Promise<void> {
  if (busyId.value) {
    return
  }
  busyId.value = item.id
  void openPresentation(item)
  try {
    const updated = await useTeachingResource(item.id)
    replaceResource(updated)
    if (presenting.value?.id === updated.id) {
      presenting.value = updated
    }
    message.success('已记录一次课堂使用')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    busyId.value = null
  }
}

async function closePresentation(): Promise<void> {
  if (document.fullscreenElement) {
    try {
      await document.exitFullscreen()
    } catch {
      // 退出全屏失败时仍关闭演示层
    }
  }
  presenting.value = null
}

function handleKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape' && presenting.value) {
    void closePresentation()
  }
}

onMounted(() => {
  window.addEventListener('keydown', handleKeydown)
  void loadResources()
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleKeydown)
})
</script>

<template>
  <section class="cls-page resources-panel">
    <div class="cls-card cls-card-pad">
      <div class="cls-panel-head">
        <div>
          <h2>教学资源库</h2>
          <p>课件、学案、视频和链接默认保存在本机，可收藏、统计使用次数、被备课引用并一键课堂演示。</p>
        </div>
        <button type="button" class="cls-btn primary new-resource-btn" @click="openCreate">
          <AppIcon name="plus" :size="16" />
          新建资源
        </button>
      </div>

      <div class="cls-toolbar">
        <div class="cls-toolbar-group resource-filters">
          <label class="filter-field">
            <span>类型</span>
            <select
              v-model="filterType"
              class="cls-select small resource-filter-type"
              @change="loadResources"
            >
              <option value="">全部类型</option>
              <option v-for="item in RESOURCE_TYPE_OPTIONS" :key="item.value" :value="item.value">
                {{ item.label }}
              </option>
            </select>
          </label>
          <form class="cls-toolbar-group resource-search-form" @submit.prevent="loadResources">
            <input
              v-model="search"
              class="cls-input small resource-search-input"
              type="search"
              placeholder="搜索标题、描述、标签或正文"
            />
            <button type="submit" class="cls-btn small resource-search-btn">搜索</button>
          </form>
        </div>
        <span class="toolbar-hint">共 {{ resources.length }} 个资源</span>
      </div>

      <p v-if="loadError" class="cls-error" role="alert">
        <span>{{ loadError }}</span>
        <button type="button" class="cls-btn ghost small" @click="loadResources">重试</button>
      </p>

      <div v-if="loading && !resources.length" class="cls-loading">正在加载教学资源…</div>

      <div v-else-if="resources.length" class="resource-grid">
        <article
          v-for="item in resources"
          :key="item.id"
          class="resource-card"
          :class="{ favorite: item.favorite }"
          :data-resource-title="item.title"
        >
          <header class="resource-card-head">
            <div class="resource-head-copy">
              <div class="resource-tags">
                <span class="cls-tag primary">{{ statusLabel(item) }}</span>
                <span v-if="item.subject_name" class="cls-tag">{{ item.subject_name }}</span>
                <span v-if="item.grade_name" class="cls-tag">{{ item.grade_name }}</span>
              </div>
              <h3 class="resource-title">{{ item.title }}</h3>
            </div>
            <button
              type="button"
              class="favorite-btn resource-favorite-btn"
              :class="{ active: item.favorite }"
              :disabled="busyId === item.id"
              :aria-pressed="item.favorite"
              @click="toggleFavorite(item)"
            >
              {{ item.favorite ? '已收藏' : '收藏' }}
            </button>
          </header>

          <p v-if="item.description" class="resource-desc">{{ item.description }}</p>
          <div v-if="item.tags.length" class="resource-keywords">
            <span v-for="tag in item.tags" :key="tag">#{{ tag }}</span>
          </div>

          <div class="resource-card-foot">
            <span class="resource-usage">
              使用 {{ item.use_count }} 次
              <template v-if="item.last_used_at"> · 最近 {{ formatDateTime(item.last_used_at) }}</template>
            </span>
            <div class="resource-actions">
              <button
                type="button"
                class="cls-btn small resource-edit-btn"
                @click="openEdit(item)"
              >
                编辑
              </button>
              <button
                type="button"
                class="cls-btn secondary small resource-use-btn"
                :disabled="busyId === item.id"
                @click="useResource(item)"
              >
                <AppIcon name="projector" :size="14" />
                课堂演示
              </button>
            </div>
          </div>
        </article>
      </div>

      <div v-else class="cls-empty">
        <strong>{{ hasActiveFilter ? '没有匹配的教学资源' : '还没有教学资源' }}</strong>
        <p>
          {{
            hasActiveFilter
              ? '换一个关键词或资源类型再试试。'
              : '新建课件、学案或链接后，可在备课时直接关联引用。'
          }}
        </p>
      </div>
    </div>

    <Teleport to="body">
      <div
        v-if="modalOpen"
        class="cls-modal-layer"
        role="dialog"
        aria-modal="true"
        aria-label="编辑教学资源"
      >
        <div class="cls-modal-backdrop" @click="closeModal"></div>
        <form class="cls-modal wide resource-modal" @submit.prevent="saveResource">
          <header class="cls-modal-head">
            <div>
              <h2>{{ editingId ? '编辑教学资源' : '新建教学资源' }}</h2>
              <p>记录本地文件位置、外部链接或课堂演示正文；不会自动上传到云端。</p>
            </div>
            <button type="button" class="cls-modal-close" aria-label="关闭" @click="closeModal">
              <AppIcon name="close" :size="17" />
            </button>
          </header>

          <div class="cls-modal-body">
            <div class="cls-form-grid">
              <label class="cls-field field-span-2">
                <span>资源标题</span>
                <input
                  v-model="form.title"
                  class="cls-input resource-title-input"
                  type="text"
                  maxlength="160"
                  placeholder="例如：函数单调性导入课件"
                />
              </label>
              <label class="cls-field">
                <span>资源类型</span>
                <select v-model="form.resource_type" class="cls-select resource-type-select">
                  <option v-for="item in RESOURCE_TYPE_OPTIONS" :key="item.value" :value="item.value">
                    {{ item.label }}
                  </option>
                </select>
              </label>
              <label class="cls-field">
                <span>学科</span>
                <input v-model="form.subject_name" class="cls-input resource-subject-input" type="text" maxlength="80" />
              </label>
              <label class="cls-field">
                <span>年级</span>
                <input v-model="form.grade_name" class="cls-input resource-grade-input" type="text" maxlength="40" placeholder="例如：高二" />
              </label>
              <label class="cls-field">
                <span>标签（逗号分隔）</span>
                <input
                  v-model="form.tags_text"
                  class="cls-input resource-tags-input"
                  type="text"
                  placeholder="例如：函数，单调性，公开课"
                />
              </label>
              <label class="cls-field">
                <span>外部链接</span>
                <input
                  v-model="form.external_url"
                  class="cls-input resource-url-input"
                  type="url"
                  maxlength="500"
                  placeholder="https://…"
                />
              </label>
              <label class="cls-field">
                <span>本地文件路径</span>
                <input
                  v-model="form.local_path"
                  class="cls-input resource-local-input"
                  type="text"
                  maxlength="500"
                  placeholder="例如：D:\教学资料\课件\函数单调性.pptx"
                />
              </label>
            </div>

            <label class="cls-field block-field">
              <span>简要说明</span>
              <textarea
                v-model="form.description"
                class="cls-textarea resource-desc-input"
                rows="2"
                placeholder="这个资源适合哪节课、怎么使用"
              ></textarea>
            </label>

            <label class="cls-field block-field">
              <span>演示正文</span>
              <textarea
                v-model="form.content"
                class="cls-textarea resource-content-input"
                rows="7"
                placeholder="课堂演示时会以大字号展示，可填写例题、要点、提问或活动安排"
              ></textarea>
            </label>

            <label class="favorite-check">
              <input v-model="form.favorite" type="checkbox" />
              <span>加入收藏，便于备课时优先看到</span>
            </label>
          </div>

          <footer class="cls-modal-foot">
            <button type="button" class="cls-btn ghost" :disabled="saving" @click="closeModal">取消</button>
            <button type="submit" class="cls-btn primary save-resource-btn" :disabled="saving">
              {{ saving ? '保存中…' : '保存资源' }}
            </button>
          </footer>
        </form>
      </div>
    </Teleport>

    <Teleport to="body">
      <div
        v-if="presenting"
        ref="presentationLayer"
        class="resource-presentation-layer"
        role="dialog"
        aria-modal="true"
        :aria-label="`课堂演示：${presenting.title}`"
      >
        <header class="presentation-top">
          <div class="presentation-heading">
            <span class="presentation-kicker">{{ statusLabel(presenting) }} · 课堂演示</span>
            <h2 class="presentation-title">{{ presenting.title }}</h2>
            <p>
              <template v-if="presenting.subject_name">{{ presenting.subject_name }}</template>
              <template v-if="presenting.grade_name"> · {{ presenting.grade_name }}</template>
              <template v-if="presenting.tags.length"> · {{ presenting.tags.join(' / ') }}</template>
            </p>
          </div>
          <div class="presentation-actions">
            <button
              type="button"
              class="presentation-fullscreen-btn"
              @click="enterFullscreen"
            >
              进入全屏
            </button>
            <button
              type="button"
              class="presentation-close-btn"
              @click="closePresentation"
            >
              退出演示
            </button>
          </div>
        </header>

        <main class="presentation-body">
          <p v-if="presenting.description" class="presentation-desc">{{ presenting.description }}</p>
          <div v-if="presenting.content" class="presentation-content">{{ presenting.content }}</div>
          <div v-else class="presentation-empty">
            <strong>这个资源还没有演示正文</strong>
            <p>可返回编辑，把例题、要点或课堂活动填入“演示正文”。</p>
          </div>
          <div v-if="presenting.external_url || presenting.local_path" class="presentation-resources">
            <a
              v-if="presenting.external_url"
              :href="presenting.external_url"
              target="_blank"
              rel="noopener noreferrer"
              class="presentation-link"
            >
              打开外部链接 →
            </a>
            <span v-if="presenting.local_path" class="presentation-path">
              本地文件：{{ presenting.local_path }}
            </span>
          </div>
        </main>
      </div>
    </Teleport>
  </section>
</template>

<style scoped>
.resources-panel {
  min-width: 0;
}

.toolbar-hint {
  color: var(--color-muted);
  font-size: 14px;
}

.filter-field {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--color-muted);
  font-size: 14px;
  font-weight: 600;
}

.filter-field .cls-select {
  width: 145px;
}

.resource-filters {
  flex: 1 1 420px;
}

.resource-search-input {
  width: min(320px, 45vw);
}

.resource-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 13px;
}

.resource-card {
  display: flex;
  flex-direction: column;
  min-width: 0;
  padding: 14px;
  border: 1px solid var(--color-line);
  border-radius: 15px;
  background: rgba(255, 253, 248, 0.82);
  box-shadow: 0 8px 22px rgba(23, 34, 31, 0.035);
}

.resource-card.favorite {
  border-color: #d9bd8e;
  background: linear-gradient(155deg, rgba(255, 253, 248, 0.96), rgba(247, 235, 214, 0.72));
}

.resource-card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 8px;
}

.resource-head-copy {
  min-width: 0;
}

.resource-tags {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 5px;
}

.resource-title {
  margin-top: 8px;
  font-size: 17px;
  line-height: 1.38;
}

.favorite-btn {
  min-height: 30px;
  padding: 3px 9px;
  border: 1px solid var(--color-line);
  border-radius: 9px;
  background: rgba(255, 253, 248, 0.76);
  color: var(--color-muted);
  font-size: 13px;
  font-weight: 600;
  white-space: nowrap;
  flex: none;
}

.favorite-btn.active {
  border-color: #d8b77f;
  background: #f7e9cd;
  color: #7c551f;
}

.resource-desc {
  display: -webkit-box;
  margin-top: 8px;
  overflow: hidden;
  color: var(--color-ink-2);
  font-size: 14px;
  line-height: 1.55;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.resource-keywords {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 8px;
  margin-top: 8px;
  color: var(--color-muted-2);
  font-size: 13px;
  line-height: 1.4;
}

.resource-card-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: auto;
  padding-top: 12px;
}

.resource-usage {
  min-width: 0;
  color: var(--color-muted-2);
  font-size: 13px;
  line-height: 1.4;
}

.resource-actions {
  display: flex;
  align-items: center;
  gap: 6px;
}

.field-span-2 {
  grid-column: span 2;
}

.block-field {
  margin-top: 12px;
}

.favorite-check {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  margin-top: 12px;
  color: var(--color-ink-2);
  font-size: 14.5px;
  cursor: pointer;
}

.favorite-check input {
  width: 17px;
  height: 17px;
  accent-color: var(--color-primary);
}

.resource-presentation-layer {
  position: fixed;
  inset: 0;
  z-index: 220;
  display: flex;
  flex-direction: column;
  min-width: 0;
  color: #f8f5ed;
  background:
    radial-gradient(circle at 82% 12%, rgba(190, 150, 86, 0.2), transparent 32%),
    linear-gradient(150deg, #17312c 0%, #1d3d36 48%, #152823 100%);
  overflow: hidden;
}

.presentation-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 18px;
  padding: 22px 28px 16px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.13);
  background: rgba(8, 22, 19, 0.24);
}

.presentation-heading {
  min-width: 0;
}

.presentation-kicker {
  color: #e1bc7b;
  font-size: 14px;
  font-weight: 700;
  letter-spacing: 0.12em;
}

.presentation-title {
  margin-top: 5px;
  font-family: var(--font-display);
  font-size: clamp(26px, 3.2vw, 46px);
  line-height: 1.2;
}

.presentation-heading p {
  margin-top: 7px;
  color: rgba(248, 245, 237, 0.7);
  font-size: 15px;
  line-height: 1.5;
}

.presentation-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: none;
}

.presentation-actions button {
  min-height: 40px;
  padding: 7px 14px;
  border: 1px solid rgba(255, 255, 255, 0.24);
  border-radius: 10px;
  background: rgba(255, 255, 255, 0.08);
  color: #fff;
  font-size: 14.5px;
  font-weight: 600;
  white-space: nowrap;
}

.presentation-actions button:hover {
  background: rgba(255, 255, 255, 0.16);
}

.presentation-close-btn {
  border-color: rgba(255, 205, 169, 0.42) !important;
  background: rgba(146, 62, 48, 0.34) !important;
}

.presentation-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: clamp(26px, 4vw, 58px);
}

.presentation-desc {
  max-width: 1100px;
  margin-bottom: 20px;
  color: rgba(248, 245, 237, 0.78);
  font-size: clamp(17px, 1.6vw, 22px);
  line-height: 1.65;
}

.presentation-content {
  max-width: 1180px;
  color: #fffdf7;
  font-size: clamp(21px, 2.5vw, 38px);
  font-weight: 500;
  line-height: 1.75;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.presentation-empty {
  max-width: 720px;
  padding: 26px;
  border: 1px dashed rgba(255, 255, 255, 0.3);
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.05);
}

.presentation-empty strong {
  font-size: 23px;
}

.presentation-empty p {
  margin-top: 7px;
  color: rgba(248, 245, 237, 0.7);
  font-size: 16px;
  line-height: 1.6;
}

.presentation-resources {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-top: 28px;
}

.presentation-link {
  width: fit-content;
  color: #f3cc89;
  font-size: 18px;
  font-weight: 700;
  text-decoration: underline;
  text-underline-offset: 4px;
}

.presentation-path {
  color: rgba(248, 245, 237, 0.62);
  font-size: 14px;
  line-height: 1.5;
  overflow-wrap: anywhere;
}

@media (max-width: 720px) {
  .field-span-2 {
    grid-column: auto;
  }
  .presentation-top {
    flex-direction: column;
    padding: 18px 16px 14px;
  }
  .presentation-body {
    padding: 22px 16px;
  }
  .resource-search-input {
    width: 100%;
  }
}
</style>
