<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useMessage } from 'naive-ui'

import AppIcon from '../../components/AppIcon.vue'
import {
  createActivity,
  deleteActivity,
  deleteActivityImage,
  fetchActivities,
  updateActivity,
  uploadActivityImage,
  type ActivityImage,
  type EducationActivity,
  type EducationActivityPayload,
} from '../../api/growth'
import {
  ACTIVITY_TYPE_OPTIONS,
  errorMessage,
  formatFullDate,
  splitTags,
  todayIso,
} from './growth-utils'

interface ActivityForm {
  title: string
  activity_type: string
  role: string
  activity_date: string
  location: string
  participant_scope: string
  description: string
  outcome: string
  tagsText: string
}

const emit = defineEmits<{
  (event: 'changed'): void
}>()

const message = useMessage()
const activities = ref<EducationActivity[]>([])
const loading = ref(true)
const loadError = ref('')
const search = ref('')
const modalOpen = ref(false)
const editingActivity = ref<EducationActivity | null>(null)
const saving = ref(false)
const uploadingId = ref('')
const pendingDeleteKey = ref('')
const deletingKey = ref('')
const imageCaptions = reactive<Record<string, string>>({})
const form = reactive<ActivityForm>(emptyForm())

let searchTimer: number | undefined
let deleteTimer: number | undefined

const hasSearch = computed(() => Boolean(search.value.trim()))

function emptyForm(): ActivityForm {
  return {
    title: '',
    activity_type: 'theme_class',
    role: '',
    activity_date: todayIso(),
    location: '',
    participant_scope: '',
    description: '',
    outcome: '',
    tagsText: '',
  }
}

function activityDeleteKey(activityId: string): string {
  return `activity:${activityId}`
}

function imageDeleteKey(activityId: string, imageId: string): string {
  return `image:${activityId}:${imageId}`
}

async function loadActivities(silent = false): Promise<void> {
  if (!silent) {
    loading.value = true
  }
  loadError.value = ''
  try {
    const data = await fetchActivities(search.value)
    activities.value = data
    for (const activity of data) {
      if (imageCaptions[activity.id] === undefined) {
        imageCaptions[activity.id] = ''
      }
    }
  } catch (error) {
    loadError.value = errorMessage(error)
  } finally {
    loading.value = false
  }
}

function openCreate(): void {
  editingActivity.value = null
  Object.assign(form, emptyForm())
  modalOpen.value = true
}

function openEdit(activity: EducationActivity): void {
  editingActivity.value = activity
  form.title = activity.title
  form.activity_type = activity.activity_type
  form.role = activity.role
  form.activity_date = activity.activity_date
  form.location = activity.location
  form.participant_scope = activity.participant_scope
  form.description = activity.description
  form.outcome = activity.outcome
  form.tagsText = activity.tags.join('，')
  modalOpen.value = true
}

function closeModal(): void {
  if (saving.value) {
    return
  }
  modalOpen.value = false
  editingActivity.value = null
}

async function submitForm(): Promise<void> {
  if (saving.value) {
    return
  }
  const title = form.title.trim()
  if (!title) {
    message.info('请填写活动标题')
    return
  }
  const payload: EducationActivityPayload = {
    title,
    activity_type: form.activity_type,
    role: form.role.trim(),
    activity_date: form.activity_date || null,
    location: form.location.trim(),
    participant_scope: form.participant_scope.trim(),
    description: form.description.trim(),
    outcome: form.outcome.trim(),
    tags: splitTags(form.tagsText),
  }

  saving.value = true
  try {
    if (editingActivity.value) {
      await updateActivity(editingActivity.value.id, payload)
      message.success('教育活动已更新')
    } else {
      await createActivity(payload)
      message.success('教育活动已保存')
    }
    modalOpen.value = false
    editingActivity.value = null
    await loadActivities(true)
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    saving.value = false
  }
}

function clearPendingDelete(): void {
  pendingDeleteKey.value = ''
  if (deleteTimer !== undefined) {
    window.clearTimeout(deleteTimer)
    deleteTimer = undefined
  }
}

