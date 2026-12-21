<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { useMessage } from 'naive-ui'

import AppIcon from '../../components/AppIcon.vue'
import {
  createFamilyContact,
  deleteFamilyContact,
  fetchFamilyContacts,
  fetchRoster,
  generateContactDraft,
  updateFamilyContact,
  type FamilyContact,
  type Student,
} from '../../api/classroom'
import {
  CHANNEL_LABELS,
  CHANNEL_OPTIONS,
  errorMessage,
  formatDate,
  todayIso,
} from './class-utils'

const props = defineProps<{
  classId: string
}>()

const emit = defineEmits<{
  (event: 'go-roster'): void
}>()

const message = useMessage()
const contacts = ref<FamilyContact[]>([])
const students = ref<Student[]>([])
const loading = ref(true)
const loadError = ref('')
const studentFilter = ref('')
const channelFilter = ref('')
const formOpen = ref(false)
const editingContact = ref<FamilyContact | null>(null)
const saving = ref(false)
const generating = ref(false)
const pendingDeleteId = ref('')
const deletingId = ref('')

const form = reactive({
  student_id: '',
  channel: 'phone',
  contact_date: todayIso(),
  contact_person: '',
  topic: '',
  content: '',
  draft: '',
  follow_up: '',
  status: 'recorded' as 'recorded' | 'draft',
})

let deleteTimer: number | undefined

const filteredContacts = computed(() =>
  contacts.value.filter((contact) => {
    if (studentFilter.value && contact.student_id !== studentFilter.value) {
      return false
    }
    if (channelFilter.value && contact.channel !== channelFilter.value) {
      return false
    }
    return true
  }),
)

const channelCounts = computed(() => {
  const counts: Record<string, number> = {}
  for (const contact of contacts.value) {
    counts[contact.channel] = (counts[contact.channel] ?? 0) + 1
  }
  return counts
})

async function loadData(): Promise<void> {
  if (!props.classId) {
    return
  }
  loading.value = true
  loadError.value = ''
  try {
    const [rosterData, contactData] = await Promise.all([
      fetchRoster(props.classId),
      fetchFamilyContacts(props.classId, studentFilter.value || null),
    ])
    students.value = rosterData.students
    contacts.value = contactData.contacts
  } catch (error) {
    loadError.value = errorMessage(error)
  } finally {
    loading.value = false
  }
}

async function reloadContacts(): Promise<void> {
  try {
    const data = await fetchFamilyContacts(props.classId, studentFilter.value || null)
    contacts.value = data.contacts
  } catch (error) {
    message.error(errorMessage(error))
  }
}

function openCreate(): void {
  if (!students.value.length) {
    message.info('先导入学生名册，再记录家校沟通')
    return
  }
  editingContact.value = null
  form.student_id = students.value[0]?.id ?? ''
  form.channel = 'phone'
  form.contact_date = todayIso()
  form.contact_person = ''
  form.topic = ''
  form.content = ''
  form.draft = ''
  form.follow_up = ''
  form.status = 'recorded'
  formOpen.value = true
}

function openEdit(contact: FamilyContact): void {
  editingContact.value = contact
  form.student_id = contact.student_id
  form.channel = contact.channel
  form.contact_date = contact.contact_date
  form.contact_person = contact.contact_person
  form.topic = contact.topic
  form.content = contact.content
  form.draft = contact.draft
  form.follow_up = contact.follow_up
  form.status = contact.status === 'draft' ? 'draft' : 'recorded'
  formOpen.value = true
}

function closeForm(): void {
  if (saving.value || generating.value) {
    return
  }
  formOpen.value = false
  editingContact.value = null
}

