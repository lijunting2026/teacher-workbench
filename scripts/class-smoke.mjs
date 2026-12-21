// S4 班级工作台冒烟验收：名册导入/重复检测/回收站、座位表换座/打印/投屏、时间轴、周报与家校沟通。
// 用法：node scripts/class-smoke.mjs

import { execFileSync, spawn } from 'node:child_process'
import { existsSync } from 'node:fs'
import { mkdir, mkdtemp, readdir, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'

const ROOT = process.cwd()
const EDGE_PATH = process.env.EDGE_PATH || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
const DEBUG_PORT = 9336
const BASE_URL = process.env.WORKBENCH_URL || 'http://127.0.0.1:5173'
const OUTPUT_DIR = path.resolve('demo/preview-2026-12-21')
const PYTHON = path.resolve('backend/.venv/Scripts/python.exe')
const DB_PATH = path.resolve('backend/data/teacher_workbench.db')
const TEST_CLASS_NAME = '高二99班'

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

class CdpClient {
  constructor(wsUrl) {
    this.ws = new WebSocket(wsUrl)
    this.nextId = 0
    this.pending = new Map()
  }

  async open() {
    await new Promise((resolve, reject) => {
      this.ws.addEventListener('open', resolve, { once: true })
      this.ws.addEventListener('error', reject, { once: true })
    })
    this.ws.addEventListener('message', (event) => {
      const message = JSON.parse(event.data)
      if (message.id && this.pending.has(message.id)) {
        const { resolve, reject } = this.pending.get(message.id)
        this.pending.delete(message.id)
        if (message.error) {
          reject(new Error(message.error.message))
        } else {
          resolve(message.result)
        }
      }
    })
  }

  send(method, params = {}) {
    const id = ++this.nextId
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject })
      this.ws.send(JSON.stringify({ id, method, params }))
    })
  }

  close() {
    this.ws.close()
  }
}

async function waitForDebugger() {
  for (let attempt = 0; attempt < 60; attempt += 1) {
    try {
      const response = await fetch(`http://127.0.0.1:${DEBUG_PORT}/json/version`)
      if (response.ok) {
        return await response.json()
      }
    } catch {
      // Edge 尚未就绪
    }
    await sleep(200)
  }
  throw new Error('Edge DevTools 端口未就绪')
}

async function createClient() {
  const response = await fetch(
    `http://127.0.0.1:${DEBUG_PORT}/json/new?${encodeURIComponent('about:blank')}`,
    { method: 'PUT' },
  )
  if (!response.ok) {
    throw new Error(`创建浏览器标签失败：${response.status}`)
  }
  const target = await response.json()
  const client = new CdpClient(target.webSocketDebuggerUrl)
  await client.open()
  await client.send('Page.enable')
  await client.send('Runtime.enable')
  await client.send('Network.enable')
  await client.send('DOM.enable')
  await client.send('Browser.grantPermissions', {
    origin: BASE_URL,
    permissions: ['clipboardReadWrite', 'clipboardSanitizedWrite'],
  }).catch(() => undefined)
  return client
}

async function evaluate(client, expression) {
  const result = await client.send('Runtime.evaluate', {
    expression,
    awaitPromise: true,
    returnByValue: true,
  })
  if (result.exceptionDetails) {
    throw new Error(result.exceptionDetails.exception?.description || result.exceptionDetails.text)
  }
  return result.result.value
}

async function waitFor(client, description, expression, timeout = 15000) {
  const startedAt = Date.now()
  while (Date.now() - startedAt < timeout) {
    try {
      const value = await evaluate(client, expression)
      if (value) {
        return value
      }
    } catch {
      // 页面切换期间上下文可能短暂不可用
    }
    await sleep(150)
  }
  throw new Error(`等待超时：${description}`)
}

async function setViewport(client, width, height) {
  await client.send('Emulation.setDeviceMetricsOverride', {
    width,
    height,
    deviceScaleFactor: 1,
    mobile: false,
  })
  await sleep(250)
}

async function navigate(client, pathName) {
  await client.send('Page.navigate', { url: `${BASE_URL}${pathName}` })
  await client.send('Page.bringToFront')
  await waitFor(client, `打开 ${pathName}`, 'document.readyState === "complete"')
  await sleep(450)
}

async function capture(client, fileName) {
  const { data } = await client.send('Page.captureScreenshot', {
    format: 'png',
    captureBeyondViewport: false,
  })
  await writeFile(path.join(OUTPUT_DIR, fileName), Buffer.from(data, 'base64'))
}

async function submitLogin(client, username, password) {
  await waitFor(client, '登录表单', 'Boolean(document.querySelector(".login-form"))')
  await evaluate(
    client,
    `(() => {
      const inputs = document.querySelectorAll('.login-form input');
      const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
      setter.call(inputs[0], ${JSON.stringify(username)});
      inputs[0].dispatchEvent(new Event('input', { bubbles: true }));
      setter.call(inputs[1], ${JSON.stringify(password)});
      inputs[1].dispatchEvent(new Event('input', { bubbles: true }));
      document.querySelector('.login-form').requestSubmit();
    })()`,
  )
  await waitFor(client, '进入今日工作台', 'location.pathname === "/today" && Boolean(document.querySelector(".today-grid"))', 15000)
}

