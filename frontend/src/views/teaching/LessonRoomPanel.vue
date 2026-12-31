<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'

import AppIcon from '../../components/AppIcon.vue'
import {
  fetchCurriculumMeta,
  fetchLessonRoom,
  fetchNodes,
  fetchVolumes,
  type CurriculumMeta,
  type ExternalResourceLink,
  type LessonRoom,
  type TextbookNode,
  type TextbookVolume,
} from '../../api/curriculum'
import CurriculumManagerModal from './CurriculumManagerModal.vue'
import { errorMessage, type TeachingWorkKey } from './teaching-utils'

const emit = defineEmits<{
  (event: 'select', key: TeachingWorkKey): void
}>()

const meta = ref<CurriculumMeta | null>(null)
const subjectName = ref('')
const volumeId = ref('')
const nodeId = ref('')
const volumes = ref<TextbookVolume[]>([])
const nodes = ref<TextbookNode[]>([])
const room = ref<LessonRoom | null>(null)
const loading = ref(true)
const roomLoading = ref(false)
const error = ref('')

const managerOpen = ref(false)
const managerInitialTab = ref<'import' | 'volume' | 'node' | 'standard' | 'link'>('import')

const online = ref(typeof navigator === 'undefined' ? true : navigator.onLine)
const copied = ref(false)
let copyTimer: number | undefined

const nodeOptions = computed(() => flattenNodes(nodes.value))

const nodeKeywords = computed(() => {
  const raw = room.value?.node?.keywords ?? ''
  const seen = new Set<string>()
  const result: string[] = []
  for (const part of raw.split(/[,，、;；/\s]+/)) {
    const token = part.trim()
    if (token && !seen.has(token)) {
      seen.add(token)
      result.push(token)
    }
  }
  return result
})

const hasSubjects = computed(() => (meta.value?.subjects.length ?? 0) > 0)

function flattenNodes(items: TextbookNode[]): { id: string; label: string }[] {
  const byParent = new Map<string | null, TextbookNode[]>()
  for (const item of items) {
    const key = item.parent_id ?? null
    const bucket = byParent.get(key) ?? []
    bucket.push(item)
    byParent.set(key, bucket)
  }
  const result: { id: string; label: string }[] = []
  const visited = new Set<string>()
  const walk = (parentId: string | null, depth: number) => {
    for (const item of byParent.get(parentId) ?? []) {
      if (visited.has(item.id)) {
        continue
      }
      visited.add(item.id)
      result.push({
        id: item.id,
        label: `${'　'.repeat(depth)}${item.code ? `${item.code} ` : ''}${item.title}`,
      })
      walk(item.id, depth + 1)
    }
  }
  walk(null, 0)
  for (const item of items) {
    if (!visited.has(item.id)) {
      result.push({ id: item.id, label: `${item.code ? `${item.code} ` : ''}${item.title}` })
    }
  }
  return result
}

function providerLabel(value: string): string {
  switch (value) {
    case 'smartedu':
      return '智慧教育平台'
    case 'ima':
      return 'IMA 知识库'
    case 'geogebra':
      return 'GeoGebra'
    case 'netboard':
      return '网络画板'
    case 'bilibili':
      return 'B 站'
    default:
      return '自定义'
  }
}

function scopeLabel(value: string): string {
  if (value === 'node') {
    return '本课直达'
  }
  if (value === 'volume') {
    return '本册直达'
  }
  return '学科通用'
}

function resourceTypeLabel(value: string): string {
  switch (value) {
    case 'courseware':
      return '课件'
    case 'worksheet':
      return '学案'
    case 'link':
      return '链接'
    case 'video':
      return '视频'
    default:
      return '其他'
  }
}

function planStatusLabel(value: string): string {
  if (value === 'ready') {
    return '已就绪'
  }
  if (value === 'archived') {
    return '已归档'
  }
  return '草稿'
}

async function loadRoom(): Promise<void> {
  if (!subjectName.value) {
    room.value = null
    return
  }
  roomLoading.value = true
  error.value = ''
  try {
    room.value = await fetchLessonRoom({
      subject_name: subjectName.value,
      volume_id: volumeId.value || undefined,
      node_id: nodeId.value || undefined,
    })
  } catch (err) {
    error.value = errorMessage(err)
    room.value = null
  } finally {
    roomLoading.value = false
  }
}