function requestDeleteActivity(activity: EducationActivity): void {
  if (deletingKey.value) {
    return
  }
  const key = activityDeleteKey(activity.id)
  if (pendingDeleteKey.value === key) {
    clearPendingDelete()
    void confirmDeleteActivity(activity)
    return
  }
  clearPendingDelete()
  pendingDeleteKey.value = key
  deleteTimer = window.setTimeout(clearPendingDelete, 3000)
}

async function confirmDeleteActivity(activity: EducationActivity): Promise<void> {
  deletingKey.value = activityDeleteKey(activity.id)
  try {
    await deleteActivity(activity.id)
    message.success('教育活动已删除')
    await loadActivities(true)
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    deletingKey.value = ''
  }
}

function requestDeleteImage(activity: EducationActivity, image: ActivityImage): void {
  if (deletingKey.value) {
    return
  }
  const key = imageDeleteKey(activity.id, image.id)
  if (pendingDeleteKey.value === key) {
    clearPendingDelete()
    void confirmDeleteImage(activity, image)
    return
  }
  clearPendingDelete()
  pendingDeleteKey.value = key
  deleteTimer = window.setTimeout(clearPendingDelete, 3000)
}

async function confirmDeleteImage(
  activity: EducationActivity,
  image: ActivityImage,
): Promise<void> {
  deletingKey.value = imageDeleteKey(activity.id, image.id)
  try {
    await deleteActivityImage(activity.id, image.id)
    message.success('活动图片已删除')
    await loadActivities(true)
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    deletingKey.value = ''
  }
}

async function handleImageSelected(
  activity: EducationActivity,
  event: Event,
): Promise<void> {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) {
    return
  }
  if (!file.type.startsWith('image/')) {
    message.info('请选择图片文件（JPG / PNG / WebP / GIF 等）')
    return
  }
  if (file.size > 8 * 1024 * 1024) {
    message.info('单张图片不能超过 8MB')
    return
  }
  uploadingId.value = activity.id
  try {
    const caption = imageCaptions[activity.id] ?? ''
    await uploadActivityImage(activity.id, file, caption)
    imageCaptions[activity.id] = ''
    message.success('活动图片已保存到本机')
    await loadActivities(true)
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    uploadingId.value = ''
  }
}

watch(search, () => {
  if (searchTimer !== undefined) {
    window.clearTimeout(searchTimer)
  }
  searchTimer = window.setTimeout(() => {
    void loadActivities(true)
  }, 250)
})

onMounted(() => {
  void loadActivities()
})

onBeforeUnmount(() => {
  if (deleteTimer !== undefined) {
    window.clearTimeout(deleteTimer)
  }
  if (searchTimer !== undefined) {
    window.clearTimeout(searchTimer)
  }
})
</script>