async function click(client, selector) {
  await evaluate(
    client,
    `(() => {
      const element = document.querySelector(${JSON.stringify(selector)});
      if (!element) throw new Error('未找到元素：' + ${JSON.stringify(selector)});
      element.click();
    })()`,
  )
}

async function clickByText(client, selector, text) {
  await evaluate(
    client,
    `(() => {
      const element = [...document.querySelectorAll(${JSON.stringify(selector)})].find((item) => item.textContent.trim().includes(${JSON.stringify(text)}));
      if (!element) throw new Error('未找到文本元素：' + ${JSON.stringify(text)});
      element.click();
    })()`,
  )
}

async function setInput(client, selector, value) {
  await evaluate(
    client,
    `(() => {
      const element = document.querySelector(${JSON.stringify(selector)});
      if (!element) throw new Error('未找到输入元素：' + ${JSON.stringify(selector)});
      const prototype = element instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
      const setter = Object.getOwnPropertyDescriptor(prototype, 'value').set;
      setter.call(element, ${JSON.stringify(String(value))});
      element.dispatchEvent(new Event('input', { bubbles: true }));
      element.dispatchEvent(new Event('change', { bubbles: true }));
    })()`,
  )
}

async function setSelect(client, selector, value) {
  await evaluate(
    client,
    `(() => {
      const element = document.querySelector(${JSON.stringify(selector)});
      if (!element) throw new Error('未找到下拉框：' + ${JSON.stringify(selector)});
      element.value = ${JSON.stringify(String(value))};
      element.dispatchEvent(new Event('change', { bubbles: true }));
    })()`,
  )
}

async function setFileInput(client, selector, filePath) {
  const { root } = await client.send('DOM.getDocument', { depth: -1 })
  const { nodeId } = await client.send('DOM.querySelector', {
    nodeId: root.nodeId,
    selector,
  })
  if (!nodeId) {
    throw new Error(`未找到文件输入框：${selector}`)
  }
  await client.send('DOM.setFileInputFiles', {
    nodeId,
    files: [filePath],
  })
}

async function assertNoOverflow(client, label) {
  const overflow = await evaluate(
    client,
    'document.documentElement.scrollWidth > document.documentElement.clientWidth',
  )
  if (overflow) {
    throw new Error(`${label} 出现横向溢出`)
  }
}

async function clickInNamedRow(client, rowSelector, nameSelector, value, actionSelector) {
  await evaluate(
    client,
    `(() => {
      const row = [...document.querySelectorAll(${JSON.stringify(rowSelector)})].find((item) => item.querySelector(${JSON.stringify(nameSelector)})?.textContent.trim() === ${JSON.stringify(value)});
      if (!row) throw new Error('未找到目标行');
      const target = row.querySelector(${JSON.stringify(actionSelector)});
      if (!target) throw new Error('未找到行内按钮');
      target.click();
    })()`,
  )
}

async function clickInNamedRowContains(client, rowSelector, nameSelector, value, actionSelector) {
  await evaluate(
    client,
    `(() => {
      const row = [...document.querySelectorAll(${JSON.stringify(rowSelector)})].find((item) => item.querySelector(${JSON.stringify(nameSelector)})?.textContent.trim().includes(${JSON.stringify(value)}));
      if (!row) throw new Error('未找到目标行');
      const target = row.querySelector(${JSON.stringify(actionSelector)});
      if (!target) throw new Error('未找到行内按钮');
      target.click();
    })()`,
  )
}

function runCleanup() {
  const code = `
import sqlite3, sys
db = sqlite3.connect(sys.argv[1], timeout=10)
name = sys.argv[2]
row = db.execute("select id from school_classes where name = ?", (name,)).fetchone()
if not row:
    print("NOT_FOUND")
    sys.exit(0)
cid = row[0]
names = [r[0] for r in db.execute("select name from students where class_id = ?", (cid,)).fetchall()]
if names and not all(str(n).startswith("测试学生") for n in names):
    print("FOREIGN_CLASS_EXISTS")
    sys.exit(3)
db.execute("PRAGMA foreign_keys = OFF")
tables = [
    "family_contact_records",
    "class_weekly_reports",
    "student_timeline_records",
    "seat_change_logs",
    "seat_assignments",
    "classroom_layouts",
    "students",
]
for table in tables:
    db.execute("delete from " + table + " where class_id = ?", (cid,))
db.execute("delete from school_classes where id = ?", (cid,))
db.commit()
db.close()
print("CLEANED")
`
  const output = execFileSync(PYTHON, ['-c', code, DB_PATH, TEST_CLASS_NAME], {
    encoding: 'utf8',
    stdio: ['ignore', 'pipe', 'pipe'],
  })
  console.log('CLASS_SMOKE_CLEANUP', output.trim())
}

