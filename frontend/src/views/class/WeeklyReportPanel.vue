<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useMessage } from 'naive-ui'

import AppIcon from '../../components/AppIcon.vue'
import {
  exportWeeklyReport,
  fetchWeeklyReport,
  saveWeeklyReport,
  type WeeklyReport,
} from '../../api/classroom'
import { addDaysIso, errorMessage, formatDate, formatDateTime } from './class-utils'

const props = defineProps<{
  classId: string
}>()

const message = useMessage()
const report = ref<WeeklyReport | null>(null)
const loading = ref(true)
const loadError = ref('')
const saving = ref(false)
const exporting = ref(false)
const title = ref('')
const content = ref('')
const editorStatus = ref<'draft' | 'final'>('draft')
const dirty = ref(false)

const rangeLabel = computed(() =>
  report.value ? `${formatDate(report.value.week_start)}—${formatDate(report.value.week_end)}` : '',
)

const savedLabel = computed(() => {
  const saved = report.value?.saved
  if (!saved) {
    return '尚未保存'
  }
  return `${saved.status === 'final' ? '已定稿' : '草稿已保存'} · ${formatDateTime(saved.updated_at)}`
})

async function loadReport(targetWeek: string | null = null): Promise<void> {
  if (!props.classId) {
    return
  }
  loading.value = true
  loadError.value = ''
  try {
    const data = await fetchWeeklyReport(props.classId, targetWeek)
    report.value = data
    if (data.saved) {
      title.value = data.saved.title
      content.value = data.saved.content
      editorStatus.value = data.saved.status === 'final' ? 'final' : 'draft'
    } else {
      title.value = data.default_title
      content.value = data.default_content
      editorStatus.value = 'draft'
    }
    dirty.value = false
  } catch (error) {
    loadError.value = errorMessage(error)
  } finally {
    loading.value = false
  }
}

function shiftWeek(delta: number): void {
  if (!report.value || loading.value) {
    return
  }
  void loadReport(addDaysIso(report.value.week_start, delta * 7))
}

function goCurrentWeek(): void {
  if (loading.value) {
    return
  }
  void loadReport(null)
}

function resetToSummary(): void {
  if (!report.value) {
    return
  }
  title.value = report.value.default_title
  content.value = report.value.default_content
  editorStatus.value = 'draft'
  dirty.value = true
  message.info('已恢复为本周自动汇总内容，保存后才会覆盖原记录')
}

async function save(status: 'draft' | 'final'): Promise<void> {
  if (!report.value || saving.value) {
    return
  }
  const cleanedTitle = title.value.trim()
  if (!cleanedTitle) {
    message.info('请填写周报标题')
    return
  }
  saving.value = true
  try {
    const saved = await saveWeeklyReport({
      class_id: props.classId,
      week_start: report.value.week_start,
      title: cleanedTitle,
      content: content.value,
      status,
    })
    report.value = { ...report.value, saved }
    editorStatus.value = saved.status === 'final' ? 'final' : 'draft'
    dirty.value = false
    message.success(status === 'final' ? '已保存为定稿' : '周报草稿已保存')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    saving.value = false
  }
}

async function exportReport(): Promise<void> {
  if (!report.value || exporting.value) {
    return
  }
  exporting.value = true
  try {
    const filename = await exportWeeklyReport(props.classId, report.value.week_start)
    message.success(`已导出 ${filename}`)
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    exporting.value = false
  }
}

watch(
  () => props.classId,
  () => {
    void loadReport(null)
  },
  { immediate: true },
)
</script>