<template>
  <section class="cls-page growth-panel activities-panel">
    <div class="cls-card cls-card-pad">
      <div class="cls-panel-head">
        <div>
          <h2>教育活动</h2>
          <p>
            记录主题班会、实践活动、志愿服务、讲座等教育过程，说明本人角色，并保存过程图片；图片仅存本机。
          </p>
        </div>
        <button type="button" class="cls-btn primary new-activity-btn" @click="openCreate">
          <AppIcon name="plus" :size="16" />
          新增教育活动
        </button>
      </div>

      <div class="cls-toolbar">
        <div class="cls-toolbar-group">
          <input
            v-model="search"
            class="cls-input growth-search-input"
            type="search"
            maxlength="80"
            placeholder="搜索活动标题、角色、地点或标签"
            aria-label="搜索教育活动"
          />
        </div>
        <span class="growth-toolbar-hint">共 {{ activities.length }} 项活动</span>
      </div>

      <p v-if="loadError" class="cls-error" role="alert">
        <span>{{ loadError }}</span>
        <button type="button" class="cls-btn ghost small" @click="loadActivities()">重试</button>
      </p>

      <div v-if="loading && !activities.length" class="cls-loading">正在读取教育活动…</div>

      <div v-else-if="!activities.length && !hasSearch" class="cls-empty">
        <strong>还没有教育活动</strong>
        <p>把主题班会、实践活动、志愿服务或讲座记录下来，可同时保存过程图片作为佐证。</p>
        <button type="button" class="cls-btn primary growth-empty-action new-activity-btn" @click="openCreate">
          <AppIcon name="plus" :size="16" />
          新增第一项活动
        </button>
      </div>

      <div v-else-if="!activities.length" class="cls-empty">
        <strong>没有符合搜索条件的教育活动</strong>
        <p>换个关键词试试，或清空搜索后查看全部活动。</p>
      </div>

      <div v-else class="growth-grid">
        <article
          v-for="activity in activities"
          :key="activity.id"
          class="growth-item-card growth-activity-card"
          :data-activity-id="activity.id"
        >
          <header class="growth-card-head">
            <div class="growth-card-copy">
              <h3 class="growth-card-title">{{ activity.title }}</h3>
              <div class="growth-card-meta">
                <span class="cls-tag primary">{{ activity.activity_type_label }}</span>
                <span>{{ formatFullDate(activity.activity_date) }}</span>
                <span v-if="activity.role">角色：{{ activity.role }}</span>
                <span v-if="activity.location">{{ activity.location }}</span>
                <span v-if="activity.participant_scope">{{ activity.participant_scope }}</span>
              </div>
            </div>
            <div class="cls-row-actions">
              <button
                type="button"
                class="cls-action-link edit-activity-btn"
                @click="openEdit(activity)"
              >
                编辑
              </button>
              <button
                type="button"
                class="cls-action-link danger activity-delete-btn"
                :class="{ confirming: pendingDeleteKey === activityDeleteKey(activity.id) }"
                :disabled="deletingKey === activityDeleteKey(activity.id)"
                @click="requestDeleteActivity(activity)"
              >
                {{
                  deletingKey === activityDeleteKey(activity.id)
                    ? '删除中…'
                    : pendingDeleteKey === activityDeleteKey(activity.id)
                      ? '确认删除'
                      : '删除'
                }}
              </button>
            </div>
          </header>

          <p v-if="activity.description" class="growth-card-text">{{ activity.description }}</p>
          <p v-if="activity.outcome" class="growth-evidence-line">成效：{{ activity.outcome }}</p>

          <div v-if="activity.tags.length" class="growth-tag-row">
            <span v-for="tag in activity.tags" :key="tag" class="cls-tag">{{ tag }}</span>
          </div>

          <div v-if="activity.images.length" class="growth-activity-gallery">
            <figure
              v-for="image in activity.images"
              :key="image.id"
              class="growth-activity-photo"
            >
              <img :src="image.url" :alt="image.caption || image.filename" loading="lazy" />
              <span class="growth-activity-photo-caption">
                {{ image.caption || image.filename }}
              </span>
              <button
                type="button"
                class="growth-photo-delete"
                :class="{ confirming: pendingDeleteKey === imageDeleteKey(activity.id, image.id) }"
                :disabled="deletingKey === imageDeleteKey(activity.id, image.id)"
                :title="pendingDeleteKey === imageDeleteKey(activity.id, image.id) ? '再点一次确认删除' : '删除图片'"
                :aria-label="
                  pendingDeleteKey === imageDeleteKey(activity.id, image.id)
                    ? '确认删除图片'
                    : '删除图片'
                "
                @click="requestDeleteImage(activity, image)"
              >
                {{ pendingDeleteKey === imageDeleteKey(activity.id, image.id) ? '确认' : '×' }}
              </button>
            </figure>
          </div>

          <div class="growth-activity-upload-row">
            <input
              v-model="imageCaptions[activity.id]"
              class="cls-input small growth-activity-caption-input"
              type="text"
              maxlength="80"
              placeholder="图片说明（可选）"
              :aria-label="`为${activity.title}的图片填写说明`"
            />
            <label
              class="cls-btn secondary small growth-upload-btn"
              :class="{ 'is-disabled': uploadingId === activity.id }"
            >
              {{ uploadingId === activity.id ? '上传中…' : '上传过程图片' }}
              <input
                type="file"
                accept="image/*"
                :disabled="uploadingId === activity.id"
                @change="handleImageSelected(activity, $event)"
              />
            </label>
          </div>
        </article>
      </div>

      <p class="growth-inline-hint" style="display: block; margin-top: 12px">
        过程图片只保存在本机；单张不超过 8MB。活动及图片会作为课后复盘与工作总结的来源证据。
      </p>
    </div>

    <Teleport to="body">
      <div
        v-if="modalOpen"
        class="cls-modal-layer"
        role="dialog"
        aria-modal="true"
        :aria-label="editingActivity ? '编辑教育活动' : '新增教育活动'"
      >
        <div class="cls-modal-backdrop" @click="closeModal"></div>
        <form class="cls-modal wide" @submit.prevent="submitForm">
          <header class="cls-modal-head">
            <div>
              <h2>{{ editingActivity ? '编辑教育活动' : '新增教育活动' }}</h2>
              <p>记录真实开展的活动、本人角色和过程成效；图片可在保存活动后上传。</p>
            </div>
            <button type="button" class="cls-modal-close" aria-label="关闭" @click="closeModal">
              <AppIcon name="close" :size="17" />
            </button>
          </header>

          <div class="cls-modal-body">
            <div class="cls-form-grid">
              <label class="cls-field field-span-2">
                <span>活动标题</span>
                <input
                  v-model="form.title"
                  class="cls-input activity-title-input"
                  type="text"
                  maxlength="160"
                  placeholder="例如：函数与生活主题班会"
                />
              </label>
              <label class="cls-field">
                <span>活动类型</span>
                <select v-model="form.activity_type" class="cls-select">
                  <option
                    v-for="option in ACTIVITY_TYPE_OPTIONS"
                    :key="option.value"
                    :value="option.value"
                  >
                    {{ option.label }}
                  </option>
                </select>
              </label>
              <label class="cls-field">
                <span>活动日期</span>
                <input v-model="form.activity_date" class="cls-input" type="date" />
              </label>
              <label class="cls-field">
                <span>我的角色</span>
                <input
                  v-model="form.role"
                  class="cls-input"
                  type="text"
                  maxlength="80"
                  placeholder="例如：组织者 / 主讲人 / 指导教师 / 参与者"
                />
              </label>
              <label class="cls-field">
                <span>地点</span>
                <input
                  v-model="form.location"
                  class="cls-input"
                  type="text"
                  maxlength="160"
                  placeholder="例如：高二4班教室"
                />
              </label>
              <label class="cls-field">
                <span>参与范围</span>
                <input
                  v-model="form.participant_scope"
                  class="cls-input"
                  type="text"
                  maxlength="120"
                  placeholder="例如：全班学生 / 备课组"
                />
              </label>
            </div>

            <label class="cls-field" style="margin-top: 12px">
              <span>过程描述</span>
              <textarea
                v-model="form.description"
                class="cls-textarea"
                rows="3"
                placeholder="简述活动主题、组织方式和开展过程。"
              ></textarea>
            </label>

            <label class="cls-field" style="margin-top: 12px">
              <span>活动成效</span>
              <textarea
                v-model="form.outcome"
                class="cls-textarea"
                rows="3"
                placeholder="记录学生表现、完成的作品或可核对的成果。"
              ></textarea>
            </label>

            <label class="cls-field" style="margin-top: 12px">
              <span>标签</span>
              <input
                v-model="form.tagsText"
                class="cls-input"
                type="text"
                maxlength="200"
                placeholder="用逗号分隔，例如：班会，函数，德育"
              />
            </label>
          </div>

          <footer class="cls-modal-foot">
            <button type="button" class="cls-btn ghost" :disabled="saving" @click="closeModal">
              取消
            </button>
            <button type="submit" class="cls-btn primary save-activity-btn" :disabled="saving">
              {{ saving ? '保存中…' : editingActivity ? '保存修改' : '保存活动' }}
            </button>
          </footer>
        </form>
      </div>
    </Teleport>
  </section>
</template>

<style scoped>
.activities-panel {
  min-width: 0;
}

.growth-activity-upload-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 7px;
  margin-top: 11px;
  padding-top: 10px;
  border-top: 1px solid var(--color-line-soft);
}

.growth-activity-caption-input {
  flex: 1 1 160px;
  min-width: 130px;
}

.growth-upload-btn {
  cursor: pointer;
}

.growth-upload-btn.is-disabled {
  opacity: 0.55;
  pointer-events: none;
}

.growth-upload-btn input {
  display: none;
}
</style>
