<script setup lang="ts">
import { onBeforeUnmount, onMounted, reactive, ref } from 'vue'

import { ApiError } from '../api/client'
import {
  updateWellnessSettings,
  type WellnessSettings,
  type WellnessSettingsUpdate,
} from '../api/today'
import AppIcon from './AppIcon.vue'

const props = defineProps<{
  settings: WellnessSettings
}>()

const emit = defineEmits<{
  (event: 'close'): void
  (event: 'saved', settings: WellnessSettings): void
}>()

const form = reactive({
  work_start: props.settings.work_start,
  work_end: props.settings.work_end,
  sedentary_minutes: props.settings.sedentary_minutes,
  water_minutes: props.settings.water_minutes,
  max_water_per_day: props.settings.max_water_per_day,
  late_night_time: props.settings.late_night_time,
  late_night_hard_time: props.settings.late_night_hard_time,
  weekend_mode: props.settings.weekend_mode,
  sound_enabled: props.settings.sound_enabled,
})

const quietRanges = ref<string[][]>(
  props.settings.quiet_ranges.length
    ? props.settings.quiet_ranges.map((item) => [item[0] ?? '', item[1] ?? ''])
    : [],
)
const busy = ref(false)
const error = ref('')

function addQuietRange(): void {
  quietRanges.value.push(['12:30', '13:30'])
}

function removeQuietRange(index: number): void {
  quietRanges.value.splice(index, 1)
}

function close(): void {
  if (!busy.value) {
    emit('close')
  }
}

function handleEsc(event: KeyboardEvent): void {
  if (event.key === 'Escape') {
    close()
  }
}

async function save(): Promise<void> {
  if (busy.value) {
    return
  }
  error.value = ''
  const ranges: string[][] = []
  for (const range of quietRanges.value) {
    const start = (range[0] ?? '').trim()
    const end = (range[1] ?? '').trim()
    if (!start && !end) {
      continue
    }
    if (!start || !end) {
      error.value = '安静时段的开始和结束时间需要同时填写'
      return
    }
    ranges.push([start, end])
  }
  const payload: WellnessSettingsUpdate = {
    work_start: form.work_start,
    work_end: form.work_end,
    quiet_ranges: ranges,
    sedentary_minutes: Number(form.sedentary_minutes),
    water_minutes: Number(form.water_minutes),
    max_water_per_day: Number(form.max_water_per_day),
    late_night_time: form.late_night_time,
    late_night_hard_time: form.late_night_hard_time,
    weekend_mode: form.weekend_mode,
    sound_enabled: form.sound_enabled,
  }
  busy.value = true
  try {
    const updated = await updateWellnessSettings(payload)
    emit('saved', updated)
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : '保存失败，请稍后重试'
  } finally {
    busy.value = false
  }
}

onMounted(() => {
  document.addEventListener('keydown', handleEsc)
})

onBeforeUnmount(() => {
  document.removeEventListener('keydown', handleEsc)
})
</script>

<template>
  <Teleport to="body">
    <div class="modal-backdrop" @click.self="close">
      <section class="settings-modal" role="dialog" aria-modal="true" aria-label="健康提醒设置">
        <header class="modal-head">
          <div>
            <p class="eyebrow">WELLNESS · 贴心提醒</p>
            <h2>健康提醒设置</h2>
          </div>
          <button type="button" class="icon-btn" aria-label="关闭设置" @click="close">
            <AppIcon name="close" :size="16" />
          </button>
        </header>

        <div class="modal-body">
          <p class="hint">
            久坐、喝水和深夜提醒都在本机计算，不上传健康记录。上课、监考、会议等状态会自动静默或暂停。
          </p>

          <section class="form-section">
            <h3>工作时段</h3>
            <div class="form-grid two">
              <label class="field">
                <span>开始时间</span>
                <input v-model="form.work_start" type="time" />
              </label>
              <label class="field">
                <span>结束时间</span>
                <input v-model="form.work_end" type="time" />
              </label>
              <label class="field">
                <span>久坐提醒（分钟）</span>
                <input v-model.number="form.sedentary_minutes" type="number" min="10" max="240" />
              </label>
              <label class="field">
                <span>喝水提醒（分钟）</span>
                <input v-model.number="form.water_minutes" type="number" min="10" max="240" />
              </label>
              <label class="field">
                <span>每日最多喝水提醒</span>
                <input v-model.number="form.max_water_per_day" type="number" min="1" max="20" />
              </label>
              <label class="field">
                <span>每周运行</span>
                <span class="check-row">
                  <input v-model="form.weekend_mode" type="checkbox" />
                  <span>周末也提醒（间隔放宽）</span>
                </span>
              </label>
            </div>
          </section>

          <section class="form-section">
            <div class="section-head">
              <h3>安静时段</h3>
              <button type="button" class="text-btn" @click="addQuietRange">＋ 添加时段</button>
            </div>
            <p v-if="!quietRanges.length" class="empty-hint">没有设置安静时段。</p>
            <div v-for="(range, index) in quietRanges" :key="index" class="quiet-row">
              <input v-model="range[0]" type="time" aria-label="安静时段开始" />
              <span>至</span>
              <input v-model="range[1]" type="time" aria-label="安静时段结束" />
              <button type="button" class="remove-btn" aria-label="删除安静时段" @click="removeQuietRange(index)">
                <AppIcon name="trash" :size="15" />
              </button>
            </div>
          </section>

          <section class="form-section">
            <h3>深夜提醒</h3>
            <div class="form-grid two">
              <label class="field">
                <span>温和提醒</span>
                <input v-model="form.late_night_time" type="time" />
              </label>
              <label class="field">
                <span>强提醒一次</span>
                <input v-model="form.late_night_hard_time" type="time" />
              </label>
            </div>
            <label class="check-row sound-row">
              <input v-model="form.sound_enabled" type="checkbox" />
              <span>允许提醒声音（默认关闭，只显示应用内提示）</span>
            </label>
          </section>

          <p v-if="error" class="form-error" role="alert">{{ error }}</p>
        </div>

        <footer class="modal-foot">
          <button type="button" class="btn ghost" :disabled="busy" @click="close">取消</button>
          <button type="button" class="btn primary" :disabled="busy" @click="save">
            {{ busy ? '保存中…' : '保存设置' }}
          </button>
        </footer>
      </section>
    </div>
  </Teleport>
