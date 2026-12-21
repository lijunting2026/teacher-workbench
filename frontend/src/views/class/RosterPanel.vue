<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { useMessage } from 'naive-ui'

import AppIcon from '../../components/AppIcon.vue'
import {
  deleteStudent,
  downloadRosterTemplate,
  fetchRecycleBin,
  fetchRoster,
  restoreStudent,
  updateStudent,
  type RecycleList,
  type RosterList,
  type Student,
} from '../../api/classroom'
import RosterImportModal from './RosterImportModal.vue'
import { errorMessage, formatDateTime } from './class-utils'

const props = defineProps<{
  classId: string
}>()

const emit = defineEmits<{
  (event: 'changed'): void
}>()

const message = useMessage()
const roster = ref<RosterList | null>(null)
const recycle = ref<RecycleList | null>(null)
const loading = ref(true)
const recycleLoading = ref(false)
const loadError = ref('')
const search = ref('')
const recycleOpen = ref(false)
const importOpen = ref(false)
const downloading = ref(false)
const editOpen = ref(false)
const editingStudent = ref<Student | null>(null)
const savingEdit = ref(false)
const pendingDeleteId = ref('')
const deletingId = ref('')
const restoringId = ref('')

const editForm = reactive({
  name: '',
  student_no: '',
  gender: '男',
  note: '',
})

let searchTimer: number | undefined
let deleteTimer: number | undefined

const summary = computed(() => [
  { label: '在册', value: roster.value?.active_count ?? 0, tone: 'primary' },
  { label: '男生', value: roster.value?.male_count ?? 0, tone: '' },
  { label: '女生', value: roster.value?.female_count ?? 0, tone: '' },
  { label: '回收站', value: roster.value?.recycle_count ?? 0, tone: 'accent' },
])

async function loadRoster(): Promise<void> {
  if (!props.classId) {
    return
  }
  loading.value = true
  loadError.value = ''
  try {
    roster.value = await fetchRoster(props.classId, search.value)
    if (recycleOpen.value) {
      await loadRecycle()
    }
  } catch (error) {
    loadError.value = errorMessage(error)
  } finally {
    loading.value = false
  }
}

async function loadRecycle(): Promise<void> {
  if (!props.classId) {
    return
  }
  recycleLoading.value = true
  try {
    recycle.value = await fetchRecycleBin(props.classId)
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    recycleLoading.value = false
  }
}

async function toggleRecycle(): Promise<void> {
  recycleOpen.value = !recycleOpen.value
  if (recycleOpen.value) {
    await loadRecycle()
  }
}

function openImport(): void {
  importOpen.value = true
}

async function handleImported(): Promise<void> {
  await loadRoster()
  emit('changed')
}

async function downloadTemplate(): Promise<void> {
  if (downloading.value) {
    return
  }
  downloading.value = true
  try {
    const filename = await downloadRosterTemplate()
    message.success(`已下载 ${filename}`)
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    downloading.value = false
  }
}

function openEdit(student: Student): void {
  editingStudent.value = student
  editForm.name = student.name
  editForm.student_no = student.student_no
  editForm.gender = student.gender || '男'
  editForm.note = student.note || ''
  editOpen.value = true
}

function closeEdit(): void {
  if (savingEdit.value) {
    return
  }
  editOpen.value = false
  editingStudent.value = null
}

async function submitEdit(): Promise<void> {
  if (!editingStudent.value || savingEdit.value) {
    return
  }
  const name = editForm.name.trim()
  if (!name) {
    message.info('姓名不能为空')
    return
  }
  savingEdit.value = true
  try {
    await updateStudent(editingStudent.value.id, {
      name,
      student_no: editForm.student_no.trim(),
      gender: editForm.gender,
      note: editForm.note.trim() || null,
    })
    message.success('已保存学生信息')
    editOpen.value = false
    editingStudent.value = null
    await loadRoster()
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    savingEdit.value = false
  }
}

