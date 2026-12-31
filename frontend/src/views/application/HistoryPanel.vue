<script setup lang="ts">
import { onBeforeUnmount, ref } from 'vue'
import { useMessage } from 'naive-ui'

import AppIcon from '../../components/AppIcon.vue'
import {
  createApplicationSnapshot,
  deleteApplicationProject,
  duplicateApplicationProject,
  restoreApplicationSnapshot,
  updateApplicationProject,
  type ApplicationOverview,
  type ApplicationProject,
  type ApplicationProjectDetail,
  type ApplicationSnapshot,
} from '../../api/application'
import {
  SNAPSHOT_TRIGGER_LABELS,
  completenessText,
  cutoffHint,
  errorMessage,
  formatDateTime,
} from './application-utils'

const props = defineProps<{
  detail: ApplicationProjectDetail | null
  overview: ApplicationOverview | null
  projects: ApplicationProject[]
  selectedProjectId: string
}>()

const emit = defineEmits<{
  (event: 'changed'): void
  (event: 'select-project', id: string): void
  (event: 'created', detail: ApplicationProjectDetail): void
  (event: 'open-project', id: string): void
}>()

const message = useMessage()

const snapshotLabel = ref('')
const savingSnapshot = ref(false)
const pendingActionId = ref('')
let pendingTimer: number | undefined

const snapshots = () => props.detail?.snapshots ?? []

function clearPending(): void {
  pendingActionId.value = ''
  if (pendingTimer !== undefined) {
    window.clearTimeout(pendingTimer)
    pendingTimer = undefined
  }
}

function requestAction(key: string, action: () => Promise<void>): void {
  if (pendingActionId.value === key) {
    clearPending()
    void action()
    return
  }
  clearPending()
  pendingActionId.value = key
  pendingTimer = window.setTimeout(clearPending, 3500)
}

async function saveSnapshot(): Promise<void> {
  const data = props.detail
  if (!data || savingSnapshot.value) {
    return
  }
  savingSnapshot.value = true
  try {
    const snapshot = await createApplicationSnapshot(data.id, snapshotLabel.value.trim())
    snapshotLabel.value = ''
    message.success(`快照 v${snapshot.version} 已保存`)
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    savingSnapshot.value = false
  }
}

async function restore(snapshot: ApplicationSnapshot): Promise<void> {
  const data = props.detail
  if (!data) {
    return
  }
  try {
    await restoreApplicationSnapshot(data.id, snapshot.id)
    message.success(`已恢复到快照 v${snapshot.version}`)
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  }
}

async function duplicate(project: ApplicationProject): Promise<void> {
  try {
    const copy = await duplicateApplicationProject(project.id)
    message.success(`已复制为「${copy.name}」`)
    emit('created', copy)
  } catch (error) {
    message.error(errorMessage(error))
  }
}

async function toggleArchive(project: ApplicationProject): Promise<void> {
  const nextStatus = project.status === 'archived' ? 'draft' : 'archived'
  try {
    await updateApplicationProject(project.id, { status: nextStatus })
    message.success(nextStatus === 'archived' ? '项目已归档' : '项目已恢复为草稿')
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  }
}

async function remove(project: ApplicationProject): Promise<void> {
  try {
    await deleteApplicationProject(project.id)
    message.success('申报项目已删除')
    if (project.id === props.selectedProjectId) {
      emit('select-project', '')
    }
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  }
}

onBeforeUnmount(() => {
  clearPending()
})
</script>