<template>
  <section class="cls-page weekly-panel">
    <div class="cls-card cls-card-pad">
      <div class="cls-panel-head">
        <div>
          <h2>班级周报</h2>
          <p>自动汇总本周真实课表、学生记录与家校沟通；没有数据时会明确提示，不编造。</p>
        </div>
        <div class="week-controls">
          <button
            type="button"
            class="week-arrow"
            aria-label="上一周"
            :disabled="!report || loading"
            @click="shiftWeek(-1)"
          >
            ‹
          </button>
          <div class="week-label">
            <strong>{{ report ? `第 ${report.week_number} 周` : '—' }}</strong>
            <span>{{ rangeLabel || '加载中' }}</span>
          </div>
          <button
            type="button"
            class="week-arrow"
            aria-label="下一周"
            :disabled="!report || loading"
            @click="shiftWeek(1)"
          >
            ›
          </button>
          <button
            v-if="report && !report.is_current_week"
            type="button"
            class="cls-btn ghost small"
            :disabled="loading"
            @click="goCurrentWeek"
          >
            回到本周
          </button>
        </div>
      </div>

      <p v-if="loadError" class="cls-error" role="alert">
        <span>{{ loadError }}</span>
        <button type="button" class="cls-btn ghost small" @click="loadReport(null)">重试</button>
      </p>

      <div v-if="loading && !report" class="cls-loading">正在汇总本周班级记录…</div>

      <template v-else-if="report">
        <div class="report-meta">
          <span class="cls-chip primary">班级 <strong>{{ report.class_name }}</strong></span>
          <span class="cls-chip">在册 <strong>{{ report.student_count }}</strong></span>
          <span class="cls-chip" :class="report.is_sufficient ? '' : 'accent'">
            汇总状态 <strong>{{ report.is_sufficient ? '有可汇总记录' : '记录不足' }}</strong>
          </span>
          <span class="cls-chip">{{ savedLabel }}</span>
          <span v-if="dirty" class="cls-chip danger">有未保存修改</span>
        </div>

        <p v-if="!report.is_sufficient" class="cls-notice">
          <span>
            本周记录不足。以下内容只基于已有真实数据生成，没有数据的栏目会明确显示“暂无”，不会补写虚构内容。
            {{ report.message }}
          </span>
        </p>

        <div class="report-layout">
          <div class="section-list">
            <article v-for="section in report.sections" :key="section.key" class="report-section">
              <header class="section-head">
                <div>
                  <h3>{{ section.title }}</h3>
                  <p>{{ section.summary }}</p>
                </div>
                <span class="cls-tag" :class="section.count ? 'primary' : 'muted'">
                  {{ section.count }} 条
                </span>
              </header>
              <ul v-if="section.items.length" class="section-items">
                <li v-for="(item, index) in section.items" :key="`${section.key}-${index}`">
                  {{ item }}
                </li>
              </ul>
              <p v-else class="section-empty">本周暂无此类记录。</p>
            </article>
          </div>

          <div class="editor-card">
            <div class="editor-head">
              <div>
                <h3>编辑周报</h3>
                <p>可基于自动汇总继续修改，保存草稿或定稿。</p>
              </div>
              <button type="button" class="cls-btn ghost small" :disabled="loading" @click="resetToSummary">
                恢复自动汇总
              </button>
            </div>
            <label class="cls-field">
              <span>标题</span>
              <input
                v-model="title"
                class="cls-input"
                type="text"
                maxlength="160"
                @input="dirty = true"
              />
            </label>
            <label class="cls-field content-field">
              <span>正文</span>
              <textarea
                v-model="content"
                class="cls-textarea report-textarea"
                rows="18"
                placeholder="本周班级情况…"
                @input="dirty = true"
              ></textarea>
            </label>
            <div class="editor-actions">
              <button
                type="button"
                class="cls-btn primary"
                :disabled="saving"
                @click="save('draft')"
              >
                {{ saving ? '保存中…' : '保存草稿' }}
              </button>
              <button
                type="button"
                class="cls-btn secondary"
                :disabled="saving"
                @click="save('final')"
              >
                保存为定稿
              </button>
              <button
                type="button"
                class="cls-btn ghost"
                :disabled="exporting"
                @click="exportReport"
              >
                <AppIcon name="download" :size="16" />
                {{ exporting ? '导出中…' : '导出 txt' }}
              </button>
            </div>
            <p class="editor-foot">
              当前编辑状态：{{ editorStatus === 'final' ? '定稿' : '草稿' }}。
              导出会优先使用已保存的周报，未保存时会使用当前自动汇总内容。
            </p>
          </div>
        </div>
      </template>
    </div>
  </section>
</template>

<style scoped>
.week-controls {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 7px;
}

.week-arrow {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  border: 1px solid var(--color-line);
  border-radius: 9px;
  background: rgba(255, 253, 248, 0.9);
  color: var(--color-ink-2);
  font-size: 22px;
  line-height: 1;
}

.week-arrow:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.week-label {
  min-width: 118px;
  text-align: center;
}

.week-label strong {
  display: block;
  font-size: 15.5px;
  line-height: 1.3;
}

.week-label span {
  display: block;
  color: var(--color-muted);
  font-size: 13px;
  line-height: 1.35;
  white-space: nowrap;
}

.report-meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 7px;
  margin-bottom: 12px;
}

.report-layout {
  display: grid;
  grid-template-columns: minmax(0, 1.05fr) minmax(360px, 0.95fr);
  gap: 15px;
  align-items: start;
}

.section-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-width: 0;
}

.report-section {
  padding: 13px 14px;
  border: 1px solid var(--color-line);
  border-radius: 13px;
  background: rgba(255, 253, 248, 0.76);
}

.section-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.section-head h3 {
  font-size: 16.5px;
  line-height: 1.35;
}

.section-head p {
  margin-top: 3px;
  color: var(--color-muted);
  font-size: 14px;
  line-height: 1.5;
}

.section-items {
  margin: 10px 0 0;
  padding-left: 19px;
  color: var(--color-ink-2);
  font-size: 14.5px;
  line-height: 1.65;
}

.section-items li + li {
  margin-top: 3px;
}

.section-empty {
  margin-top: 8px;
  padding-top: 8px;
  border-top: 1px solid var(--color-line-soft);
  color: var(--color-muted-2);
  font-size: 14px;
}

.editor-card {
  position: sticky;
  top: 82px;
  padding: 15px;
  border: 1px solid #dac5a2;
  border-radius: 15px;
  background: linear-gradient(160deg, rgba(255, 253, 248, 0.95), rgba(246, 236, 218, 0.75));
}

.editor-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 11px;
}

.editor-head h3 {
  font-size: 17px;
}

.editor-head p {
  margin-top: 2px;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.45;
}

.content-field {
  margin-top: 11px;
}

.report-textarea {
  min-height: 360px;
  font-size: 14.5px;
  line-height: 1.68;
}

.editor-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 12px;
}

.editor-foot {
  margin-top: 9px;
  color: var(--color-muted-2);
  font-size: 13px;
  line-height: 1.5;
}

@media (max-width: 1080px) {
  .report-layout {
    grid-template-columns: 1fr;
  }
  .editor-card {
    position: static;
  }
}
</style>
