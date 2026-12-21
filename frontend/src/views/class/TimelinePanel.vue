<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'

import AppIcon from '../../components/AppIcon.vue'
import StudentDrawer from '../../components/StudentDrawer.vue'
import { fetchRoster, type RosterList } from '../../api/classroom'
import { errorMessage } from './class-utils'

const props = defineProps<{
  classId: string
}>()

const emit = defineEmits<{
  (event: 'go-roster'): void
}>()

const roster = ref<RosterList | null>(null)
const loading = ref(true)
const loadError = ref('')
const search = ref('')
const genderFilter = ref<'all' | '男' | '女'>('all')
const selectedStudentId = ref('')

let searchTimer: number | undefined

const filteredStudents = computed(() => {
  const list = roster.value?.students ?? []
  if (genderFilter.value === 'all') {
    return list
  }
  return list.filter((student) => student.gender === genderFilter.value)
})

async function loadRoster(): Promise<void> {
  if (!props.classId) {
    return
  }
  loading.value = true
  loadError.value = ''
  try {
    roster.value = await fetchRoster(props.classId, search.value)
  } catch (error) {
    loadError.value = errorMessage(error)
  } finally {
    loading.value = false
  }
}

function openStudent(studentId: string): void {
  selectedStudentId.value = studentId
}

function closeDrawer(): void {
  selectedStudentId.value = ''
}

function handleChanged(): void {
  void loadRoster()
}

watch(
  () => props.classId,
  () => {
    search.value = ''
    genderFilter.value = 'all'
    selectedStudentId.value = ''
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
})
</script>

<template>
  <section class="cls-page timeline-panel">
    <div class="cls-card cls-card-pad">
      <div class="cls-panel-head">
        <div>
          <h2>学生时间轴</h2>
          <p>选择学生后在右侧抽屉查看档案与时间轴，不需要跳转新页面。</p>
        </div>
        <div class="cls-chip-row">
          <span class="cls-chip primary">在册 <strong>{{ roster?.active_count ?? 0 }}</strong></span>
          <span class="cls-chip">男生 <strong>{{ roster?.male_count ?? 0 }}</strong></span>
          <span class="cls-chip">女生 <strong>{{ roster?.female_count ?? 0 }}</strong></span>
        </div>
      </div>

      <div class="cls-toolbar">
        <div class="cls-toolbar-group timeline-tools">
          <input
            v-model="search"
            class="cls-input student-search"
            type="search"
            placeholder="搜索姓名或学号"
            aria-label="搜索学生"
          />
          <div class="cls-segmented" role="group" aria-label="按性别筛选">
            <button
              v-for="item in [
                { value: 'all', label: '全部' },
                { value: '男', label: '男生' },
                { value: '女', label: '女生' },
              ]"
              :key="item.value"
              type="button"
              :class="{ active: genderFilter === item.value }"
              @click="genderFilter = item.value as 'all' | '男' | '女'"
            >
              {{ item.label }}
            </button>
          </div>
        </div>
        <span class="view-note">点击学生卡片打开抽屉档案</span>
      </div>

      <p v-if="loadError" class="cls-error" role="alert">
        <span>{{ loadError }}</span>
        <button type="button" class="cls-btn ghost small" @click="loadRoster">重试</button>
      </p>

      <div v-if="loading && !roster" class="cls-loading">正在读取学生列表…</div>

      <div v-else-if="roster && !roster.students.length" class="cls-empty">
        <strong>还没有学生可以查看</strong>
        <p>先导入学生名册，再打开学生时间轴记录成绩、表现、作业与活动。</p>
        <button type="button" class="cls-btn primary empty-btn" @click="emit('go-roster')">
          去导入名册
        </button>
      </div>

      <div v-else-if="roster && !filteredStudents.length" class="cls-empty">
        <strong>没有符合条件的学生</strong>
        <p>试试切换性别筛选，或清空搜索关键词。</p>
      </div>

      <div v-else class="student-grid">
        <article
          v-for="student in filteredStudents"
          :key="student.id"
          class="student-card"
          role="button"
          tabindex="0"
          @click="openStudent(student.id)"
          @keydown.enter="openStudent(student.id)"
          @keydown.space.prevent="openStudent(student.id)"
        >
          <div class="student-card-head">
            <span class="timeline-avatar" :class="student.gender === '女' ? 'girl' : 'boy'">
              {{ student.name.slice(0, 1) }}
            </span>
            <div class="student-card-title">
              <h3>{{ student.name }}</h3>
              <p>
                <span v-if="student.student_no">学号 {{ student.student_no }}</span>
                <span v-if="student.gender">{{ student.gender }}</span>
              </p>
            </div>
            <span class="cls-tag" :class="student.seat_label ? 'primary' : 'muted'">
              {{ student.seat_label ? `座位 ${student.seat_label}` : '未排座' }}
            </span>
          </div>
          <p class="student-note">{{ student.note || '暂无备注，点击打开时间轴补充记录。' }}</p>
          <div class="student-card-foot">
            <span>查看档案与时间轴</span>
            <span class="open-link">打开抽屉 →</span>
          </div>
        </article>
      </div>
    </div>

    <StudentDrawer
      v-if="selectedStudentId"
      :student-id="selectedStudentId"
      :class-id="classId"
      @close="closeDrawer"
      @changed="handleChanged"
    />
  </section>
</template>

<style scoped>
.timeline-tools {
  flex: 1 1 360px;
}

.student-search {
  width: min(280px, 100%);
}

.view-note {
  color: var(--color-muted);
  font-size: 14px;
}

.empty-btn {
  margin-top: 14px;
}

.student-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: 12px;
}

.student-card {
  display: flex;
  flex-direction: column;
  min-height: 164px;
  padding: 14px 15px 12px;
  border: 1px solid var(--color-line);
  border-radius: 15px;
  background: rgba(255, 253, 248, 0.8);
  cursor: pointer;
  transition:
    transform var(--motion-fast) var(--ease-out),
    border-color var(--motion-fast) var(--ease-out),
    box-shadow var(--motion-fast) var(--ease-out);
}

.student-card:hover {
  transform: translateY(-2px);
  border-color: #cdbfa8;
  box-shadow: var(--shadow-soft);
}

.student-card:focus-visible {
  outline: 2px solid var(--color-primary-2);
  outline-offset: 2px;
}

.student-card-head {
  display: flex;
  align-items: center;
  gap: 10px;
}

.timeline-avatar {
  display: grid;
  place-items: center;
  width: 40px;
  height: 40px;
  border-radius: 12px;
  font-size: 17px;
  font-weight: 700;
  flex: none;
}

.timeline-avatar.boy {
  background: #dfeaf1;
  color: #355c76;
}

.timeline-avatar.girl {
  background: #f2e2de;
  color: #81483e;
}

.student-card-title {
  min-width: 0;
  flex: 1;
}

.student-card-title h3 {
  font-size: 17px;
  line-height: 1.3;
}

.student-card-title p {
  display: flex;
  flex-wrap: wrap;
  gap: 2px 8px;
  margin-top: 2px;
  color: var(--color-muted);
  font-size: 13.5px;
}

.student-note {
  flex: 1;
  margin-top: 11px;
  color: var(--color-muted);
  font-size: 15px;
  line-height: 1.55;
  display: -webkit-box;
  overflow: hidden;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.student-card-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 10px;
  padding-top: 9px;
  border-top: 1px solid var(--color-line-soft);
  color: var(--color-muted-2);
  font-size: 14px;
}

.open-link {
  color: var(--color-primary);
  font-weight: 700;
}
</style>