async function loadNodes(preserveSelection = false): Promise<void> {
  if (!volumeId.value) {
    nodes.value = []
    nodeId.value = ''
    await loadRoom()
    return
  }
  try {
    nodes.value = await fetchNodes(volumeId.value)
  } catch (err) {
    nodes.value = []
    error.value = errorMessage(err)
  }
  if (!preserveSelection || !nodes.value.some((item) => item.id === nodeId.value)) {
    const preferred =
      nodes.value.find((item) => item.node_type === 'lesson') ??
      nodes.value.find((item) => item.node_type === 'section') ??
      nodes.value[0]
    nodeId.value = preferred?.id ?? ''
  }
  await loadRoom()
}

async function loadSubject(preserveSelection = false): Promise<void> {
  if (!subjectName.value) {
    volumes.value = []
    nodes.value = []
    room.value = null
    return
  }
  try {
    volumes.value = await fetchVolumes(subjectName.value)
  } catch (err) {
    volumes.value = []
    error.value = errorMessage(err)
    return
  }
  if (!preserveSelection || !volumes.value.some((item) => item.id === volumeId.value)) {
    volumeId.value = volumes.value[0]?.id ?? ''
    nodeId.value = ''
  }
  await loadNodes(preserveSelection)
}

async function loadAll(preserveSelection = false): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    const data = await fetchCurriculumMeta()
    meta.value = data
    if (!data.subjects.length) {
      subjectName.value = ''
      volumeId.value = ''
      nodeId.value = ''
      volumes.value = []
      nodes.value = []
      room.value = null
      return
    }
    const subjects = data.subjects.map((item) => item.subject_name)
    if (
      !preserveSelection ||
      !subjectName.value ||
      !subjects.includes(subjectName.value)
    ) {
      subjectName.value = subjects[0] ?? ''
    }
    await loadSubject(preserveSelection)
  } catch (err) {
    error.value = errorMessage(err)
  } finally {
    loading.value = false
  }
}

function onSubjectChange(): void {
  volumeId.value = ''
  nodeId.value = ''
  void loadSubject(false)
}

function onVolumeChange(): void {
  nodeId.value = ''
  void loadNodes(false)
}

function onNodeChange(): void {
  void loadRoom()
}

function openManager(tab: 'import' | 'volume' | 'node' | 'standard' | 'link' = 'import'): void {
  managerInitialTab.value = tab
  managerOpen.value = true
}

async function onManagerChanged(): Promise<void> {
  await loadAll(true)
}

async function copySearch(): Promise<void> {
  const parts = [room.value?.node?.title ?? '', ...(room.value?.search_keywords ?? [])]
  const text = Array.from(new Set(parts.filter(Boolean))).join(' ')
  if (!text) {
    return
  }
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text)
    } else {
      throw new Error('clipboard unavailable')
    }
  } catch {
    const textarea = document.createElement('textarea')
    textarea.value = text
    textarea.style.position = 'fixed'
    textarea.style.opacity = '0'
    document.body.appendChild(textarea)
    textarea.select()
    try {
      document.execCommand('copy')
    } catch {
      // 忽略复制失败
    }
    document.body.removeChild(textarea)
  }
  copied.value = true
  if (copyTimer !== undefined) {
    window.clearTimeout(copyTimer)
  }
  copyTimer = window.setTimeout(() => {
    copied.value = false
    copyTimer = undefined
  }, 2000)
}

function openLink(link: ExternalResourceLink): void {
  if (!online.value) {
    void copySearch()
    return
  }
  window.open(link.url, '_blank', 'noopener,noreferrer')
}

function handleOnline(): void {
  online.value = true
}

function handleOffline(): void {
  online.value = false
}

onMounted(() => {
  window.addEventListener('online', handleOnline)
  window.addEventListener('offline', handleOffline)
  void loadAll(false)
})

onBeforeUnmount(() => {
  window.removeEventListener('online', handleOnline)
  window.removeEventListener('offline', handleOffline)
  if (copyTimer !== undefined) {
    window.clearTimeout(copyTimer)
  }
})
</script>