</template>

<style scoped>
.modal-backdrop {
  position: fixed;
  inset: 0;
  z-index: 120;
  display: grid;
  place-items: center;
  padding: 20px;
  background: rgba(12, 25, 22, 0.44);
  backdrop-filter: blur(3px);
}

.settings-modal {
  width: min(620px, 100%);
  max-height: min(88vh, 760px);
  display: flex;
  flex-direction: column;
  border: 1px solid rgba(255, 255, 255, 0.5);
  border-radius: 20px;
  background: var(--color-card);
  box-shadow: 0 30px 90px rgba(6, 18, 15, 0.32);
  overflow: hidden;
}

.modal-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 18px 22px 14px;
  border-bottom: 1px solid var(--color-line-soft);
  background: linear-gradient(140deg, #fffdf8, #f3eee2);
}

.modal-head .eyebrow {
  margin-bottom: 3px;
}

.modal-head h2 {
  font-family: var(--font-display);
  font-size: 24px;
  line-height: 1.25;
}

.icon-btn {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  padding: 0;
  border: 1px solid var(--color-line);
  border-radius: 9px;
  background: rgba(255, 253, 248, 0.8);
  color: var(--color-muted);
}

.icon-btn:hover {
  color: var(--color-ink);
  background: #fff;
}

.modal-body {
  padding: 16px 22px 18px;
  overflow-y: auto;
}

.hint {
  padding: 9px 11px;
  border-radius: 10px;
  background: var(--color-primary-soft);
  color: #28564d;
  font-size: 13.5px;
  line-height: 1.55;
}

.form-section {
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px solid var(--color-line-soft);
}

.form-section h3 {
  margin-bottom: 9px;
  font-size: 15.5px;
  line-height: 1.4;
}

.section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 8px;
}

.section-head h3 {
  margin-bottom: 0;
}

.text-btn {
  padding: 3px 8px;
  border: 0;
  border-radius: 8px;
  background: var(--color-primary-soft);
  color: var(--color-primary);
  font-size: 13px;
  font-weight: 600;
}

.text-btn:hover {
  background: #cfe3da;
}

.form-grid {
  display: grid;
  gap: 11px 14px;
}

.form-grid.two {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}

.field {
  display: flex;
  flex-direction: column;
  gap: 5px;
  min-width: 0;
}

.field > span:first-child {
  color: var(--color-muted);
  font-size: 13px;
  font-weight: 600;
}

.field input[type='time'],
.field input[type='number'],
.quiet-row input[type='time'] {
  width: 100%;
  min-height: 36px;
  padding: 6px 10px;
  border: 1px solid #d4c9b8;
  border-radius: 9px;
  background: #fffdf8;
  color: var(--color-ink);
  font-size: 14.5px;
}

.quiet-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 7px;
}

.quiet-row span {
  color: var(--color-muted);
  font-size: 13.5px;
  flex: none;
}

.remove-btn {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  padding: 0;
  border: 1px solid #e0cbc5;
  border-radius: 9px;
  background: #fbf0ec;
  color: #91473b;
  flex: none;
}

.remove-btn:hover {
  background: #f5e1da;
}

.check-row {
  display: flex;
  align-items: center;
  gap: 7px;
  color: var(--color-ink-2);
  font-size: 14px;
  line-height: 1.45;
  cursor: pointer;
}

.check-row input {
  width: 16px;
  height: 16px;
  accent-color: var(--color-primary);
}

.sound-row {
  margin-top: 11px;
}

.empty-hint {
  color: var(--color-muted-2);
  font-size: 13.5px;
}

.form-error {
  margin-top: 13px;
  padding: 8px 11px;
  border: 1px solid #e5c4bd;
  border-radius: 9px;
  background: var(--color-danger-soft);
  color: #813c31;
  font-size: 13.5px;
}

.modal-foot {
  display: flex;
  justify-content: flex-end;
  gap: 9px;
  padding: 13px 22px 16px;
  border-top: 1px solid var(--color-line-soft);
  background: rgba(246, 241, 231, 0.72);
}

.btn {
  min-height: 36px;
  padding: 6px 15px;
  border: 1px solid var(--color-line);
  border-radius: 10px;
  background: var(--color-card);
  color: var(--color-ink-2);
  font-size: 14.5px;
  font-weight: 600;
}

.btn.ghost:hover:not(:disabled) {
  background: #fff;
}

.btn.primary {
  border-color: var(--color-primary);
  background: var(--color-primary);
  color: #fff;
}

.btn.primary:hover:not(:disabled) {
  background: var(--color-primary-2);
}

.btn:disabled {
  opacity: 0.55;
  cursor: wait;
}

@media (max-width: 620px) {
  .form-grid.two {
    grid-template-columns: 1fr;
  }
  .modal-head,
  .modal-body,
  .modal-foot {
    padding-left: 16px;
    padding-right: 16px;
  }
}
</style>