async function generateDraft(): Promise<void> {
  if (generating.value) {
    return
  }
  if (!form.student_id) {
    message.info('请先选择学生')
    return
  }
  generating.value = true
  try {
    const result = await generateContactDraft(props.classId, {
      student_id: form.student_id,
      channel: form.channel,
      topic: form.topic.trim(),
      content: form.content.trim(),
    })
    form.draft = result.draft
    if (!form.topic.trim()) {
      form.topic = '近期在校情况'
    }
    form.status = 'draft'
    message.info('草稿已生成，请核对后复制或保存；系统不会自动发送')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    generating.value = false
  }
}

function fallbackCopy(text: string): boolean {
  const element = document.createElement('textarea')
  element.value = text
  element.setAttribute('readonly', '')
  element.style.position = 'fixed'
  element.style.opacity = '0'
  document.body.appendChild(element)
  element.select()
  const ok = document.execCommand('copy')
  element.remove()
  return ok
}

async function copyDraft(): Promise<void> {
  if (!form.draft.trim()) {
    message.info('还没有可复制的草稿，请先生成')
    return
  }
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(form.draft)
    } else if (!fallbackCopy(form.draft)) {
      throw new Error('copy failed')
    }
    message.success('草稿已复制到剪贴板')
  } catch {
    if (fallbackCopy(form.draft)) {
      message.success('草稿已复制到剪贴板')
    } else {
      message.error('复制失败，请手动选择草稿文本复制')
    }
  }
}

async function submitForm(): Promise<void> {
  if (saving.value) {
    return
  }
  if (!form.student_id) {
    message.info('请选择学生')
    return
  }
  if (!form.topic.trim() && !form.content.trim() && !form.draft.trim()) {
    message.info('至少填写沟通主题、内容或草稿之一')
    return
  }
  saving.value = true
  const payload = {
    student_id: form.student_id,
    channel: form.channel,
    contact_date: form.contact_date || todayIso(),
    contact_person: form.contact_person.trim(),
    topic: form.topic.trim(),
    content: form.content.trim(),
    draft: form.draft.trim(),
    follow_up: form.follow_up.trim(),
    status: form.status,
  }
  try {
    if (editingContact.value) {
      await updateFamilyContact(editingContact.value.id, payload)
      message.success('沟通记录已更新')
    } else {
      await createFamilyContact(props.classId, payload)
      message.success('沟通记录已保存')
    }
    formOpen.value = false
    editingContact.value = null
    await reloadContacts()
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    saving.value = false
  }
}

function clearPendingDelete(): void {
  pendingDeleteId.value = ''
  if (deleteTimer !== undefined) {
    window.clearTimeout(deleteTimer)
    deleteTimer = undefined
  }
}

function requestDelete(contact: FamilyContact): void {
  if (deletingId.value) {
    return
  }
  if (pendingDeleteId.value === contact.id) {
    clearPendingDelete()
    void confirmDelete(contact)
    return
  }
  clearPendingDelete()
  pendingDeleteId.value = contact.id
  deleteTimer = window.setTimeout(clearPendingDelete, 3000)
}

async function confirmDelete(contact: FamilyContact): Promise<void> {
  deletingId.value = contact.id
  try {
    await deleteFamilyContact(contact.id)
    message.success('沟通记录已删除')
    await reloadContacts()
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    deletingId.value = ''
  }
}

function handleStudentFilter(): void {
  void reloadContacts()
}

watch(
  () => props.classId,
  () => {
    studentFilter.value = ''
    channelFilter.value = ''
    clearPendingDelete()
    void loadData()
  },
  { immediate: true },
)

onBeforeUnmount(() => {
  if (deleteTimer !== undefined) {
    window.clearTimeout(deleteTimer)
  }
})
</script>