<template>
  <section class="lesson-room">
    <div v-if="loading" class="cls-loading">正在加载教学底座…</div>

    <template v-else>
      <div v-if="hasSubjects" class="room-toolbar cls-card">
        <label class="cls-field room-field">
          <span>学科</span>
          <select v-model="subjectName" class="cls-select" @change="onSubjectChange">
            <option v-for="item in meta?.subjects ?? []" :key="item.subject_name" :value="item.subject_name">
              {{ item.subject_name }}（{{ item.volume_count }} 册）
            </option>
          </select>
        </label>
        <label class="cls-field room-field">
          <span>教材册</span>
          <select
            v-model="volumeId"
            class="cls-select"
            :disabled="!volumes.length"
            @change="onVolumeChange"
          >
            <option value="">不选册（浏览学科）</option>
            <option v-for="item in volumes" :key="item.id" :value="item.id">
              {{ item.name }}{{ item.edition ? ` · ${item.edition}` : '' }}
            </option>
          </select>
        </label>
        <label class="cls-field room-field grow">
          <span>课时节点</span>
          <select
            v-model="nodeId"
            class="cls-select"
            :disabled="!volumeId"
            @change="onNodeChange"
          >
            <option value="">不选节点（浏览整册）</option>
            <option v-for="item in nodeOptions" :key="item.id" :value="item.id">
              {{ item.label }}
            </option>
          </select>
        </label>
        <div class="room-toolbar-actions">
          <button type="button" class="cls-btn ghost small" @click="loadAll(true)">刷新</button>
          <button type="button" class="cls-btn secondary small" @click="openManager('import')">
            导入 / 自建
          </button>
        </div>
      </div>

      <div v-if="error" class="cls-error room-error">{{ error }}</div>

      <!-- 空状态：还没有任何教学底座 -->
      <div v-if="!hasSubjects" class="cls-card room-empty">
        <p class="empty-eyebrow">CURRICULUM FOUNDATION · 教学底座</p>
        <h2>先建一份属于你的教材目录</h2>
        <p class="empty-desc">
          按学科建册、章节节点与课标条目，再添上外部资源直达链接。语文、物理、英语……任何学科都不需要改代码；
          也可以直接粘贴 JSON 一次导入。
        </p>
        <div class="empty-actions">
          <button type="button" class="cls-btn primary" @click="openManager('import')">
            导入 JSON
          </button>
          <button type="button" class="cls-btn secondary" @click="openManager('volume')">
            手工新建教材册
          </button>
        </div>
        <ul class="empty-points">
          <li><strong>课时作战室</strong>：选学科 → 册 → 课时，一屏看全课标、资源、教案与作业考试概况。</li>
          <li><strong>外部资源直达</strong>：智慧教育平台、IMA、GeoGebra、网络画板等按学科 / 册 / 课时匹配。</li>
          <li><strong>离线兜底</strong>：外部链接只存入口，断网时仍可用本地资源、教案与检索词。</li>
          <li><strong>自建与导入</strong>：不预置第三方版权内容，全部由教师自己补充或授权导入。</li>
        </ul>
      </div>

      <!-- 课时作战室主体 -->
      <template v-else-if="subjectName">
        <div v-if="room || roomLoading" class="room-path">
          <span class="path-label">当前范围</span>
          <template v-if="room?.path.length">
            <template v-for="(item, index) in room.path" :key="item.id">
              <span v-if="index > 0" class="path-sep">/</span>
              <span class="path-item">{{ item.title }}</span>
            </template>
          </template>
          <span v-else class="path-item">
            {{ room?.volume?.name ?? subjectName }}{{ room?.volume ? '（整册）' : '（学科）' }}
          </span>
          <span v-if="room?.volume" class="path-volume">
            {{ room.volume.subject_name }} · {{ room.volume.edition || '未填版本' }} ·
            {{ room.volume.name }}
          </span>
        </div>

        <div v-if="roomLoading" class="cls-loading">正在整理课时资源…</div>

        <div v-else-if="room" class="room-grid">
          <!-- 课标与教材 -->
          <article class="cls-card room-card">
            <header class="room-card-head">
              <div>
                <p class="card-eyebrow">课标与教材</p>
                <h2>{{ room.node?.title ?? room.volume?.name ?? room.subject_name }}</h2>
              </div>
              <span class="cls-chip primary">课标 {{ room.standard_count }}</span>
            </header>

            <p v-if="room.node?.note || room.volume?.note" class="room-note">
              {{ room.node?.note || room.volume?.note }}
            </p>

            <div v-if="nodeKeywords.length" class="room-tags">
              <span v-for="keyword in nodeKeywords" :key="keyword" class="room-tag">
                {{ keyword }}
              </span>
            </div>

            <div v-if="room.standards.length" class="standard-list">
              <div v-for="item in room.standards" :key="item.id" class="standard-item">
                <p class="standard-title">
                  <strong v-if="item.code">{{ item.code }}</strong>
                  <span>{{ item.title }}</span>
                  <em v-if="item.level">{{ item.level }}</em>
                </p>
                <p v-if="item.content" class="standard-content">{{ item.content }}</p>
              </div>
            </div>
            <p v-else class="room-empty-hint">
              {{
                room.node
                  ? '本课还没有关联到课标条目。可在「导入 / 自建 → 课标节点」补充，并在课时节点填写「关联课标编号」。'
                  : '在教材册里选择具体课时节点后，会按节点关联课标条目。'
              }}
            </p>

            <div v-if="room.node" class="topic-meta">
              <span>节点编码：{{ room.node.code }}</span>
              <span>{{ room.node.node_type === 'lesson' ? '课时' : room.node.node_type === 'section' ? '节' : room.node.node_type === 'chapter' ? '章' : '单元' }}</span>
              <span v-if="room.node.standard_code">关联课标：{{ room.node.standard_code }}</span>
            </div>
          </article>

          <!-- 资源与工具 -->
          <article class="cls-card room-card">
            <header class="room-card-head">
              <div>
                <p class="card-eyebrow">资源与工具</p>
                <h2>外部直达与本地资源</h2>
              </div>
              <span class="cls-chip">{{ room.links.length }} 个直达</span>
            </header>

            <div v-if="!online" class="offline-bar">
              <span>当前离线：外部链接可能打不开，可复制检索词到浏览器检索。</span>
              <button type="button" class="cls-btn ghost small" @click="copySearch">
                {{ copied ? '已复制' : '复制检索词' }}
              </button>
            </div>

            <div v-if="room.links.length" class="link-list">
              <div v-for="link in room.links" :key="link.id" class="link-item">
                <div class="link-main">
                  <span class="provider-tag">{{ providerLabel(link.provider) }}</span>
                  <span class="link-title">{{ link.title }}</span>
                  <span class="link-scope">{{ scopeLabel(link.scope) }}</span>
                </div>
                <div class="link-foot">
                  <span class="link-hint">{{ link.offline_hint || '离线时请使用本地资源' }}</span>
                  <button
                    type="button"
                    class="cls-btn ghost small"
                    :disabled="!online"
                    :title="online ? '在新标签页打开' : '当前离线，点击复制检索词'"
                    @click="openLink(link)"
                  >
                    {{ online ? '打开 ↗' : '复制检索词' }}
                  </button>
                </div>
              </div>
            </div>
            <p v-else class="room-empty-hint">
              还没有匹配的外部资源链接。可在「导入 / 自建 → 外部链接」添加学科 / 册 / 课时级直达入口。
            </p>

            <div class="resource-section">
              <div class="section-head">
                <h3>本地资源</h3>
                <span>{{ room.resource_count }} 个匹配 / 学科共 {{ room.subject_resource_count }} 个</span>
              </div>
              <div v-if="room.resources.length" class="resource-list">
                <div v-for="item in room.resources" :key="item.id" class="resource-item">
                  <span class="resource-type">{{ resourceTypeLabel(item.resource_type) }}</span>
                  <span class="resource-title">{{ item.title }}</span>
                  <span v-if="item.favorite" class="resource-fav" title="已收藏">★</span>
                </div>
              </div>
              <p v-else class="room-empty-hint">
                学科资源里还没有与「{{ room.node?.title ?? subjectName }}」匹配的条目；匹配依据是标题、简介、标签与正文关键词。
              </p>
            </div>

            <details v-if="room.search_keywords.length" class="offline-detail">
              <summary>离线检索词（复制到浏览器或本地资源库）</summary>
              <p>{{ room.search_keywords.join(' · ') }}</p>
            </details>
          </article>

          <!-- 教学闭环 -->
          <article class="cls-card room-card">
            <header class="room-card-head">
              <div>
                <p class="card-eyebrow">教学闭环</p>
                <h2>教案、作业与考试</h2>
              </div>
              <span class="cls-chip accent">学科累计</span>
            </header>

            <div class="loop-stats">
              <div class="loop-stat">
                <strong>{{ room.subject_lesson_plan_count }}</strong>
                <span>教案</span>
              </div>
              <div class="loop-stat">
                <strong>{{ room.assignment_count }}</strong>
                <span>作业</span>
              </div>
              <div class="loop-stat">
                <strong>{{ room.exam_count }}</strong>
                <span>考试</span>
              </div>
            </div>

            <div class="plan-section">
              <div class="section-head">
                <h3>本课相关教案</h3>
                <span>{{ room.lesson_plan_count }} 份匹配</span>
              </div>
              <div v-if="room.lesson_plans.length" class="plan-list">
                <div v-for="plan in room.lesson_plans" :key="plan.id" class="plan-item">
                  <span class="plan-title">{{ plan.title }}</span>
                  <span class="plan-status">{{ planStatusLabel(plan.status) }}</span>
                </div>
              </div>
              <p v-else class="room-empty-hint">
                还没有匹配本课的教案。后续教案工坊会按「{{ room.node?.title ?? subjectName }}」自动汇总课标、资源与作业概要。
              </p>
            </div>

            <div class="loop-actions">
              <button
                type="button"
                class="cls-btn primary small"
                @click="emit('select', 'lesson-prep')"
              >
                去备课
              </button>
              <button
                type="button"
                class="cls-btn secondary small"
                @click="emit('select', 'assignments')"
              >
                布置作业
              </button>
              <button
                type="button"
                class="cls-btn ghost small"
                @click="emit('select', 'exams')"
              >
                组卷 / 考试
              </button>
            </div>
            <p class="loop-hint">
              当前可直接进入现有备课、作业与考试页面；结构化教案组装与教学设计库将在后续切片接入本课时数据。
            </p>
          </article>
        </div>

        <div v-if="room && room.volume" class="room-footnote">
          <AppIcon name="knowledge" :size="16" />
          <span>
            教学底座与外部链接只保存在本机；可选共享到学校服务器属于后续版本能力。当前已启用 {{ meta?.total_volumes ?? 0 }} 册、{{
              meta?.total_nodes ?? 0
            }} 个节点、{{ meta?.total_standards ?? 0 }} 条课标、{{ meta?.total_links ?? 0 }} 个外部链接。
          </span>
        </div>
      </template>
    </template>

    <CurriculumManagerModal
      v-model:open="managerOpen"
      :initial-tab="managerInitialTab"
      :subject-name="subjectName"
      :volume-id="volumeId"
      @changed="onManagerChanged"
    />
  </section>