function clearPendingDelete(): void {
  pendingDeleteId.value = ''
  if (deleteTimer !== undefined) {
    window.clearTimeout(deleteTimer)
    deleteTimer = undefined
  }
}

function requestDelete(student: Student): void {
  if (deletingId.value) {
    return
  }
  if (pendingDeleteId.value === student.id) {
    clearPendingDelete()
    void confirmDelete(student)
    return
  }
  clearPendingDelete()
  pendingDeleteId.value = student.id
  deleteTimer = window.setTimeout(clearPendingDelete, 3000)
}

async function confirmDelete(student: Student): Promise<void> {
  deletingId.value = student.id
  try {
    await deleteStudent(student.id, true)
    message.success(`${student.name} 已移入回收站，可恢复`)
    await loadRoster()
    if (recycleOpen.value) {
      await loadRecycle()
    }
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    deletingId.value = ''
  }
}

async function restore(student: Student): Promise<void> {
  if (restoringId.value) {
    return
  }
  restoringId.value = student.id
  try {
    await restoreStudent(student.id)
    message.success(`${student.name} 已恢复到名册`)
    await loadRoster()
    await loadRecycle()
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    restoringId.value = ''
  }
}

watch(
  () => props.classId,
  () => {
    search.value = ''
    recycleOpen.value = false
    recycle.value = null
    clearPendingDelete()
    void loadRoster()
  },
  { immediate: true },
)

watch(search, () => {
  if (searchTimer !== undefined) {
    window.clearTimeout(searchTimer)
  }
  searchTimer = window.setTimeout(() => {
    void loadRoster()
  }, 260)
})


onBeforeUnmount(() => {
  if (searchTimer !== undefined) {
    window.clearTimeout(searchTimer)
  }
  if (deleteTimer !== undefined) {
    window.clearTimeout(deleteTimer)
  }
})
</script>