<template>
  <section class="cls-page family-panel">
    <div class="cls-card cls-card-pad">
      <div class="cls-panel-head">
        <div>
          <h2>家校沟通</h2>
          <p>记录电话、微信、面谈等沟通，并可生成待核对的提醒草稿；系统不自动发送消息。</p>
        </div>
        <div class="cls-chip-row">
          <span class="cls-chip primary">全部 <strong>{{ contacts.length }}</strong></span>
          <span
            v-for="channel in CHANNEL_OPTIONS"
            :key="channel.value"
            class="cls-chip"
          >
            {{ channel.label }} <strong>{{ channelCounts[channel.value] ?? 0 }}</strong>
          </span>
        </div>
      </div>

      <div class="cls-toolbar">
        <div class="cls-toolbar-group">
          <select
            v-model="studentFilter"
            class="cls-select filter-select"
            aria-label="按学生筛选"
            @change="handleStudentFilter"
          >
            <option value="">全部学生</option>
            <option v-for="student in students" :key="student.id" :value="student.id">
              {{ student.name }}
            </option>
          </select>
          <select v-model="channelFilter" class="cls-select filter-select" aria-label="按渠道筛选">
            <option value="">全部渠道</option>
            <option v-for="channel in CHANNEL_OPTIONS" :key="channel.value" :value="channel.value">
              {{ channel.label }}
            </option>
          </select>
        </div>
        <button type="button" class="cls-btn primary add-contact-btn" @click="openCreate">
          <AppIcon name="plus" :size="16" />
          新增沟通记录
        </button>
      </div>

      <p v-if="loadError" class="cls-error" role="alert">
        <span>{{ loadError }}</span>
        <button type="button" class="cls-btn ghost small" @click="loadData">重试</button>
      </p>

      <div v-if="loading && !contacts.length" class="cls-loading">正在读取家校沟通记录…</div>

      <div v-else-if="!students.length" class="cls-empty">
        <strong>还没有学生名册</strong>
        <p>先导入学生名册，再记录与家长的沟通内容。</p>
        <button type="button" class="cls-btn primary empty-btn" @click="emit('go-roster')">
          去导入名册
        </button>
      </div>

      <div v-else-if="!contacts.length" class="cls-empty">
        <strong>还没有沟通记录</strong>
        <p>点击“新增沟通记录”，填写主题与内容，也可以先让系统生成一份待核对的草稿。</p>
        <button type="button" class="cls-btn primary empty-btn add-contact-btn" @click="openCreate">
          <AppIcon name="plus" :size="16" />
          新增沟通记录
        </button>
      </div>

      <div v-else-if="!filteredContacts.length" class="cls-empty">
        <strong>没有符合筛选条件的沟通记录</strong>
        <p>试试切换学生或沟通渠道。</p>
      </div>

      <div v-else class="contact-list">
        <article v-for="contact in filteredContacts" :key="contact.id" class="contact-card">
          <header class="contact-head">
            <div class="contact-person">
              <span class="contact-avatar">{{ contact.student_name.slice(0, 1) }}</span>
              <div>
                <h3>{{ contact.student_name }}</h3>
                <p>
                  <span class="cls-tag primary">{{ CHANNEL_LABELS[contact.channel] ?? contact.channel }}</span>
                  <span>{{ formatDate(contact.contact_date) }}</span>
                  <span v-if="contact.contact_person">沟通对象：{{ contact.contact_person }}</span>
                  <span class="cls-tag" :class="contact.status === 'draft' ? 'accent' : ''">
                    {{ contact.status === 'draft' ? '草稿' : '已记录' }}
                  </span>
                </p>
              </div>
            </div>
            <div class="cls-row-actions">
              <button type="button" class="cls-action-link" @click="openEdit(contact)">编辑</button>
              <button
                type="button"
                class="cls-action-link danger contact-delete-btn"
                :class="{ confirming: pendingDeleteId === contact.id }"
                :disabled="deletingId === contact.id"
                @click="requestDelete(contact)"
              >
                {{
                  deletingId === contact.id
                    ? '删除中…'
                    : pendingDeleteId === contact.id
                      ? '确认删除'
                      : '删除'
                }}
              </button>
            </div>
          </header>

          <div class="contact-body">
            <h4>{{ contact.topic || '未填写主题' }}</h4>
            <p v-if="contact.content" class="contact-content">{{ contact.content }}</p>
            <div v-if="contact.draft" class="draft-preview">
              <span>沟通草稿（未发送）</span>
              <p>{{ contact.draft }}</p>
            </div>
            <p v-if="contact.follow_up" class="follow-up">
              <strong>后续跟进：</strong>{{ contact.follow_up }}
            </p>
          </div>
        </article>
      </div>

      <p class="panel-foot-note">
        沟通记录只保存在本机；草稿用于教师核对、复制后自行联系家长，系统不会自动群发或连接家长端。
      </p>
    </div>

    <Teleport to="body">
      <div
        v-if="formOpen"
        class="cls-modal-layer"
        role="dialog"
        aria-modal="true"
        :aria-label="editingContact ? '编辑沟通记录' : '新增沟通记录'"
      >
        <div class="cls-modal-backdrop" @click="closeForm"></div>
        <form class="cls-modal wide" @submit.prevent="submitForm">
          <header class="cls-modal-head">
            <div>
              <h2>{{ editingContact ? '编辑沟通记录' : '新增沟通记录' }}</h2>
              <p>记录事实和后续跟进；可先生成草稿并复制，系统不会自动发送。</p>
            </div>
            <button type="button" class="cls-modal-close" aria-label="关闭" @click="closeForm">
              <AppIcon name="close" :size="17" />
            </button>
          </header>

          <div class="cls-modal-body">
            <div class="cls-form-grid">
              <label class="cls-field">
                <span>学生</span>
                <select v-model="form.student_id" class="cls-select" :disabled="Boolean(editingContact)">
                  <option value="">请选择学生</option>
                  <option v-for="student in students" :key="student.id" :value="student.id">
                    {{ student.name }}{{ student.student_no ? `（${student.student_no}）` : '' }}
                  </option>
                </select>
              </label>
              <label class="cls-field">
                <span>沟通渠道</span>
                <select v-model="form.channel" class="cls-select">
                  <option v-for="channel in CHANNEL_OPTIONS" :key="channel.value" :value="channel.value">
                    {{ channel.label }}
                  </option>
                </select>
              </label>
              <label class="cls-field">
                <span>日期</span>
                <input v-model="form.contact_date" class="cls-input" type="date" />
              </label>
              <label class="cls-field">
                <span>沟通对象</span>
                <input
                  v-model="form.contact_person"
                  class="cls-input"
                  type="text"
                  maxlength="80"
                  placeholder="例如：妈妈 / 爸爸"
                />
              </label>
              <label class="cls-field">
                <span>状态</span>
                <select v-model="form.status" class="cls-select">
                  <option value="recorded">已沟通记录</option>
                  <option value="draft">草稿</option>
                </select>
              </label>
            </div>

            <label class="cls-field standalone-field">
              <span>沟通主题</span>
              <input
                v-model="form.topic"
                class="cls-input"
                type="text"
                maxlength="160"
                placeholder="例如：近期作业完成情况"
              />
            </label>

            <label class="cls-field standalone-field">
              <span>沟通内容 / 观察</span>
              <textarea
                v-model="form.content"
                class="cls-textarea"
                rows="3"
                placeholder="记录具体事实，例如：本周两次数学作业未按时提交，已单独沟通原因。"
              ></textarea>
            </label>

            <section class="draft-builder">
              <div class="draft-builder-head">
                <div>
                  <h3>沟通草稿</h3>
                  <p>根据学生、渠道、主题与内容生成；不会自动发送，请核对后使用。</p>
                </div>
                <button
                  type="button"
                  class="cls-btn secondary small generate-draft-btn"
                  :disabled="generating || !form.student_id"
                  @click="generateDraft"
                >
                  {{ generating ? '生成中…' : '生成沟通草稿' }}
                </button>
              </div>
              <textarea
                v-model="form.draft"
                class="cls-textarea draft-textarea"
                rows="5"
                placeholder="点击“生成沟通草稿”后显示，可继续手动修改。"
              ></textarea>
              <div class="draft-actions">
                <button type="button" class="cls-btn ghost small copy-draft-btn" :disabled="!form.draft.trim()" @click="copyDraft">
                  复制草稿
                </button>
                <span>系统只生成草稿，不自动发送；保存记录也不会向外发送消息。</span>
              </div>
            </section>

            <label class="cls-field standalone-field">
              <span>后续跟进</span>
              <input
                v-model="form.follow_up"
                class="cls-input"
                type="text"
                maxlength="200"
                placeholder="例如：周五前查看订正情况并再次反馈"
              />
            </label>
          </div>

          <footer class="cls-modal-foot">
            <button type="button" class="cls-btn ghost" :disabled="saving || generating" @click="closeForm">
              取消
            </button>
            <button type="submit" class="cls-btn primary save-contact-btn" :disabled="saving || generating">
              {{ saving ? '保存中…' : editingContact ? '保存修改' : '保存沟通记录' }}
            </button>
          </footer>
        </form>
      </div>
    </Teleport>
  </section>
