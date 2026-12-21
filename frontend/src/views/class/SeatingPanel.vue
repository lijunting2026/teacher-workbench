<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useMessage } from 'naive-ui'

import AppIcon from '../../components/AppIcon.vue'
import {
  fetchSeating,
  moveSeat,
  updateSeatingLayout,
  type SeatingData,
  type SeatCell,
  type SeatingLayoutUpdate,
} from '../../api/classroom'
import { errorMessage, formatDate, formatDateTime, todayIso } from './class-utils'

interface SeatPosition {
  row: number
  col: number
}

const props = defineProps<{
  classId: string
}>()

const emit = defineEmits<{
  (event: 'go-roster'): void
  (event: 'changed'): void
}>()

const message = useMessage()
const seating = ref<SeatingData | null>(null)
const loading = ref(true)
const loadError = ref('')
const busy = ref(false)
const selectedSeat = ref<SeatPosition | null>(null)
const dragSource = ref<SeatPosition | null>(null)
const dropTargetKey = ref('')
const printOpen = ref(false)
const projectorOpen = ref(false)
const projectorRef = ref<HTMLElement | null>(null)
const printFrameRef = ref<HTMLElement | null>(null)
const printZoom = ref(1)

const layoutDraft = reactive({
  rows: 7,
  cols: 8,
  aisle_every: 0,
  podium_position: 'front',
  show_student_no: false,
  show_seat_no: true,
  print_orientation: 'landscape',
  print_margin_mm: 12,
})

let printStyleElement: HTMLStyleElement | null = null

const layout = computed(() => seating.value?.layout ?? null)
const orientation = computed(() => layout.value?.print_orientation ?? 'landscape')
const isPortrait = computed(() => orientation.value === 'portrait')

const rowList = computed(() => {
  const current = seating.value
  const currentLayout = layout.value
  if (!current || !currentLayout) {
    return []
  }
  const rows: SeatCell[][] = []
  for (let row = 1; row <= currentLayout.rows; row += 1) {
    rows.push(
      current.cells
        .filter((cell) => cell.row === row)
        .sort((a, b) => a.col - b.col),
    )
  }
  return rows
})

const layoutDirty = computed(() => {
  const saved = layout.value
  if (!saved) {
    return false
  }
  return (
    layoutDraft.rows !== saved.rows ||
    layoutDraft.cols !== saved.cols ||
    layoutDraft.aisle_every !== saved.aisle_every ||
    layoutDraft.podium_position !== saved.podium_position ||
    layoutDraft.show_student_no !== saved.show_student_no ||
    layoutDraft.show_seat_no !== saved.show_seat_no ||
    layoutDraft.print_orientation !== saved.print_orientation ||
    layoutDraft.print_margin_mm !== saved.print_margin_mm
  )
})

function visualNameUnits(name: string): number {
  return Math.max(
    1,
    Array.from(name).reduce((total, char) => {
      if (char === ' ') {
        return total + 0.35
      }
      return total + (/[\x00-\x7f]/.test(char) ? 0.62 : 1)
    }, 0),
  )
}

const maxNameUnits = computed(() => {
  const names = (seating.value?.cells ?? [])
    .map((cell) => cell.student?.name ?? '')
    .filter((name) => name.length > 0)
  return names.reduce((longest, name) => Math.max(longest, visualNameUnits(name)), 1)
})

const printSheetStyle = computed<Record<string, string>>(() => {
  const current = seating.value
  const currentLayout = layout.value
  if (!current || !currentLayout) {
    return { '--print-pad': '12mm', '--print-font': '12pt' }
  }
  const portrait = currentLayout.print_orientation === 'portrait'
  const widthMm = portrait ? 210 : 297
  const heightMm = portrait ? 297 : 210
  const margin = Math.max(10, currentLayout.print_margin_mm)
  const aisleCount =
    currentLayout.aisle_every > 0
      ? Math.floor((currentLayout.cols - 1) / currentLayout.aisle_every)
      : 0
  const rowGaps = Math.max(0, currentLayout.cols + aisleCount - 1) * 1.5 + aisleCount * 4
  const usableWidth = widthMm - margin * 2 - 2 - rowGaps
  const usableHeight = heightMm - margin * 2 - 18 - Math.max(0, currentLayout.rows - 1) * 1.8
  const cellWidth = usableWidth / Math.max(1, currentLayout.cols)
  const cellHeight = usableHeight / Math.max(1, currentLayout.rows)
  const fontMm = Math.min((cellWidth - 2.6) / maxNameUnits.value, cellHeight * 0.42)
  const fontPt = Math.max(3.5, Math.min(18, fontMm * 2.8346))
  return {
    '--print-pad': `${margin}mm`,
    '--print-font': `${fontPt.toFixed(2)}pt`,
  }
})