<template>
  <section class="cls-page roster-panel">
    <div class="cls-card cls-card-pad">
      <div class="cls-panel-head">
        <div>
          <h2>学生名册</h2>
          <p>Excel 先预览后导入；删除需二次确认并进入回收站，学生信息可随时编辑。</p>
        </div>
        <div class="cls-chip-row">
          <span
            v-for="item in summary"
            :key="item.label"
            class="cls-chip"
            :class="item.tone"
          >
            {{ item.label }} <strong>{{ item.value }}</strong>
          </span>
        </div>
      </div>

      <div class="cls-toolbar">
        <div class="cls-toolbar-group search-group">
          <input
            v-model="search"
            class="cls-input roster-search"
            type="search"
            placeholder="搜索姓名或学号"
            aria-label="搜索学生"
          />
          <button
            type="button"
            class="cls-btn ghost small"
            :class="{ 'is-active': recycleOpen }"
            @click="toggleRecycle"
          >
            <AppIcon name="inbox" :size="16" />
            回收站（{{ roster?.recycle_count ?? 0 }}）
          </button>
        </div>
        <div class="cls-toolbar-group">
          <button type="button" class="cls-btn ghost" :disabled="downloading" @click="downloadTemplate">
            <AppIcon name="download" :size="16" />
            {{ downloading ? '下载中…' : '下载模板' }}
          </button>
          <button type="button" class="cls-btn primary import-btn" @click="openImport">
            <AppIcon name="plus" :size="16" />
            导入名册
          </button>
        </div>
      </div>

      <p v-if="loadError" class="cls-error" role="alert">
        <span>{{ loadError }}</span>
        <button type="button" class="cls-btn ghost small" @click="loadRoster">重试</button>
      </p>

      <div v-if="loading && !roster" class="cls-loading">正在读取学生名册…</div>

      <div v-else-if="roster && !roster.students.length" class="cls-empty">
        <strong>{{ search.trim() ? '没有匹配的学生' : '名册还是空的' }}</strong>
        <p v-if="search.trim()">试试更换关键词，或清空搜索框查看全部学生。</p>
        <p v-else>导入 Excel 名册后即可使用座位表、学生时间轴与班级周报。</p>
        <div v-if="!search.trim()" class="empty-actions">
          <button type="button" class="cls-btn primary import-btn" @click="openImport">
            <AppIcon name="plus" :size="16" />
            导入学生名册
          </button>
          <button type="button" class="cls-btn ghost" @click="downloadTemplate">下载名册模板</button>
        </div>
      </div>

      <div v-else-if="roster" class="cls-table-wrap">
        <table class="cls-table roster-table">
          <thead>
            <tr>
              <th>序号</th>
              <th>姓名</th>
              <th>学号</th>
              <th>性别</th>
              <th>座位</th>
              <th>备注</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(student, index) in roster.students" :key="student.id" class="student-row">
              <td class="num muted">{{ index + 1 }}</td>
              <td>
                <span class="student-name">
                  <span class="student-avatar" :class="student.gender === '女' ? 'girl' : 'boy'">
                    {{ student.name.slice(0, 1) }}
                  </span>
                  <button type="button" class="name-link" @click="openEdit(student)">
                    {{ student.name }}
                  </button>
                </span>
              </td>
              <td class="num">{{ student.student_no || '—' }}</td>
              <td>{{ student.gender || '—' }}</td>
              <td>{{ student.seat_label ? `座位 ${student.seat_label}` : '未安排' }}</td>
              <td class="note-cell">{{ student.note || '—' }}</td>
              <td>
                <div class="cls-row-actions">
                  <button type="button" class="cls-action-link" @click="openEdit(student)">编辑</button>
                  <button
                    type="button"
                    class="cls-action-link danger student-delete-btn"
                    :class="{ confirming: pendingDeleteId === student.id }"
                    :disabled="deletingId === student.id"
                    @click="requestDelete(student)"
                  >
                    {{
                      deletingId === student.id
                        ? '删除中…'
                        : pendingDeleteId === student.id
                          ? '确认删除'
                          : '删除'
                    }}
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <p class="panel-foot-note">
        删除后先进入回收站，不会直接永久删除；导入时系统会检测重复学生，并保留未映射的附加列。
      </p>
    </div>

    <div v-if="recycleOpen" class="cls-card cls-card-pad recycle-card">
      <div class="cls-panel-head">
        <div>
          <h2>回收站</h2>
          <p>已删除学生仍保留历史数据，恢复后会重新回到名册与座位安排。</p>
        </div>
        <button type="button" class="cls-btn ghost small" @click="recycleOpen = false">收起</button>
      </div>

      <div v-if="recycleLoading" class="cls-loading">正在读取回收站…</div>
      <div v-else-if="recycle && !recycle.students.length" class="cls-empty">
        <strong>回收站是空的</strong>
        <p>在名册中删除的学生会显示在这里，可随时恢复。</p>
      </div>
      <div v-else-if="recycle" class="recycle-list">
        <article v-for="student in recycle.students" :key="student.id" class="recycle-item">
          <div class="recycle-main">
            <span class="student-avatar" :class="student.gender === '女' ? 'girl' : 'boy'">
              {{ student.name.slice(0, 1) }}
            </span>
            <div>
              <strong>{{ student.name }}</strong>
              <p>
                <span v-if="student.student_no">学号 {{ student.student_no }}</span>
                <span v-if="student.gender">{{ student.gender }}</span>
                <span>删除于 {{ formatDateTime(student.deleted_at) }}</span>
              </p>
            </div>
          </div>
          <button
            type="button"
            class="cls-btn secondary small restore-btn"
            :disabled="restoringId === student.id"
            @click="restore(student)"
          >
            {{ restoringId === student.id ? '恢复中…' : '恢复' }}
          </button>
        </article>
      </div>
    </div>

    <RosterImportModal
      v-if="importOpen"
      :class-id="classId"
      @close="importOpen = false"
      @imported="handleImported"
    />

    <Teleport to="body">
      <div v-if="editOpen && editingStudent" class="cls-modal-layer" role="dialog" aria-modal="true" aria-label="编辑学生">
        <div class="cls-modal-backdrop" @click="closeEdit"></div>
        <form class="cls-modal narrow" @submit.prevent="submitEdit">
          <header class="cls-modal-head">
            <div>
              <h2>编辑学生信息</h2>
              <p>修改只作用于当前班级名册，不会改动原始 Excel。</p>
            </div>
            <button type="button" class="cls-modal-close" aria-label="关闭" @click="closeEdit">
              <AppIcon name="close" :size="17" />
            </button>
          </header>
          <div class="cls-modal-body">
            <div class="edit-grid">
              <label class="cls-field">
                <span>姓名</span>
                <input v-model="editForm.name" class="cls-input" type="text" maxlength="80" />
              </label>
              <label class="cls-field">
                <span>学号</span>
                <input v-model="editForm.student_no" class="cls-input" type="text" maxlength="40" />
              </label>
              <label class="cls-field">
                <span>性别</span>
                <select v-model="editForm.gender" class="cls-select">
                  <option value="男">男</option>
                  <option value="女">女</option>
                  <option value="">未填写</option>
                </select>
              </label>
            </div>
            <label class="cls-field note-field">
              <span>备注</span>
              <textarea
                v-model="editForm.note"
                class="cls-textarea"
                rows="3"
                placeholder="例如：学习委员、需要关注坐姿等"
              ></textarea>
            </label>
          </div>
          <footer class="cls-modal-foot">
            <button type="button" class="cls-btn ghost" :disabled="savingEdit" @click="closeEdit">取消</button>
            <button type="submit" class="cls-btn primary" :disabled="savingEdit">
              {{ savingEdit ? '保存中…' : '保存修改' }}
            </button>
          </footer>
        </form>
      </div>
    </Teleport>
  </section>