</template>

<style scoped>
.lesson-room {
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-width: 0;
}

.room-toolbar {
  display: flex;
  align-items: flex-end;
  flex-wrap: wrap;
  gap: 12px 14px;
  padding: 14px 16px;
}

.room-field {
  width: 190px;
}

.room-field.grow {
  flex: 1 1 240px;
  width: auto;
  min-width: 220px;
}

.room-toolbar-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  padding-bottom: 2px;
}

.room-error {
  margin: 0;
}

.room-empty {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 10px;
  padding: 26px 28px;
  background: linear-gradient(145deg, rgba(255, 253, 248, 0.97), rgba(233, 242, 237, 0.9));
}

.empty-eyebrow {
  color: var(--color-accent);
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 0.1em;
}

.room-empty h2 {
  font-family: var(--font-display);
  font-size: 26px;
  line-height: 1.3;
}

.empty-desc {
  max-width: 760px;
  color: var(--color-ink-2);
  font-size: 15.5px;
  line-height: 1.65;
}

.empty-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 9px;
  margin-top: 2px;
}

.empty-points {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
  gap: 8px 18px;
  margin: 4px 0 0;
  padding-left: 18px;
  color: var(--color-ink-2);
  font-size: 14.5px;
  line-height: 1.6;
}

.empty-points strong {
  color: var(--color-ink);
}