const projectorStyle = computed<Record<string, string>>(() => ({
  '--p-cols': String(layout.value?.cols ?? 8),
  '--p-rows': String(layout.value?.rows ?? 7),
  '--p-name-cols': String(Math.max(1, (layout.value?.cols ?? 8) * maxNameUnits.value)),
}))

const printMeta = computed(() => {
  const current = seating.value
  const currentLayout = layout.value
  if (!current || !currentLayout) {
    return ''
  }
  return `${current.student_count} 人 · ${currentLayout.rows} 排 × ${currentLayout.cols} 列 · ${
    currentLayout.print_orientation === 'portrait' ? 'A4 纵向' : 'A4 横向'
  } · 页边距 ${currentLayout.print_margin_mm}mm`
})

const recentLogs = computed(() => seating.value?.logs.slice(0, 5) ?? [])

function seatKey(cell: SeatPosition): string {
  return `${cell.row}-${cell.col}`
}

function sameSeat(first: SeatPosition | null, second: SeatPosition | null): boolean {
  return Boolean(first && second && first.row === second.row && first.col === second.col)
}

function isSelected(cell: SeatCell): boolean {
  return sameSeat(selectedSeat.value, { row: cell.row, col: cell.col })
}

function isDropTarget(cell: SeatCell): boolean {
  return dropTargetKey.value === seatKey(cell)
}

function shouldAisle(cell: SeatCell): boolean {
  const currentLayout = layout.value
  if (!currentLayout || currentLayout.aisle_every <= 0) {
    return false
  }
  return cell.col % currentLayout.aisle_every === 0 && cell.col < currentLayout.cols
}

function logActionLabel(action: string): string {
  const labels: Record<string, string> = {
    swap: '换座',
    move: '移动',
    layout: '布局',
    delete: '删除',
    restore: '恢复',
  }
  return labels[action] ?? action
}

function syncDraft(data: SeatingData): void {
  layoutDraft.rows = data.layout.rows
  layoutDraft.cols = data.layout.cols
  layoutDraft.aisle_every = data.layout.aisle_every
  layoutDraft.podium_position = data.layout.podium_position
  layoutDraft.show_student_no = data.layout.show_student_no
  layoutDraft.show_seat_no = data.layout.show_seat_no
  layoutDraft.print_orientation = data.layout.print_orientation
  layoutDraft.print_margin_mm = data.layout.print_margin_mm
}

async function loadSeating(): Promise<void> {
  if (!props.classId) {
    return
  }
  loading.value = true
  loadError.value = ''
  selectedSeat.value = null
  try {
    const data = await fetchSeating(props.classId)
    seating.value = data
    syncDraft(data)
  } catch (error) {
    loadError.value = errorMessage(error)
  } finally {
    loading.value = false
  }
}

function ensurePrintStyle(): HTMLStyleElement {
  if (!printStyleElement) {
    printStyleElement = document.createElement('style')
    printStyleElement.id = 'seating-print-page-style'
    document.head.appendChild(printStyleElement)
  }
  return printStyleElement
}

function updatePrintPageStyle(targetOrientation: string): void {
  const style = ensurePrintStyle()
  style.textContent = `@page { size: A4 ${targetOrientation === 'portrait' ? 'portrait' : 'landscape'}; margin: 0; }`
}

function applyLayout(): void {
  const current = seating.value
  if (!current || busy.value) {
    return
  }
  if (!Number.isFinite(layoutDraft.rows) || !Number.isFinite(layoutDraft.cols)) {
    message.info('行列数需要填写数字')
    return
  }
  if (layoutDraft.rows < 1 || layoutDraft.cols < 1 || layoutDraft.rows > 15 || layoutDraft.cols > 15) {
    message.info('行列数范围为 1—15')
    return
  }
  if (layoutDraft.rows * layoutDraft.cols < current.student_count) {
    message.info(`当前 ${current.student_count} 名学生，至少需要 ${current.student_count} 个座位`)
    return
  }
  if (layoutDraft.print_margin_mm < 10 || layoutDraft.print_margin_mm > 25) {
    message.info('打印页边距范围为 10—25mm')
    return
  }

  const payload: SeatingLayoutUpdate = {
    rows: layoutDraft.rows,
    cols: layoutDraft.cols,
    aisle_every: layoutDraft.aisle_every,
    podium_position: layoutDraft.podium_position,
    show_student_no: layoutDraft.show_student_no,
    show_seat_no: layoutDraft.show_seat_no,
    print_orientation: layoutDraft.print_orientation,
    print_margin_mm: layoutDraft.print_margin_mm,
  }

  busy.value = true
  void updateSeatingLayout(props.classId, payload)
    .then((data) => {
      seating.value = data
      syncDraft(data)
      selectedSeat.value = null
      if (printOpen.value) {
        updatePrintPageStyle(data.layout.print_orientation)
      }
      message.success('座位布局与打印设置已保存')
      emit('changed')
    })
    .catch((error) => {
      message.error(errorMessage(error))
      syncDraft(current)
    })
    .finally(() => {
      busy.value = false
    })
}