</template>

<style scoped>
.filter-select {
  width: 170px;
}

.empty-btn {
  margin-top: 14px;
}

.contact-list {
  display: flex;
  flex-direction: column;
  gap: 11px;
}

.contact-card {
  padding: 13px 15px;
  border: 1px solid var(--color-line);
  border-radius: 14px;
  background: rgba(255, 253, 248, 0.8);
}

.contact-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px 12px;
}

.contact-person {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.contact-avatar {
  display: grid;
  place-items: center;
  width: 38px;
  height: 38px;
  border-radius: 12px;
  background: var(--color-primary-soft);
  color: var(--color-primary);
  font-size: 16px;
  font-weight: 700;
  flex: none;
}

.contact-person h3 {
  font-size: 16.5px;
  line-height: 1.35;
}

.contact-person p {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px 8px;
  margin-top: 3px;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.45;
}

.contact-body {
  margin-top: 11px;
  padding-top: 10px;
  border-top: 1px solid var(--color-line-soft);
}

.contact-body h4 {
  margin: 0;
  font-size: 15.5px;
  line-height: 1.4;
}

.contact-content {
  margin-top: 4px;
  color: var(--color-ink-2);
  font-size: 14.5px;
  line-height: 1.6;
  white-space: pre-wrap;
}

.draft-preview {
  margin-top: 9px;
  padding: 9px 11px;
  border: 1px solid #e2d0b1;
  border-radius: 10px;
  background: rgba(251, 243, 229, 0.66);
}

.draft-preview span {
  color: #805920;
  font-size: 13px;
  font-weight: 700;
}

.draft-preview p {
  margin-top: 4px;
  color: #5f4a2b;
  font-size: 14px;
  line-height: 1.6;
  white-space: pre-wrap;
}

.follow-up {
  margin-top: 7px;
  color: var(--color-muted);
  font-size: 14px;
  line-height: 1.5;
}

.panel-foot-note {
  margin-top: 11px;
  color: var(--color-muted-2);
  font-size: 13.5px;
  line-height: 1.5;
}

.standalone-field {
  margin-top: 12px;
}

.draft-builder {
  margin-top: 13px;
  padding: 12px 13px;
  border: 1px solid #d9c5a2;
  border-radius: 13px;
  background: rgba(250, 242, 228, 0.68);
}

.draft-builder-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px 12px;
  margin-bottom: 9px;
}

.draft-builder-head h3 {
  font-size: 16px;
  line-height: 1.35;
}

.draft-builder-head p {
  margin-top: 2px;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.45;
}

.draft-textarea {
  min-height: 118px;
  background: #fffdf8;
}

.draft-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px 10px;
  margin-top: 8px;
  color: var(--color-muted);
  font-size: 13px;
  line-height: 1.45;
}
</style>