.room-path {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 5px 8px;
  padding: 0 4px;
}

.path-label {
  color: var(--color-muted);
  font-size: 13.5px;
  letter-spacing: 0.04em;
}

.path-item {
  color: var(--color-ink);
  font-size: 16px;
  font-weight: 600;
}

.path-sep {
  color: var(--color-muted);
}

.path-volume {
  margin-left: 6px;
  color: var(--color-muted);
  font-size: 14px;
}

.room-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
  gap: 14px;
  align-items: start;
}

.room-card {
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-width: 0;
  padding: 16px 18px;
  background: rgba(255, 253, 248, 0.94);
}

.room-card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.card-eyebrow {
  color: var(--color-accent);
  font-size: 12.5px;
  font-weight: 700;
  letter-spacing: 0.08em;
}

.room-card-head h2 {
  margin-top: 2px;
  font-family: var(--font-display);
  font-size: 19px;
  line-height: 1.35;
  overflow-wrap: anywhere;
}

.room-note {
  color: var(--color-ink-2);
  font-size: 14.5px;
  line-height: 1.6;
}

.room-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.room-tag {
  padding: 2px 10px;
  border-radius: 999px;
  background: rgba(74, 112, 98, 0.1);
  color: var(--color-accent);
  font-size: 13.5px;
  font-weight: 600;
}