function performMove(source: SeatPosition, target: SeatPosition): void {
  if (busy.value || sameSeat(source, target)) {
    selectedSeat.value = null
    dragSource.value = null
    dropTargetKey.value = ''
    return
  }
  busy.value = true
  dragSource.value = null
  dropTargetKey.value = ''
  void moveSeat(props.classId, {
    source_row: source.row,
    source_col: source.col,
    target_row: target.row,
    target_col: target.col,
  })
    .then((data) => {
      seating.value = data
      syncDraft(data)
      selectedSeat.value = null
      message.success('座位已调整，已记入调座日志')
      emit('changed')
    })
    .catch((error) => {
      selectedSeat.value = null
      message.error(errorMessage(error))
    })
    .finally(() => {
      busy.value = false
    })
}

function handleSeatClick(cell: SeatCell): void {
  if (busy.value) {
    return
  }
  const position = { row: cell.row, col: cell.col }
  if (selectedSeat.value) {
    if (sameSeat(selectedSeat.value, position)) {
      selectedSeat.value = null
      return
    }
    const source = selectedSeat.value
    selectedSeat.value = null
    performMove(source, position)
    return
  }
  if (cell.student) {
    selectedSeat.value = position
  }
}

function handleDragStart(cell: SeatCell, event: DragEvent): void {
  if (!cell.student || busy.value) {
    event.preventDefault()
    return
  }
  const position = { row: cell.row, col: cell.col }
  dragSource.value = position
  selectedSeat.value = position
  if (event.dataTransfer) {
    event.dataTransfer.effectAllowed = 'move'
    event.dataTransfer.setData('text/plain', JSON.stringify(position))
  }
}

function handleDragOver(cell: SeatCell, event: DragEvent): void {
  if (!dragSource.value || busy.value) {
    return
  }
  const target = { row: cell.row, col: cell.col }
  if (sameSeat(dragSource.value, target)) {
    return
  }
  event.preventDefault()
  if (event.dataTransfer) {
    event.dataTransfer.dropEffect = 'move'
  }
  dropTargetKey.value = seatKey(target)
}

function handleDrop(cell: SeatCell, event: DragEvent): void {
  event.preventDefault()
  let source = dragSource.value
  if (!source && event.dataTransfer) {
    try {
      const parsed = JSON.parse(event.dataTransfer.getData('text/plain')) as SeatPosition
      if (parsed && parsed.row && parsed.col) {
        source = { row: parsed.row, col: parsed.col }
      }
    } catch {
      source = null
    }
  }
  dragSource.value = null
  dropTargetKey.value = ''
  if (!source) {
    return
  }
  performMove(source, { row: cell.row, col: cell.col })
}

function handleDragEnd(): void {
  dragSource.value = null
  dropTargetKey.value = ''
}

function openPrint(): void {
  if (!seating.value) {
    return
  }
  updatePrintPageStyle(seating.value.layout.print_orientation)
  printOpen.value = true
  void nextTick(updatePrintZoom)
}

function updatePrintZoom(): void {
  const frame = printFrameRef.value
  if (!frame) {
    return
  }
  const portrait = isPortrait.value
  const sheetWidth = ((portrait ? 210 : 297) * 96) / 25.4
  const sheetHeight = ((portrait ? 297 : 210) * 96) / 25.4
  const availableWidth = Math.max(120, frame.clientWidth - 44)
  const availableHeight = Math.max(120, frame.clientHeight - 44)
  const scale = Math.min(availableWidth / sheetWidth, availableHeight / sheetHeight, 1.15)
  printZoom.value = Math.max(0.2, Number(scale.toFixed(4)))
}

function closePrint(): void {
  printOpen.value = false
}

function setOrientation(nextOrientation: 'landscape' | 'portrait'): void {
  if (!seating.value || busy.value || seating.value.layout.print_orientation === nextOrientation) {
    return
  }
  busy.value = true
  void updateSeatingLayout(props.classId, { print_orientation: nextOrientation })
    .then((data) => {
      seating.value = data
      syncDraft(data)
      updatePrintPageStyle(nextOrientation)
      message.success(nextOrientation === 'portrait' ? '已切换为 A4 纵向' : '已切换为 A4 横向')
      emit('changed')
    })
    .catch((error) => {
      message.error(errorMessage(error))
    })
    .finally(() => {
      busy.value = false
    })
}