<template>
  <section class="application-panel">
    <div class="application-block">
      <header class="application-block-head">
        <div>
          <h2>项目快照</h2>
          <p>
            每次导出会自动保存一份「导出快照」；同内容不会重复追加。恢复会覆盖当前板块、标准、材料与缺口。
          </p>
        </div>
        <form v-if="detail" class="application-inline-form" @submit.prevent="saveSnapshot">
          <input
            v-model="snapshotLabel"
            class="cls-input"
            type="text"
            maxlength="120"
            placeholder="快照名称（可选），例如：提交前定稿"
          />
          <button type="submit" class="cls-btn small primary" :disabled="savingSnapshot">
            {{ savingSnapshot ? '保存中…' : '保存快照' }}
          </button>
        </form>
      </header>

      <div v-if="!detail" class="cls-empty application-empty">
        <strong>先选择或创建一个申报项目</strong>
        <p>选定项目后，这里会显示它的历史快照与版本记录。</p>
      </div>

      <div v-else-if="snapshots().length === 0" class="cls-empty application-empty">
        <strong>还没有快照</strong>
        <p>点击「保存快照」手动留痕，或直接导出一次，系统会自动保存导出时的状态。</p>
      </div>

      <div v-else class="application-snapshot-list">
        <article v-for="snapshot in snapshots()" :key="snapshot.id" class="application-snapshot-card">
          <div class="application-snapshot-main">
            <div class="application-tag-row">
              <span class="cls-tag primary">v{{ snapshot.version }}</span>
              <span class="cls-tag" :class="snapshot.trigger === 'export' ? 'accent' : 'muted'">
                {{ SNAPSHOT_TRIGGER_LABELS[snapshot.trigger] ?? snapshot.trigger_label }}
              </span>
            </div>
            <h3>{{ snapshot.label || `快照 v${snapshot.version}` }}</h3>
            <p class="application-snapshot-meta">
              完整度 {{ completenessText(snapshot.completeness_percent) }} · 标准
              {{ snapshot.criteria_count }} 条 · 材料 {{ snapshot.material_count }} 份 · 待处理缺口
              {{ snapshot.gap_count }} 条 · {{ formatDateTime(snapshot.created_at) }}
            </p>
          </div>
          <div class="application-snapshot-actions">
            <button
              type="button"
              class="cls-btn small"
              @click="requestAction(`restore:${snapshot.id}`, () => restore(snapshot))"
            >
              {{ pendingActionId === `restore:${snapshot.id}` ? '再点一次确认恢复' : '恢复此快照' }}
            </button>
          </div>
        </article>
      </div>
    </div>

    <div class="application-block">
      <header class="application-block-head">
        <div>
          <h2>全部申报项目（{{ projects.length }}）</h2>
          <p>复制可基于现有材料与标准快速新建一个；归档项目保留数据但不再计入当前统计。</p>
        </div>
      </header>

      <div v-if="projects.length === 0" class="cls-empty application-empty">
        <strong>还没有申报项目</strong>
        <p>在「当前项目」中新建第一个申报项目。</p>
      </div>

      <div v-else class="cls-table-wrap">
        <table class="cls-table application-project-table">
          <thead>
            <tr>
              <th>项目</th>
              <th>类型</th>
              <th>状态</th>
              <th>完整度</th>
              <th>缺口</th>
              <th>截止</th>
              <th>更新</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="project in projects"
              :key="project.id"
              :class="{ 'is-current': project.id === selectedProjectId }"
            >
              <td>
                <button
                  type="button"
                  class="application-link-btn"
                  @click="emit('open-project', project.id)"
                >
                  {{ project.name }}
                </button>
                <span v-if="project.id === selectedProjectId" class="cls-tag primary">当前</span>
              </td>
              <td>{{ project.project_type_label }}</td>
              <td>
                <span class="cls-tag" :class="project.status === 'archived' ? 'muted' : 'accent'">
                  {{ project.status_label }}
                </span>
              </td>
              <td>{{ completenessText(project.completeness_percent) }}</td>
              <td>{{ project.open_gap_count }}</td>
              <td>{{ cutoffHint(project.days_to_cutoff) }}</td>
              <td class="muted">{{ formatDateTime(project.updated_at) }}</td>
              <td>
                <div class="application-table-actions">
                  <button
                    type="button"
                    class="cls-btn small ghost"
                    @click="emit('open-project', project.id)"
                  >
                    打开
                  </button>
                  <button type="button" class="cls-btn small ghost" @click="duplicate(project)">
                    复制
                  </button>
                  <button type="button" class="cls-btn small ghost" @click="toggleArchive(project)">
                    {{ project.status === 'archived' ? '恢复' : '归档' }}
                  </button>
                  <button
                    type="button"
                    class="cls-btn small danger"
                    @click="requestAction(`delete:${project.id}`, () => remove(project))"
                  >
                    {{ pendingActionId === `delete:${project.id}` ? '确认删除？' : '删除' }}
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <p v-if="overview" class="application-muted-note application-overview-foot">
        <AppIcon name="clock" :size="14" />
        共 {{ overview.project_count }} 个项目（进行中 {{ overview.active_project_count }}，已归档
        {{ overview.archived_project_count }}），待处理缺口 {{ overview.open_gap_count }} 条，其中阻断
        {{ overview.blocking_gap_count }} 条。
      </p>
    </div>
  </section>
</template>