.standard-list,
.plan-list,
.resource-list,
.link-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.standard-item {
  padding: 10px 12px;
  border: 1px solid var(--color-line-soft);
  border-radius: 12px;
  background: rgba(244, 248, 245, 0.75);
}

.standard-title {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 6px;
  color: var(--color-ink);
  font-size: 15px;
  font-weight: 600;
  line-height: 1.45;
}

.standard-title strong {
  color: var(--color-accent);
  font-size: 13.5px;
}

.standard-title em {
  padding: 1px 7px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.75);
  color: var(--color-muted);
  font-size: 12.5px;
  font-style: normal;
  font-weight: 500;
}

.standard-content {
  margin-top: 4px;
  color: var(--color-ink-2);
  font-size: 14.5px;
  line-height: 1.6;
  white-space: pre-wrap;
}

.topic-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 12px;
  margin-top: auto;
  color: var(--color-muted);
  font-size: 13.5px;
}

.offline-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 8px 10px;
  border: 1px solid rgba(196, 140, 62, 0.3);
  border-radius: 10px;
  background: rgba(255, 244, 222, 0.8);
  color: #8a5a16;
  font-size: 13.5px;
  line-height: 1.5;
}

.link-item {
  display: flex;
  flex-direction: column;
  gap: 5px;
  padding: 10px 12px;
  border: 1px solid var(--color-line-soft);
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.72);
}

.link-main {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}

.provider-tag {
  padding: 1px 8px;
  border-radius: 999px;
  background: rgba(74, 112, 98, 0.14);
  color: var(--color-accent);
  font-size: 12.5px;
  font-weight: 700;
}

.link-title {
  color: var(--color-ink);
  font-size: 15px;
  font-weight: 600;
  overflow-wrap: anywhere;
}

.link-scope {
  color: var(--color-muted);
  font-size: 12.5px;
}

.link-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.link-hint {
  color: var(--color-muted);
  font-size: 13px;
  line-height: 1.5;
}

.resource-section,
.plan-section {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding-top: 10px;
  border-top: 1px dashed var(--color-line-soft);
}

.section-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 4px 10px;
}

.section-head h3 {
  font-size: 15.5px;
}

.section-head span {
  color: var(--color-muted);
  font-size: 13px;
}

.resource-item,
.plan-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 10px;
  border: 1px solid var(--color-line-soft);
  border-radius: 10px;
  background: rgba(255, 255, 255, 0.66);
}

.resource-type,
.plan-status {
  flex: none;
  padding: 1px 7px;
  border-radius: 999px;
  background: rgba(74, 112, 98, 0.1);
  color: var(--color-accent);
  font-size: 12.5px;
  font-weight: 600;
}

.resource-title,
.plan-title {
  flex: 1;
  min-width: 0;
  color: var(--color-ink);
  font-size: 14.5px;
  line-height: 1.45;
  overflow-wrap: anywhere;
}

.resource-fav {
  color: #c48c3e;
  font-size: 14px;
}

.offline-detail {
  padding-top: 8px;
  border-top: 1px dashed var(--color-line-soft);
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.55;
}

.offline-detail summary {
  cursor: pointer;
  font-weight: 600;
}

.offline-detail p {
  margin-top: 5px;
  overflow-wrap: anywhere;
}

.loop-stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}

.loop-stat {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  padding: 10px 6px;
  border: 1px solid var(--color-line-soft);
  border-radius: 12px;
  background: rgba(244, 248, 245, 0.72);
}

.loop-stat strong {
  color: var(--color-ink);
  font-family: var(--font-display);
  font-size: 23px;
  line-height: 1.2;
}

.loop-stat span {
  color: var(--color-muted);
  font-size: 13.5px;
}

.loop-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.loop-hint {
  color: var(--color-muted);
  font-size: 13px;
  line-height: 1.55;
}

.room-empty-hint {
  color: var(--color-muted);
  font-size: 14px;
  line-height: 1.6;
}

.room-footnote {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  padding: 2px 4px 4px;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.55;
}

@media (max-width: 720px) {
  .room-field,
  .room-field.grow {
    width: 100%;
    min-width: 0;
  }
}
</style>