function printNow(): void {
  if (!seating.value) {
    return
  }
  updatePrintPageStyle(seating.value.layout.print_orientation)
  window.print()
}

async function openProjector(): Promise<void> {
  if (!seating.value) {
    return
  }
  projectorOpen.value = true
  await nextTick()
  try {
    if (projectorRef.value?.requestFullscreen) {
      await projectorRef.value.requestFullscreen()
    }
  } catch {
    // 浏览器不允许全屏时仍保留覆盖整个窗口的投屏层
  }
}

async function closeProjector(): Promise<void> {
  if (document.fullscreenElement) {
    try {
      await document.exitFullscreen()
    } catch {
      // 忽略退出全屏异常
    }
  }
  projectorOpen.value = false
}

function handleFullscreenChange(): void {
  if (!document.fullscreenElement && projectorOpen.value) {
    projectorOpen.value = false
  }
}

function handleKeydown(event: KeyboardEvent): void {
  if (event.key !== 'Escape') {
    return
  }
  if (projectorOpen.value) {
    void closeProjector()
    return
  }
  if (printOpen.value) {
    closePrint()
    return
  }
  if (selectedSeat.value) {
    selectedSeat.value = null
  }
}

watch(
  () => props.classId,
  () => {
    printOpen.value = false
    projectorOpen.value = false
    void loadSeating()
  },
  { immediate: true },
)

watch([printOpen, isPortrait], async ([isOpen]) => {
  if (!isOpen) {
    return
  }
  await nextTick()
  updatePrintZoom()
})

onMounted(() => {
  document.addEventListener('fullscreenchange', handleFullscreenChange)
  document.addEventListener('keydown', handleKeydown)
  window.addEventListener('resize', updatePrintZoom)
})

onBeforeUnmount(() => {
  document.removeEventListener('fullscreenchange', handleFullscreenChange)
  document.removeEventListener('keydown', handleKeydown)
  window.removeEventListener('resize', updatePrintZoom)
  if (document.fullscreenElement) {
    void document.exitFullscreen().catch(() => undefined)
  }
  if (printStyleElement) {
    printStyleElement.remove()
    printStyleElement = null
  }
})
</script>