</template>

<style scoped>
.roster-panel {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.search-group {
  flex: 1 1 300px;
}

.roster-search {
  width: min(300px, 100%);
}

.cls-btn.is-active {
  border-color: var(--color-primary-2);
  background: var(--color-primary-soft);
  color: var(--color-primary);
}

.empty-actions {
  display: flex;
  justify-content: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 14px;
}

.roster-table {
  min-width: 800px;
}

.student-row td {
  height: 54px;
}

.student-name {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.student-avatar {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border-radius: 10px;
  font-size: 14px;
  font-weight: 700;
  flex: none;
}

.student-avatar.boy {
  background: #dfeaf1;
  color: #355c76;
}

.student-avatar.girl {
  background: #f2e2de;
  color: #81483e;
}

.name-link {
  padding: 2px 3px;
  border: 0;
  border-radius: 6px;
  background: transparent;
  color: var(--color-ink);
  font-size: 15px;
  font-weight: 700;
  text-align: left;
}

.name-link:hover {
  background: var(--color-primary-soft);
  color: var(--color-primary);
}

.note-cell {
  max-width: 240px;
  color: var(--color-muted);
  font-size: 14px;
  line-height: 1.45;
}

.panel-foot-note {
  margin-top: 10px;
  color: var(--color-muted-2);
  font-size: 13.5px;
  line-height: 1.5;
}

.recycle-card {
  background: linear-gradient(160deg, rgba(255, 253, 248, 0.92), rgba(246, 239, 226, 0.86));
}

.recycle-list {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
  gap: 10px;
}

.recycle-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 11px 12px;
  border: 1px solid var(--color-line);
  border-radius: 12px;
  background: rgba(255, 253, 248, 0.8);
}

.recycle-main {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.recycle-main strong {
  display: block;
  font-size: 15px;
  line-height: 1.35;
}

.recycle-main p {
  display: flex;
  flex-wrap: wrap;
  gap: 2px 9px;
  margin-top: 2px;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.4;
}

.edit-grid {
  display: grid;
  grid-template-columns: 1.2fr 1fr 0.8fr;
  gap: 11px;
}

.note-field {
  margin-top: 11px;
}

@media (max-width: 720px) {
  .edit-grid {
    grid-template-columns: 1fr;
  }
  .recycle-list {
    grid-template-columns: 1fr;
  }
}
</style>