function generateRosterFile(filePath) {
  const code = `
import sys
sys.path.insert(0, sys.argv[2])
from app.services.xlsx_writer import build_xlsx
rows = [["学号", "姓名", "性别", "备注", "家长电话"]]
for index in range(1, 51):
    rows.append([
        f"202699{index:02d}",
        f"测试学生{index:02d}",
        "男" if index % 2 else "女",
        "小组长" if index == 1 else "",
        f"1380000{index:04d}",
    ])
with open(sys.argv[1], "wb") as handle:
    handle.write(build_xlsx([("学生名册", rows)]))
`
  execFileSync(PYTHON, ['-c', code, filePath, path.resolve('backend')], {
    encoding: 'utf8',
    stdio: ['ignore', 'pipe', 'pipe'],
  })
}

async function waitForDownload(downloadDir) {
  for (let attempt = 0; attempt < 40; attempt += 1) {
    const names = await readdir(downloadDir).catch(() => [])
    const found = names.find((name) => name.endsWith('.txt') && !name.endsWith('.crdownload'))
    if (found) {
      return found
    }
    await sleep(150)
  }
  return ''
}

async function main() {
  await mkdir(OUTPUT_DIR, { recursive: true })
  runCleanup()
  const workDir = await mkdtemp(path.join(tmpdir(), 'teacher-workbench-s4-'))
  const rosterPath = path.join(workDir, 's4-roster.xlsx')
  const downloadDir = path.join(workDir, 'downloads')
  await mkdir(downloadDir, { recursive: true })
  generateRosterFile(rosterPath)

  const userDataDir = await mkdtemp(path.join(tmpdir(), 'teacher-workbench-s4-edge-'))
  const edge = spawn(
    EDGE_PATH,
    [
      '--headless=new',
      '--disable-gpu',
      '--no-first-run',
      '--no-default-browser-check',
      `--remote-debugging-port=${DEBUG_PORT}`,
      `--user-data-dir=${userDataDir}`,
      'about:blank',
    ],
    { stdio: 'ignore' },
  )

  let client
  try {
    await waitForDebugger()
    client = await createClient()
    await client.send('Browser.setDownloadBehavior', {
      behavior: 'allow',
      downloadPath: downloadDir,
      eventsEnabled: true,
    }).catch(() => undefined)

    await setViewport(client, 1366, 768)
    await navigate(client, '/login')
    await submitLogin(client, 'teacher', 'teacher123')
    await navigate(client, '/class')

    await waitFor(client, '班级首页', 'Boolean(document.querySelector(".class-workbench") && !document.querySelector(".cls-loading"))')
    await waitFor(client, '首页班级工作项', 'Boolean(document.querySelector(".home-banner") && document.querySelectorAll(".work-item").length === 6)')
    await assertNoOverflow(client, '班级首页 1366×768')

    // 新建测试班级
    await click(client, '.class-workbench .cls-btn.primary')
    await waitFor(client, '新建班级弹窗', 'Boolean(document.querySelector(".cls-modal.narrow"))')
    await setInput(client, '.cls-modal.narrow input.cls-input', TEST_CLASS_NAME)
    await evaluate(client, 'document.querySelector(".cls-modal.narrow").requestSubmit()')
    await waitFor(
      client,
      '测试班级创建并选中',
      `!document.querySelector('.cls-modal') && document.querySelector('.title-block h1')?.textContent.trim() === ${JSON.stringify(TEST_CLASS_NAME)} && document.querySelector('.home-banner h2')?.textContent.trim() === ${JSON.stringify(TEST_CLASS_NAME)}`,
    )
    await sleep(300)
    await sleep(3200)
    await capture(client, 's4-class-home-1366.png')
    console.log('CLASS_HOME_OK')

    // 名册：导入预览 → 提交 → 50 人
    await evaluate(
      client,
      `(() => {
        const card = [...document.querySelectorAll('.work-item')].find((item) => item.querySelector('h2')?.textContent.trim() === '学生名册');
        if (!card) throw new Error('未找到学生名册卡片');
        card.click();
      })()`,
    )
    await waitFor(client, '进入名册视图', 'location.search.includes("view=roster") && Boolean(document.querySelector(".roster-panel"))')
    await assertNoOverflow(client, '学生名册 1366×768')
    await click(client, '.roster-panel .import-btn')
    await waitFor(client, '导入弹窗', 'Boolean(document.querySelector(".roster-import-modal"))')
    await setFileInput(client, '.roster-import-modal input[type="file"]', rosterPath)
    await waitFor(
      client,
      '名册预览完成',
      'Boolean(document.querySelector(".roster-import-modal .preview-summary") && document.querySelectorAll(".roster-import-modal .preview-table-wrap tbody tr").length === 50)',
      20000,
    )
    const previewText = await evaluate(
      client,
      'document.querySelector(".roster-import-modal .preview-summary")?.textContent ?? ""',
    )
    if (!previewText.includes('可导入 50')) {
      throw new Error(`名册预览统计异常：${previewText}`)
    }
    await capture(client, 's4-roster-import-preview-1366.png')
    await click(client, '.roster-import-modal .commit-btn')
    await waitFor(client, '导入完成并显示 50 人', '!document.querySelector(".roster-import-modal") && document.querySelectorAll(".student-row").length === 50', 20000)
    await sleep(300)
    await sleep(3200)
    await capture(client, 's4-roster-1366.png')

    // 编辑学生备注
    await clickInNamedRow(client, '.student-row', '.name-link', '测试学生01', '.name-link')
    await waitFor(client, '学生编辑弹窗', 'Boolean(document.querySelector(".cls-modal.narrow .note-field textarea"))')
    await setInput(client, '.cls-modal.narrow .note-field textarea', '冒烟备注')
    await evaluate(client, 'document.querySelector(".cls-modal.narrow").requestSubmit()')
    await waitFor(
      client,
      '学生备注保存',
      `!document.querySelector('.cls-modal') && [...document.querySelectorAll('.student-row')].some((row) => row.querySelector('.name-link')?.textContent.trim() === '测试学生01' && row.textContent.includes('冒烟备注'))`,
    )
    console.log('ROSTER_IMPORT_EDIT_OK')

    // 删除二次确认：删除前截图 → 确认 → 删除后截图 → 回收站恢复
    await clickInNamedRow(client, '.student-row', '.name-link', '测试学生03', '.student-delete-btn')
    await waitFor(
      client,
      '删除二次确认状态',
      `[...document.querySelectorAll('.student-row')].some((row) => row.querySelector('.name-link')?.textContent.trim() === '测试学生03' && row.querySelector('.student-delete-btn.confirming')?.textContent.trim() === '确认删除')`,
    )
    await capture(client, 's4-roster-delete-before-1366.png')
    await clickInNamedRow(client, '.student-row', '.name-link', '测试学生03', '.student-delete-btn')
    await waitFor(
      client,
      '学生已移入回收站',
      `![...document.querySelectorAll('.student-row')].some((row) => row.querySelector('.name-link')?.textContent.trim() === '测试学生03' && document.querySelectorAll('.student-row').length === 49)`,
    )
    await waitFor(client, '名册行数变为 49', 'document.querySelectorAll(".student-row").length === 49')
    await sleep(200)
    await capture(client, 's4-roster-delete-after-1366.png')

    await clickByText(client, '.roster-panel .cls-toolbar button', '回收站')
    await waitFor(client, '回收站列表', 'Boolean(document.querySelector(".recycle-card") && document.querySelectorAll(".recycle-item").length === 1)')
    await sleep(250)
    await capture(client, 's4-recycle-1366.png')
    await click(client, '.recycle-item .restore-btn')
    await waitFor(client, '学生恢复且回收站清空', '!document.querySelector(".recycle-item") && document.querySelectorAll(".student-row").length === 50')
    console.log('ROSTER_DELETE_RESTORE_OK')

    // 重复导入检测
    await click(client, '.roster-panel .import-btn')
    await waitFor(client, '再次打开导入弹窗', 'Boolean(document.querySelector(".roster-import-modal"))')
    await setFileInput(client, '.roster-import-modal input[type="file"]', rosterPath)
    await waitFor(client, '重复预览完成', 'Boolean(document.querySelector(".roster-import-modal .preview-summary"))', 20000)
    const duplicateText = await evaluate(
      client,
      'document.querySelector(".roster-import-modal .preview-summary")?.textContent ?? ""',
    )
    const commitDisabled = await evaluate(
      client,
      'Boolean(document.querySelector(".roster-import-modal .commit-btn")?.disabled)',
    )
    if (!duplicateText.includes('重复 50') || !commitDisabled) {
      throw new Error(`重复检测异常：${duplicateText} disabled=${commitDisabled}`)
    }
    await click(client, '.roster-import-modal .cls-modal-close')
    await waitFor(client, '导入弹窗关闭', '!document.querySelector(".roster-import-modal")')
    console.log('ROSTER_DUPLICATE_OK')

    // 座位表：默认 7×8、换座、拖动、布局修改
    await navigate(client, '/class?view=seating')
    await waitFor(
      client,
      '座位表加载 50 人',
      'Boolean(document.querySelector(".seating-page .seat-grid")) && document.querySelectorAll(".seat-cell").length === 56 && document.querySelectorAll(".seat-cell.is-occupied").length === 50',
      15000,
    )
    await assertNoOverflow(client, '座位表 1366×768')

    const beforeSwap = await evaluate(
      client,
      `(() => ({
        first: document.querySelector('.seat-cell[data-row="1"][data-col="1"]')?.dataset.name,
        second: document.querySelector('.seat-cell[data-row="1"][data-col="2"]')?.dataset.name,
      }))()`,
    )
    await click(client, '.seat-cell[data-row="1"][data-col="1"]')
    await waitFor(client, '选中座位', 'Boolean(document.querySelector(".seat-cell.is-selected"))')
    await click(client, '.seat-cell[data-row="1"][data-col="2"]')
    await waitFor(
      client,
      '点击换座完成',
      `document.querySelector('.seat-cell[data-row="1"][data-col="1"]')?.dataset.name === ${JSON.stringify(beforeSwap.second)} && document.querySelector('.seat-cell[data-row="1"][data-col="2"]')?.dataset.name === ${JSON.stringify(beforeSwap.first)}`,
    )

    const dragName = await evaluate(
      client,
      'document.querySelector(\'.seat-cell[data-row="1"][data-col="1"]\')?.dataset.name',
    )
    await evaluate(
      client,
      `(() => {
        const source = document.querySelector('.seat-cell[data-row="1"][data-col="1"]');
        const target = document.querySelector('.seat-cell[data-row="1"][data-col="3"]');
        const transfer = new DataTransfer();
        source.dispatchEvent(new DragEvent('dragstart', { bubbles: true, cancelable: true, dataTransfer: transfer }));
        target.dispatchEvent(new DragEvent('dragover', { bubbles: true, cancelable: true, dataTransfer: transfer }));
        target.dispatchEvent(new DragEvent('drop', { bubbles: true, cancelable: true, dataTransfer: transfer }));
        source.dispatchEvent(new DragEvent('dragend', { bubbles: true, cancelable: true, dataTransfer: transfer }));
      })()`,
    )
    await waitFor(
      client,
      '拖动换座完成',
      `document.querySelector('.seat-cell[data-row="1"][data-col="3"]')?.dataset.name === ${JSON.stringify(dragName)}`,
    )
    await waitFor(client, '调座日志出现', 'document.querySelectorAll(".seat-log-item").length >= 1')

    // 布局修改：5×10 纵向，再恢复 7×8 横向
    await setInput(client, '.layout-rows-input', 5)
    await setInput(client, '.layout-cols-input', 10)
    await setInput(client, '.layout-aisle-input', 3)
    await setSelect(client, '.orientation-select', 'portrait')
    await setInput(client, '.margin-input', 12)
    await click(client, '.apply-layout-btn')
    await waitFor(
      client,
      '纵向布局应用成功',
      'document.querySelectorAll(".seat-cell").length === 50 && document.querySelector(".orientation-select")?.value === "portrait"',
      15000,
    )
    await setInput(client, '.layout-rows-input', 7)
    await setInput(client, '.layout-cols-input', 8)
    await setInput(client, '.layout-aisle-input', 0)
    await setSelect(client, '.orientation-select', 'landscape')
    await setInput(client, '.margin-input', 12)
    await click(client, '.apply-layout-btn')
    await waitFor(
      client,
      '横向布局恢复成功',
      'document.querySelectorAll(".seat-cell").length === 56 && document.querySelector(".orientation-select")?.value === "landscape"',
      15000,
    )
    console.log('SEATING_EDIT_OK')

    // A4 横向打印预览与打印媒体检查
    await click(client, '.print-preview-btn')
    await waitFor(
      client,
      '横向打印预览',
      'Boolean(document.querySelector(".print-layer .print-sheet:not(.portrait)")) && document.querySelectorAll(".print-seat").length === 56 && document.querySelectorAll(".print-seat:not(.is-empty)").length === 50',
    )
    const landscapeFit = await evaluate(
      client,
      `(() => {
        const sheet = document.querySelector('.print-sheet');
        const stage = document.querySelector('.print-stage');
        const grid = document.querySelector('.print-grid');
        return {
          sheetOverflow: sheet.scrollHeight > sheet.clientHeight + 2,
          stageOverflow: stage.scrollHeight > stage.clientHeight + 2,
          gridOverflow: grid.scrollHeight > grid.clientHeight + 2,
          seatOverflows: [...document.querySelectorAll('.print-seat:not(.is-empty)')]
            .filter((seat) => seat.scrollWidth > seat.clientWidth + 1 || seat.scrollHeight > seat.clientHeight + 1)
            .map((seat) => seat.textContent.trim()),
        };
      })()`,
    )
    if (landscapeFit.sheetOverflow || landscapeFit.stageOverflow || landscapeFit.gridOverflow || landscapeFit.seatOverflows.length) {
      throw new Error(`横向打印预览出现裁切：${JSON.stringify(landscapeFit)}`)
    }
    await sleep(3200)
    await capture(client, 's4-seating-print-landscape-1366.png')

    await client.send('Emulation.setEmulatedMedia', { media: 'print' })
    await sleep(250)
    const printLandscape = await evaluate(
      client,
      `(() => {
        const sheet = document.querySelector('.print-sheet');
        const grid = document.querySelector('.print-grid');
        const rect = sheet.getBoundingClientRect();
        return {
          width: Math.round(rect.width),
          height: Math.round(rect.height),
          sheetOverflow: sheet.scrollHeight > sheet.clientHeight + 2,
          gridOverflow: grid.scrollHeight > grid.clientHeight + 2,
          bodyHeight: document.body.scrollHeight,
          seats: document.querySelectorAll('.print-seat').length,
          occupied: document.querySelectorAll('.print-seat:not(.is-empty)').length,
          seatOverflows: [...document.querySelectorAll('.print-seat:not(.is-empty)')]
            .filter((seat) => seat.scrollWidth > seat.clientWidth + 1 || seat.scrollHeight > seat.clientHeight + 1)
            .map((seat) => seat.textContent.trim()),
        };
      })()`,
    )
    await client.send('Emulation.setEmulatedMedia', { media: 'screen' })
    if (
      printLandscape.width < 1100 ||
      printLandscape.width > 1140 ||
      printLandscape.height < 770 ||
      printLandscape.height > 820 ||
      printLandscape.sheetOverflow ||
      printLandscape.gridOverflow ||
      printLandscape.bodyHeight > 830 ||
      printLandscape.seats !== 56 ||
      printLandscape.occupied !== 50 ||
      printLandscape.seatOverflows.length > 0
    ) {
      throw new Error(`A4 横向打印媒体异常：${JSON.stringify(printLandscape)}`)
    }

    // 切换纵向并检查打印媒体
    await click(client, '.orientation-portrait-btn')
    await waitFor(
      client,
      '切换纵向预览',
      'Boolean(document.querySelector(".print-sheet.portrait")) && document.querySelector(".orientation-portrait-btn")?.classList.contains("active")',
    )
    const portraitFit = await evaluate(
      client,
      `(() => {
        const sheet = document.querySelector('.print-sheet');
        const stage = document.querySelector('.print-stage');
        const grid = document.querySelector('.print-grid');
        return {
          sheetOverflow: sheet.scrollHeight > sheet.clientHeight + 2,
          stageOverflow: stage.scrollHeight > stage.clientHeight + 2,
          gridOverflow: grid.scrollHeight > grid.clientHeight + 2,
          seats: document.querySelectorAll('.print-seat').length,
          occupied: document.querySelectorAll('.print-seat:not(.is-empty)').length,
          seatOverflows: [...document.querySelectorAll('.print-seat:not(.is-empty)')]
            .filter((seat) => seat.scrollWidth > seat.clientWidth + 1 || seat.scrollHeight > seat.clientHeight + 1)
            .map((seat) => seat.textContent.trim()),
        };
      })()`,
    )
    if (portraitFit.sheetOverflow || portraitFit.stageOverflow || portraitFit.gridOverflow || portraitFit.seatOverflows.length || portraitFit.seats !== 56 || portraitFit.occupied !== 50) {
      throw new Error(`纵向打印预览出现裁切：${JSON.stringify(portraitFit)}`)
    }
    await sleep(3200)
    await capture(client, 's4-seating-print-portrait-1366.png')

    await client.send('Emulation.setEmulatedMedia', { media: 'print' })
    await sleep(250)
    const printPortrait = await evaluate(
      client,
      `(() => {
        const sheet = document.querySelector('.print-sheet');
        const grid = document.querySelector('.print-grid');
        const rect = sheet.getBoundingClientRect();
        return {
          width: Math.round(rect.width),
          height: Math.round(rect.height),
          sheetOverflow: sheet.scrollHeight > sheet.clientHeight + 2,
          gridOverflow: grid.scrollHeight > grid.clientHeight + 2,
          bodyHeight: document.body.scrollHeight,
          seatOverflows: [...document.querySelectorAll('.print-seat:not(.is-empty)')]
            .filter((seat) => seat.scrollWidth > seat.clientWidth + 1 || seat.scrollHeight > seat.clientHeight + 1)
            .map((seat) => seat.textContent.trim()),
        };
      })()`,
    )
    await client.send('Emulation.setEmulatedMedia', { media: 'screen' })
    if (
      printPortrait.width < 770 ||
      printPortrait.width > 820 ||
      printPortrait.height < 1100 ||
      printPortrait.height > 1140 ||
      printPortrait.sheetOverflow ||
      printPortrait.gridOverflow ||
      printPortrait.bodyHeight > 1150 ||
      printPortrait.seatOverflows.length > 0
    ) {
      throw new Error(`A4 纵向打印媒体异常：${JSON.stringify(printPortrait)}`)
    }
    await clickByText(client, '.print-toolbar-actions button', '关闭')
    await waitFor(client, '打印预览关闭', '!document.querySelector(".print-layer")')
    await setSelect(client, '.orientation-select', 'landscape')
    await click(client, '.apply-layout-btn')
    await waitFor(client, '恢复 A4 横向', 'document.querySelector(".orientation-select")?.value === "landscape"')
    await waitFor(client, '布局保存结束', '!document.querySelector(".projector-btn")?.disabled')
    console.log('SEATING_PRINT_OK')
    await sleep(3200)

    // 课堂投屏：全屏覆盖、仅显示姓名
    await click(client, '.projector-btn')
    await waitFor(
      client,
      '投屏层打开',
      'Boolean(document.querySelector(".projection-layer")) && document.querySelectorAll(".projection-seat").length === 56 && document.querySelectorAll(".projection-seat:not(.is-empty)").length === 50',
    )
    const projectorCheck = await evaluate(
      client,
      `(() => {
        const layer = document.querySelector('.projection-layer');
        const rect = layer.getBoundingClientRect();
        const seat = document.querySelector('.projection-seat:not(.is-empty)');
        const text = seat?.textContent.trim() ?? '';
        const style = seat ? getComputedStyle(seat) : null;
        return {
          fullWidth: Math.abs(rect.width - document.documentElement.clientWidth) < 2,
          fullHeight: Math.abs(rect.height - document.documentElement.clientHeight) < 2,
          position: getComputedStyle(layer).position,
          hasSidebarInside: Boolean(layer.querySelector('.sidebar')),
          sample: text,
          hasStudentNo: text.includes('202699'),
          hasScore: text.includes('分') || text.includes('成绩'),
          hasSeatLabel: text.includes('座位'),
          fontSize: style ? parseFloat(style.fontSize) : 0,
          clippedSeats: [...document.querySelectorAll('.projection-seat:not(.is-empty)')]
            .filter((item) => item.scrollWidth > item.clientWidth + 1 || item.scrollHeight > item.clientHeight + 1)
            .length,
        };
      })()`,
    )
    if (
      !projectorCheck.fullWidth ||
      !projectorCheck.fullHeight ||
      projectorCheck.hasSidebarInside ||
      projectorCheck.hasStudentNo ||
      projectorCheck.hasScore ||
      projectorCheck.hasSeatLabel ||
      projectorCheck.fontSize < 12 ||
      projectorCheck.clippedSeats > 0
    ) {
      throw new Error(`投屏模式不符合要求：${JSON.stringify(projectorCheck)}`)
    }
    await capture(client, 's4-seating-projector-1366.png')
    await click(client, '.projection-exit')
    await waitFor(client, '投屏层关闭', '!document.querySelector(".projection-layer")')
    await sleep(250)
    await capture(client, 's4-seating-1366.png')
    console.log('SEATING_PROJECTOR_OK')

    // 学生时间轴与抽屉
    await navigate(client, '/class?view=timeline')
    await waitFor(
      client,
      '时间轴学生列表',
      'Boolean(document.querySelector(".timeline-panel")) && document.querySelectorAll(".student-card").length === 50',
      15000,
    )
    await assertNoOverflow(client, '学生时间轴 1366×768')
    await click(client, '.student-card')
    await waitFor(client, '学生详情抽屉', 'Boolean(document.querySelector(".student-drawer")) && Boolean(document.querySelector(".quick-add"))')
    await setSelect(client, '.quick-add select', 'score')
    await waitFor(client, '成绩表单出现', 'Boolean(document.querySelector(\'.quick-add input[placeholder="如数学"]\'))')
    await setInput(client, '.quick-add input[placeholder="如数学"]', '数学')
    await setInput(client, '.quick-add input[placeholder="选填"]', '88')
    await setInput(client, '.quick-add input[placeholder="例如：课堂主动发言 / 单元测验反馈"]', '冒烟成绩记录')
    await setInput(client, '.quick-add textarea', '单元测试发挥稳定，继续关注步骤规范')
    await waitFor(
      client,
      '时间轴表单值写入',
      `document.querySelector('.quick-add input[placeholder="如数学"]')?.value === '数学' && document.querySelector('.quick-add input[placeholder="选填"]')?.value === '88' && document.querySelector('.quick-add input[placeholder="例如：课堂主动发言 / 单元测验反馈"]')?.value === '冒烟成绩记录' && document.querySelector('.quick-add textarea')?.value === '单元测试发挥稳定，继续关注步骤规范'`,
    )
    await waitFor(client, '时间轴提交按钮可用', '!document.querySelector(".quick-add .btn.primary")?.disabled')
    await click(client, '.quick-add .btn.primary')
    await waitFor(
      client,
      '时间轴记录新增',
      `Boolean(document.querySelector('.student-drawer')) && [...document.querySelectorAll('.timeline-item .record-title')].some((item) => item.textContent.trim() === '冒烟成绩记录')`,
    )
    if (!(await evaluate(client, "location.pathname === '/class' && location.search.includes('view=timeline')"))) {
      throw new Error('打开学生抽屉时发生了页面跳转')
    }
    await sleep(250)
    await capture(client, 's4-timeline-drawer-1366.png')

    await clickInNamedRow(client, '.timeline-item', '.record-title', '冒烟成绩记录', '.delete-link')
    await waitFor(
      client,
      '时间轴记录删除二次确认',
      `[...document.querySelectorAll('.timeline-item')].some((item) => item.querySelector('.record-title')?.textContent.trim() === '冒烟成绩记录' && item.querySelector('.delete-link.confirming'))`,
    )
    await clickInNamedRow(client, '.timeline-item', '.record-title', '冒烟成绩记录', '.delete-link')
    await waitFor(
      client,
      '时间轴记录已删除',
      `![...document.querySelectorAll('.timeline-item .record-title')].some((item) => item.textContent.trim() === '冒烟成绩记录')`,
    )
    await click(client, '.student-drawer .close-btn')
    await waitFor(client, '学生抽屉关闭', '!document.querySelector(".student-drawer")')
    console.log('TIMELINE_DRAWER_OK')

    // 家校沟通：生成草稿、复制、保存、不自动发送
    await navigate(client, '/class?view=family')
    await waitFor(client, '家校沟通视图', 'Boolean(document.querySelector(".family-panel")) && !document.querySelector(".cls-loading")', 15000)
    await assertNoOverflow(client, '家校沟通 1366×768')
    await click(client, '.family-panel .add-contact-btn')
    await waitFor(client, '沟通记录弹窗', 'Boolean(document.querySelector(".draft-builder"))')
    await setInput(client, '.cls-modal input[placeholder="例如：近期作业完成情况"]', '近期数学作业情况')
    await setInput(client, '.cls-modal textarea[placeholder^="记录具体事实"]', '本周作业按时完成，步骤书写比上周更规范。')
    await click(client, '.generate-draft-btn')
    await waitFor(
      client,
      '沟通草稿生成',
      'document.querySelector(".draft-textarea")?.value.includes("家长您好") && document.querySelector(".draft-textarea")?.value.includes("电话")',
    )
    await sleep(200)
    await capture(client, 's4-family-draft-1366.png')
    await click(client, '.copy-draft-btn')
    await sleep(350)
    const copiedDraft = await evaluate(
      client,
      'navigator.clipboard ? navigator.clipboard.readText().catch(() => "") : Promise.resolve("")',
    )
    console.log('FAMILY_DRAFT_COPY', copiedDraft ? 'OK' : 'FALLBACK')
    await click(client, '.save-contact-btn')
    await waitFor(client, '沟通记录保存', '!document.querySelector(".cls-modal") && document.querySelectorAll(".contact-card").length === 1', 15000)
    await sleep(250)
    await sleep(3200)
    await capture(client, 's4-family-contact-1366.png')
    console.log('FAMILY_CONTACT_OK')

    // 班级周报：真实汇总、保存草稿、导出
    await navigate(client, '/class?view=weekly')
    await waitFor(
      client,
      '班级周报加载',
      'Boolean(document.querySelector(".weekly-panel .report-layout")) && document.querySelectorAll(".report-section").length >= 4',
      15000,
    )
    await assertNoOverflow(client, '班级周报 1366×768')
    const reportText = await evaluate(client, 'document.querySelector(".weekly-panel")?.textContent ?? ""')
    if (!reportText.includes('家校沟通') || !reportText.includes('近期数学作业情况')) {
      throw new Error('班级周报未汇总到家校沟通记录')
    }
    if (reportText.includes('本周记录不足') && !reportText.includes('本周暂无')) {
      throw new Error('周报数据不足提示异常')
    }
    await setInput(client, '.editor-card input.cls-input', `${TEST_CLASS_NAME} 冒烟周报`)
    await click(client, '.editor-actions .cls-btn.primary')
    await waitFor(
      client,
      '周报草稿保存',
      'document.querySelector(".report-meta")?.textContent.includes("草稿已保存")',
      15000,
    )
    await click(client, '.editor-actions .cls-btn.ghost')
    const downloaded = await waitForDownload(downloadDir)
    if (!downloaded) {
      throw new Error('周报导出未生成 txt 文件')
    }
    console.log('WEEKLY_EXPORT_FILE', downloaded)
    await sleep(250)
    await sleep(3200)
    await capture(client, 's4-weekly-report-1366.png')
    console.log('WEEKLY_REPORT_OK')

    // 删除沟通记录（二次确认）
    await navigate(client, '/class?view=family')
    await waitFor(client, '家校沟通记录加载', 'document.querySelectorAll(".contact-card").length === 1', 15000)
    await click(client, '.contact-delete-btn')
    await waitFor(
      client,
      '沟通记录删除二次确认',
      'document.querySelector(".contact-delete-btn.confirming")?.textContent.trim() === "确认删除"',
    )
    await click(client, '.contact-delete-btn')
    await waitFor(client, '沟通记录已删除', 'document.querySelectorAll(".contact-card").length === 0', 15000)
    console.log('FAMILY_DELETE_OK')

    // 1920×1080 预览
    await navigate(client, '/class')
    await setViewport(client, 1920, 1080)
    await waitFor(client, '1920 班级首页', 'Boolean(document.querySelector(".home-banner"))')
    await assertNoOverflow(client, '班级首页 1920×1080')
    await sleep(300)
    await capture(client, 's4-class-home-1920.png')
    await navigate(client, '/class?view=seating')
    await waitFor(client, '1920 座位表', 'document.querySelectorAll(".seat-cell").length === 56', 15000)
    await assertNoOverflow(client, '座位表 1920×1080')
    await sleep(300)
    await capture(client, 's4-seating-1920.png')
    console.log('WIDE_OK')

    // 确认没有课堂互动模块
    const hasClassroomInteraction = await evaluate(client, 'document.body.innerText.includes("课堂互动")')
    if (hasClassroomInteraction) {
      throw new Error('页面中仍出现已取消的课堂互动模块')
    }

    console.log('ALL_CLASS_CHECKS_PASSED')
  } finally {
    if (client) {
      client.close()
    }
    edge.kill()
    await sleep(400)
    await rm(workDir, { recursive: true, force: true }).catch(() => undefined)
    await rm(userDataDir, { recursive: true, force: true }).catch(() => undefined)
    runCleanup()
  }
}

main().catch((error) => {
  console.error('CLASS_SMOKE_FAILED', error)
  process.exitCode = 1
})