<template>
  <section class="cls-page seating-page">
    <div class="cls-card cls-card-pad">
      <div class="cls-panel-head">
        <div>
          <h2>座位表</h2>
          <p>拖动或点选换座；所有座位保证在单页 A4 内完成预览和打印，不跨页、不裁切。</p>
        </div>
        <div v-if="seating" class="cls-chip-row">
          <span class="cls-chip primary">学生 <strong>{{ seating.student_count }}</strong></span>
          <span class="cls-chip">座位 <strong>{{ seating.seat_count }}</strong></span>
          <span class="cls-chip" :class="seating.unseated_count ? 'danger' : ''">
            未入座 <strong>{{ seating.unseated_count }}</strong>
          </span>
          <span class="cls-chip">{{ isPortrait ? 'A4 纵向' : 'A4 横向' }}</span>
        </div>
      </div>

      <div class="cls-toolbar">
        <div class="cls-toolbar-group">
          <span class="toolbar-hint">
            {{ selectedSeat ? `已选中第 ${selectedSeat.row} 排第 ${selectedSeat.col} 列，请点击目标座位` : '拖动学生换位，或先点一个座位再点目标座位' }}
          </span>
        </div>
        <div class="cls-toolbar-group">
          <button
            type="button"
            class="cls-btn ghost print-preview-btn"
            :disabled="!seating || busy"
            @click="openPrint"
          >
            <AppIcon name="print" :size="17" />
            打印预览
          </button>
          <button
            type="button"
            class="cls-btn primary projector-btn"
            :disabled="!seating || busy"
            @click="openProjector"
          >
            <AppIcon name="projector" :size="17" />
            课堂投屏
          </button>
        </div>
      </div>

      <p v-if="loadError" class="cls-error" role="alert">
        <span>{{ loadError }}</span>
        <button type="button" class="cls-btn ghost small" @click="loadSeating">重试</button>
      </p>

      <div v-if="loading && !seating" class="cls-loading">正在读取座位表…</div>

      <div v-else-if="seating && !seating.student_count" class="cls-empty">
        <strong>还没有学生可以排座</strong>
        <p>先导入学生名册，系统会自动生成座位表，再按需要调整行列、过道或讲台方向。</p>
        <button type="button" class="cls-btn primary empty-btn" @click="emit('go-roster')">
          去导入名册
        </button>
      </div>

      <template v-else-if="seating && layout">
        <section class="layout-card">
          <div class="layout-head">
            <div>
              <h3>布局与打印设置</h3>
              <p>修改后点击“应用布局”；座位表始终全部排在同一页内。</p>
            </div>
            <span v-if="layoutDirty" class="cls-tag accent">有未应用修改</span>
          </div>

          <div class="layout-grid">
            <label class="mini-field">
              <span>行数</span>
              <input v-model.number="layoutDraft.rows" class="cls-input small layout-rows-input" type="number" min="1" max="15" />
            </label>
            <label class="mini-field">
              <span>列数</span>
              <input v-model.number="layoutDraft.cols" class="cls-input small layout-cols-input" type="number" min="1" max="15" />
            </label>
            <label class="mini-field">
              <span>过道间隔（每 N 列）</span>
              <input v-model.number="layoutDraft.aisle_every" class="cls-input small layout-aisle-input" type="number" min="0" max="8" />
            </label>
            <label class="mini-field">
              <span>讲台位置</span>
              <select v-model="layoutDraft.podium_position" class="cls-select small layout-podium-select">
                <option value="front">上方（前面）</option>
                <option value="back">下方（后面）</option>
                <option value="left">左侧</option>
                <option value="right">右侧</option>
              </select>
            </label>
            <label class="mini-field">
              <span>A4 方向</span>
              <select v-model="layoutDraft.print_orientation" class="cls-select small orientation-select">
                <option value="landscape">A4 横向</option>
                <option value="portrait">A4 纵向</option>
              </select>
            </label>
            <label class="mini-field">
              <span>页边距（10—25mm）</span>
              <input
                v-model.number="layoutDraft.print_margin_mm"
                class="cls-input small margin-input"
                type="number"
                min="10"
                max="25"
              />
            </label>
            <label class="check-field">
              <input v-model="layoutDraft.show_student_no" class="show-student-no" type="checkbox" />
              <span>显示学号</span>
            </label>
            <label class="check-field">
              <input v-model="layoutDraft.show_seat_no" class="show-seat-no" type="checkbox" />
              <span>显示座位号</span>
            </label>
            <button
              type="button"
              class="cls-btn primary small apply-layout-btn"
              :disabled="busy || !layoutDirty"
              @click="applyLayout"
            >
              {{ busy ? '保存中…' : '应用布局' }}
            </button>
          </div>
        </section>

        <div class="stage-wrap">
          <div class="stage" :class="`podium-${layout.podium_position}`">
            <div v-if="layout.podium_position === 'front'" class="stage-podium">讲台</div>
            <div class="stage-main">
              <div v-if="layout.podium_position === 'left'" class="stage-podium side">讲台</div>
              <div class="seat-grid">
                <div v-for="(row, rowIndex) in rowList" :key="rowIndex" class="seat-row">
                  <template v-for="cell in row" :key="cell.seat_label">
                    <button
                      type="button"
                      class="seat-cell"
                      :class="{
                        'is-occupied': Boolean(cell.student),
                        'is-empty': !cell.student,
                        'is-selected': isSelected(cell),
                        'is-drop-target': isDropTarget(cell),
                      }"
                      :draggable="Boolean(cell.student) && !busy"
                      :data-row="cell.row"
                      :data-col="cell.col"
                      :data-name="cell.student?.name ?? ''"
                      :aria-label="cell.student ? `${cell.seat_label} ${cell.student.name}` : `${cell.seat_label} 空座`"
                      @click="handleSeatClick(cell)"
                      @dragstart="handleDragStart(cell, $event)"
                      @dragover="handleDragOver(cell, $event)"
                      @drop="handleDrop(cell, $event)"
                      @dragend="handleDragEnd"
                    >
                      <span v-if="layout.show_seat_no" class="seat-no">{{ cell.seat_label }}</span>
                      <template v-if="cell.student">
                        <strong class="seat-name">{{ cell.student.name }}</strong>
                        <small v-if="layout.show_student_no && cell.student.student_no" class="seat-student-no">
                          {{ cell.student.student_no }}
                        </small>
                      </template>
                      <span v-else class="seat-empty-text">空座</span>
                    </button>
                    <span v-if="shouldAisle(cell)" class="stage-aisle" aria-hidden="true"></span>
                  </template>
                </div>
              </div>
              <div v-if="layout.podium_position === 'right'" class="stage-podium side">讲台</div>
            </div>
            <div v-if="layout.podium_position === 'back'" class="stage-podium">讲台</div>
          </div>
          <p class="stage-hint">
            提示：拖动有学生的座位到目标座位即可换位；空座也可以作为目标。每次换座、移动和布局调整都会保留最近日志。
          </p>
        </div>

        <section v-if="recentLogs.length" class="seat-log-card">
          <div class="log-head">
            <h3>最近调座日志</h3>
            <span>最近 {{ recentLogs.length }} 条</span>
          </div>
          <ul class="log-list">
            <li v-for="log in recentLogs" :key="log.id" class="seat-log-item">
              <span class="cls-tag primary">{{ logActionLabel(log.action) }}</span>
              <span class="log-note">{{ log.note }}</span>
              <time>{{ formatDateTime(log.created_at) }}</time>
            </li>
          </ul>
        </section>
      </template>
    </div>

    <Teleport to="body">
      <div
        v-if="printOpen && seating && layout"
        class="print-layer"
        role="dialog"
        aria-modal="true"
        aria-label="座位表打印预览"
      >
        <div class="print-toolbar">
          <div class="print-toolbar-title">
            <strong>打印预览 · {{ seating.class_name }}座位表</strong>
            <span>{{ printMeta }} · 全部 {{ seating.seat_count }} 个座位在同一页</span>
          </div>
          <div class="print-toolbar-actions">
            <div class="cls-segmented" role="group" aria-label="A4 方向">
              <button
                type="button"
                class="orientation-landscape-btn"
                :class="{ active: !isPortrait }"
                :disabled="busy"
                @click="setOrientation('landscape')"
              >
                A4 横向
              </button>
              <button
                type="button"
                class="orientation-portrait-btn"
                :class="{ active: isPortrait }"
                :disabled="busy"
                @click="setOrientation('portrait')"
              >
                A4 纵向
              </button>
            </div>
            <button type="button" class="cls-btn primary print-now-btn" @click="printNow">
              <AppIcon name="print" :size="16" />
              打印
            </button>
            <button type="button" class="cls-btn ghost" @click="closePrint">关闭</button>
          </div>
        </div>

        <div ref="printFrameRef" class="print-sheet-frame">
          <article class="print-sheet" :class="{ portrait: isPortrait }" :style="[printSheetStyle, { zoom: printZoom }]">
            <header class="print-sheet-head">
              <h2>{{ seating.class_name }}座位表</h2>
              <span>{{ seating.student_count }} 人 · {{ layout.rows }} 排 × {{ layout.cols }} 列 · {{ formatDate(todayIso()) }}</span>
            </header>
            <div class="print-stage" :class="`podium-${layout.podium_position}`">
              <div v-if="layout.podium_position === 'front'" class="print-podium">讲 台</div>
              <div class="print-side-stage">
                <div v-if="layout.podium_position === 'left'" class="print-side-podium">讲台</div>
                <div class="print-grid">
                  <div v-for="(row, rowIndex) in rowList" :key="rowIndex" class="print-row">
                    <template v-for="cell in row" :key="cell.seat_label">
                      <div class="print-seat" :class="{ 'is-empty': !cell.student }">
                        {{ cell.student?.name ?? '' }}
                      </div>
                      <span v-if="shouldAisle(cell)" class="print-aisle" aria-hidden="true"></span>
                    </template>
                  </div>
                </div>
                <div v-if="layout.podium_position === 'right'" class="print-side-podium">讲台</div>
              </div>
              <div v-if="layout.podium_position === 'back'" class="print-podium">讲 台</div>
            </div>
          </article>
        </div>
      </div>
    </Teleport>

    <Teleport to="body">
      <div
        v-if="projectorOpen && seating && layout"
        ref="projectorRef"
        class="projection-layer"
        role="dialog"
        aria-modal="true"
        aria-label="课堂投屏座位表"
        :style="projectorStyle"
      >
        <header class="projection-top">
          <div>
            <h2>{{ seating.class_name }} · 座位表</h2>
            <span>{{ seating.student_count }} 人 · {{ layout.rows }} 排 × {{ layout.cols }} 列</span>
          </div>
          <button type="button" class="projection-exit" @click="closeProjector">
            退出投屏（Esc）
          </button>
        </header>
        <div class="projection-stage" :class="`podium-${layout.podium_position}`">
          <div v-if="layout.podium_position === 'front'" class="projection-podium">讲台</div>
          <div class="projection-main">
            <div v-if="layout.podium_position === 'left'" class="projection-podium side">讲台</div>
            <div class="projection-grid">
              <div v-for="(row, rowIndex) in rowList" :key="rowIndex" class="projection-row">
                <template v-for="cell in row" :key="cell.seat_label">
                  <div
                    class="projection-seat"
                    :class="{ 'is-empty': !cell.student }"
                    :data-name="cell.student?.name ?? ''"
                  >
                    {{ cell.student?.name ?? '' }}
                  </div>
                  <span v-if="shouldAisle(cell)" class="projection-aisle" aria-hidden="true"></span>
                </template>
              </div>
            </div>
            <div v-if="layout.podium_position === 'right'" class="projection-podium side">讲台</div>
          </div>
          <div v-if="layout.podium_position === 'back'" class="projection-podium">讲台</div>
        </div>
      </div>
    </Teleport>
  </section>
</template>

<style scoped>
.seating-page {
  min-width: 0;
}

.toolbar-hint {
  color: var(--color-muted);
  font-size: 14px;
  line-height: 1.5;
}

.empty-btn {
  margin-top: 14px;
}

.layout-card {
  margin-bottom: 15px;
  padding: 13px 14px 14px;
  border: 1px solid #d8ccb9;
  border-radius: 14px;
  background: rgba(247, 242, 233, 0.62);
}

.layout-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 10px;
}

.layout-head h3 {
  font-size: 16px;
  line-height: 1.35;
}

.layout-head p {
  margin-top: 2px;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.45;
}

.layout-grid {
  display: flex;
  align-items: flex-end;
  flex-wrap: wrap;
  gap: 9px 10px;
}

.mini-field {
  display: flex;
  flex-direction: column;
  gap: 3px;
  width: 118px;
}

.mini-field > span {
  color: var(--color-muted);
  font-size: 13px;
  font-weight: 600;
  line-height: 1.3;
}

.mini-field:nth-child(3),
.mini-field:nth-child(4) {
  width: 154px;
}

.mini-field:nth-child(5) {
  width: 130px;
}

.mini-field:nth-child(6) {
  width: 146px;
}

.check-field {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 34px;
  color: var(--color-ink-2);
  font-size: 14px;
  white-space: nowrap;
}

.check-field input {
  width: 16px;
  height: 16px;
  accent-color: var(--color-primary);
}

.apply-layout-btn {
  margin-left: auto;
}

.stage-wrap {
  padding: 16px 16px 13px;
  border: 1px solid var(--color-line);
  border-radius: 16px;
  background:
    linear-gradient(180deg, rgba(242, 237, 226, 0.75), rgba(255, 253, 248, 0.78));
}

.stage {
  display: flex;
  flex-direction: column;
  gap: 11px;
  min-width: 0;
}

.stage-main {
  display: flex;
  align-items: stretch;
  gap: 10px;
  min-width: 0;
}

.stage-podium {
  flex: none;
  padding: 6px 16px;
  border: 1px solid #c9b386;
  border-radius: 10px;
  background: linear-gradient(180deg, #f3e4c8, #ead4ab);
  color: #72501d;
  font-family: var(--font-display);
  font-size: 16px;
  font-weight: 700;
  letter-spacing: 0.28em;
  text-align: center;
}

.stage-podium.side {
  display: grid;
  place-items: center;
  width: 42px;
  padding: 6px;
  letter-spacing: 0.1em;
  writing-mode: vertical-rl;
}

.seat-grid {
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-width: 0;
  flex: 1;
}

.seat-row {
  display: flex;
  align-items: stretch;
  gap: 7px;
  min-width: 0;
}

.stage-aisle {
  flex: 0 0 15px;
}

.seat-cell {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  flex: 1;
  min-width: 0;
  min-height: 68px;
  padding: 17px 5px 6px;
  border: 1px solid #d6c9b5;
  border-radius: 11px;
  background: rgba(255, 253, 248, 0.88);
  color: var(--color-ink);
  text-align: center;
  overflow: hidden;
  transition:
    border-color var(--motion-fast) var(--ease-out),
    background var(--motion-fast) var(--ease-out),
    transform var(--motion-fast) var(--ease-out),
    box-shadow var(--motion-fast) var(--ease-out);
}

.seat-cell.is-occupied {
  border-color: #c6b79e;
  background: linear-gradient(160deg, #fffdf8, #f4ecdc);
  cursor: grab;
}

.seat-cell.is-occupied:hover {
  border-color: var(--color-primary-2);
  box-shadow: 0 5px 14px rgba(23, 34, 31, 0.08);
}

.seat-cell.is-occupied:active {
  cursor: grabbing;
}

.seat-cell.is-empty {
  border-style: dashed;
  background: rgba(255, 253, 248, 0.45);
  color: var(--color-muted-2);
}

.seat-cell.is-selected {
  border-color: var(--color-primary);
  background: var(--color-primary-soft);
  box-shadow: 0 0 0 2px rgba(31, 91, 82, 0.18);
}

.seat-cell.is-drop-target {
  border-color: var(--color-accent);
  background: var(--color-accent-soft);
  transform: scale(1.02);
}

.seat-no {
  position: absolute;
  top: 4px;
  left: 6px;
  color: var(--color-muted-2);
  font-size: 11px;
  font-weight: 700;
  line-height: 1.2;
}

.seat-name {
  max-width: 100%;
  overflow: hidden;
  font-size: 15px;
  line-height: 1.25;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.seat-student-no {
  max-width: 100%;
  overflow: hidden;
  color: var(--color-muted);
  font-size: 11.5px;
  line-height: 1.2;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.seat-empty-text {
  font-size: 12.5px;
}

.stage-hint {
  margin-top: 11px;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.5;
}

.seat-log-card {
  margin-top: 14px;
  padding: 12px 14px;
  border: 1px solid var(--color-line-soft);
  border-radius: 13px;
  background: rgba(255, 253, 248, 0.65);
}

.log-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 7px;
}

.log-head h3 {
  font-size: 15.5px;
}

.log-head span {
  color: var(--color-muted);
  font-size: 13px;
}

.log-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.seat-log-item {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px 9px;
  padding: 6px 0;
  border-top: 1px solid var(--color-line-soft);
  font-size: 14px;
  line-height: 1.45;
}

.seat-log-item:first-child {
  border-top: 0;
}

.log-note {
  min-width: 0;
  flex: 1;
  color: var(--color-ink-2);
}

.seat-log-item time {
  color: var(--color-muted-2);
  font-size: 13px;
  white-space: nowrap;
}

/* 全屏投屏：大字号、无侧栏，不显示学号、成绩或评价 */
.projection-layer {
  position: fixed;
  inset: 0;
  z-index: 220;
  display: flex;
  flex-direction: column;
  padding: 16px 22px 20px;
  background:
    radial-gradient(circle at 18% 8%, rgba(216, 178, 110, 0.16), transparent 32%),
    linear-gradient(160deg, #122b27 0%, #163631 55%, #0f2421 100%);
  color: #f7f4eb;
  overflow: hidden;
}

.projection-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 10px;
  flex: none;
}

.projection-top h2 {
  font-family: var(--font-display);
  font-size: clamp(20px, 2.5vw, 34px);
  line-height: 1.2;
  letter-spacing: 0.02em;
}

.projection-top span {
  display: block;
  margin-top: 3px;
  color: rgba(247, 244, 235, 0.68);
  font-size: clamp(13px, 1.25vw, 18px);
}

.projection-exit {
  min-height: 38px;
  padding: 6px 14px;
  border: 1px solid rgba(255, 255, 255, 0.26);
  border-radius: 10px;
  background: rgba(255, 255, 255, 0.08);
  color: #f7f4eb;
  font-size: 15px;
  font-weight: 600;
  flex: none;
}

.projection-exit:hover {
  background: rgba(255, 255, 255, 0.16);
}

.projection-stage {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.projection-main {
  flex: 1;
  min-height: 0;
  display: flex;
  gap: 12px;
}

.projection-podium {
  flex: none;
  padding: 5px 16px;
  border: 1px solid rgba(216, 178, 110, 0.72);
  border-radius: 10px;
  background: rgba(216, 178, 110, 0.16);
  color: #edcf99;
  font-family: var(--font-display);
  font-size: clamp(13px, 1.3vw, 19px);
  font-weight: 700;
  letter-spacing: 0.24em;
  text-align: center;
}

.projection-podium.side {
  display: grid;
  place-items: center;
  width: 42px;
  padding: 5px;
  letter-spacing: 0.08em;
  writing-mode: vertical-rl;
}

.projection-grid {
  flex: 1;
  min-width: 0;
  min-height: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.projection-row {
  flex: 1;
  min-height: 0;
  display: flex;
  gap: 8px;
}

.projection-seat {
  flex: 1;
  min-width: 0;
  min-height: 0;
  display: grid;
  place-items: center;
  padding: 3px;
  border: 2px solid rgba(255, 255, 255, 0.34);
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.09);
  font-size: clamp(
    12px,
    min(calc(84vw / var(--p-name-cols)), calc(76vh / var(--p-rows) / 1.9)),
    46px
  );
  font-weight: 800;
  line-height: 1.12;
  text-align: center;
  overflow: hidden;
  white-space: nowrap;
}

.projection-seat.is-empty {
  border-style: dashed;
  border-color: rgba(255, 255, 255, 0.12);
  background: transparent;
}

.projection-aisle {
  flex: 0 0 14px;
}

@media (max-width: 720px) {
  .mini-field,
  .mini-field:nth-child(3),
  .mini-field:nth-child(4),
  .mini-field:nth-child(5),
  .mini-field:nth-child(6) {
    width: calc(50% - 5px);
  }
  .apply-layout-btn {
    margin-left: 0;
  }
  .stage-wrap {
    padding: 10px 8px;
    overflow-x: auto;
  }
  .seat-cell {
    min-height: 58px;
  }
}
</style>
