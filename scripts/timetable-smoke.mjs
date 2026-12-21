// S3 课表与导入 UI 冒烟：登录、进入课表、三类视图、周次切换、早测认领与导入预览。
// 用法：node scripts/timetable-smoke.mjs

import { spawn } from 'node:child_process'
import { copyFile, mkdir, mkdtemp, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'

const EDGE_PATH = process.env.EDGE_PATH || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
const DEBUG_PORT = 9334
const BASE_URL = process.env.WORKBENCH_URL || 'http://127.0.0.1:5173'
const OUTPUT_DIR = path.resolve('demo/preview-2026-12-21')
const GRADE_SAMPLE = 'D:/数学教学/高三年级课表20250208新.xlsx'
const TEACHER_SAMPLE = 'D:/数学教学/教师课表分表.xlsx'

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
  await waitFor(client, `打开 ${pathName}`, 'document.readyState === "complete"')
  await sleep(400)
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
  await waitFor(
    client,
    '进入今日工作台',
    'location.pathname === "/today" && Boolean(document.querySelector(".workbench-head h1"))',
  )
  await sleep(350)
}

async function clickByText(client, selector, text) {
  await evaluate(
    client,
    `(() => {
      const target = [...document.querySelectorAll(${JSON.stringify(selector)})]
        .find((el) => el.textContent.trim().includes(${JSON.stringify(text)}));
      if (!target) throw new Error('未找到可点击元素：' + ${JSON.stringify(text)});
      target.click();
    })()`,
  )
}

async function selectByText(client, selector, text) {
  await evaluate(
    client,
    `(() => {
      const select = document.querySelector(${JSON.stringify(selector)});
      if (!select) throw new Error('未找到下拉框：' + ${JSON.stringify(selector)});
      const option = [...select.options].find((item) => item.textContent.trim().includes(${JSON.stringify(text)}));
      if (!option) throw new Error('未找到选项：' + ${JSON.stringify(text)});
      const setter = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value').set;
      setter.call(select, option.value);
      select.dispatchEvent(new Event('change', { bubbles: true }));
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
  await sleep(350)
}

async function openTimetable(client) {
  await navigate(client, '/teaching')
  await waitFor(client, '教学卡片', 'Boolean(document.querySelector(".work-item.is-clickable"))')
  await clickByText(client, '.work-item.is-clickable', '本周课表')
  await waitFor(
    client,
    '进入课表页',
    'Boolean(document.querySelector(".timetable-page .timetable-card"))',
  )
  await sleep(500)
}

async function checkNoOverflow(client, label) {
  const overflow = await evaluate(
    client,
    'document.documentElement.scrollWidth > document.documentElement.clientWidth',
  )
  if (overflow) {
    throw new Error(`${label} 出现页面横向溢出`)
  }
}

async function main() {
  await mkdir(OUTPUT_DIR, { recursive: true })
  const tempDir = await mkdtemp(path.join(tmpdir(), 'teacher-workbench-timetable-'))
  const edgeProfile = path.join(tempDir, 'edge-profile')
  const gradeFile = path.join(tempDir, 'grade-smoke.xlsx')
  const teacherFile = path.join(tempDir, 'teacher-smoke.xlsx')
  await copyFile(GRADE_SAMPLE, gradeFile)
  await copyFile(TEACHER_SAMPLE, teacherFile)

  const edge = spawn(
    EDGE_PATH,
    [
      '--headless=new',
      '--disable-gpu',
      '--no-first-run',
      '--no-default-browser-check',
      `--remote-debugging-port=${DEBUG_PORT}`,
      `--user-data-dir=${edgeProfile}`,
      'about:blank',
    ],
    { stdio: 'ignore' },
  )

  let client
  try {
    await waitForDebugger()
    client = await createClient()

    await setViewport(client, 1366, 768)
    await navigate(client, '/login')
    await submitLogin(client, 'teacher', 'teacher123')
    await openTimetable(client)
    await checkNoOverflow(client, '1366 个人课表')

    const initialState = await evaluate(
      client,
      `(() => ({
        heading: document.querySelector('.title-block h1')?.textContent.trim(),
        tabs: [...document.querySelectorAll('.segmented button')].map((el) => el.textContent.trim()),
        week: document.querySelector('.week-label strong')?.textContent.trim(),
        chips: [...document.querySelectorAll('.summary-chip')].map((el) => el.textContent.replace(/\\s+/g, ' ').trim()),
        mine: document.querySelectorAll('.slot-item.is-mine').length,
        rows: document.querySelectorAll('.week-grid .period-cell').length,
      }))()`,
    )
    console.log('PERSONAL_STATE', JSON.stringify(initialState))
    if (initialState.heading !== '课表' || initialState.tabs.length !== 3 || initialState.mine < 6) {
      throw new Error(`个人课表状态不符合预期：${JSON.stringify(initialState)}`)
    }
    await capture(client, 's3-timetable-personal-1366.png')

    await clickByText(client, '.segmented button', '班级课表')
    await waitFor(client, '班级课表', 'Boolean(document.querySelector(".week-grid"))')
    await selectByText(client, '.context-select', '高三3班')
    await waitFor(
      client,
      '高三3班我的课高亮',
      `[...document.querySelectorAll('.summary-chip')].some((el) => el.textContent.includes('我的课') && el.textContent.includes('6 节'))`,
    )
    await sleep(350)
    const classState = await evaluate(
      client,
      `(() => ({
        selected: document.querySelector('.context-select')?.selectedOptions[0]?.textContent.trim(),
        mine: document.querySelectorAll('.slot-item.is-mine').length,
        claimButtons: document.querySelectorAll('.mini-btn.is-primary').length,
        specialRows: [...document.querySelectorAll('.period-cell')].filter((el) => el.textContent.includes('早测') || el.textContent.includes('晚修')).length,
      }))()`,
    )
    console.log('CLASS_STATE', JSON.stringify(classState))
    if (classState.selected !== '高三3班' || classState.mine !== 6 || classState.claimButtons < 1 || classState.specialRows !== 2) {
      throw new Error(`班级课表状态不符合预期：${JSON.stringify(classState)}`)
    }
    await capture(client, 's3-timetable-class-1366.png')

    await evaluate(client, 'document.querySelector(".mini-btn.is-primary").click()')
    await waitFor(
      client,
      '认领早测成功',
      `[...document.querySelectorAll('.mini-btn')].some((el) => el.textContent.includes('取消认领'))`,
    )
    await evaluate(
      client,
      `(() => {
        const btn = [...document.querySelectorAll('.mini-btn')].find((el) => el.textContent.includes('取消认领'));
        if (!btn) throw new Error('未找到取消认领按钮');
        btn.click();
      })()`,
    )
    await waitFor(
      client,
      '取消认领成功',
      `![...document.querySelectorAll('.mini-btn')].some((el) => el.textContent.includes('取消认领'))`,
    )
    console.log('CLAIM_AND_RELEASE_OK')
    await sleep(3400)

    await clickByText(client, '.segmented button', '年级课表')
    await waitFor(client, '年级课表', 'Boolean(document.querySelector(".grade-grid"))')
    await clickByText(client, '.day-tab', '周三')
    await waitFor(
      client,
      '周三我的课',
      `document.querySelector('.day-tab.active')?.textContent.includes('周三') && document.querySelectorAll('.grade-grid .slot-item.is-mine').length >= 1`,
    )
    await sleep(300)
    const gradeState = await evaluate(
      client,
      `(() => ({
        classes: document.querySelectorAll('.class-head').length,
        dayTabs: document.querySelectorAll('.day-tab').length,
        mine: document.querySelectorAll('.grade-grid .slot-item.is-mine').length,
        totalSlots: document.querySelectorAll('.grade-grid .slot-item').length,
      }))()`,
    )
    console.log('GRADE_STATE', JSON.stringify(gradeState))
    if (gradeState.classes !== 6 || gradeState.dayTabs !== 7 || gradeState.mine < 1) {
      throw new Error(`年级课表状态不符合预期：${JSON.stringify(gradeState)}`)
    }
    await capture(client, 's3-timetable-grade-1366.png')

    await evaluate(client, 'document.querySelector(".nav-arrow[aria-label=\\"下一周\\"]").click()')
    await waitFor(client, '切到下一周', 'document.querySelector(".week-state")?.textContent.trim() === "非本周"')
    await evaluate(client, 'document.querySelector(".today-btn").click()')
    await waitFor(client, '回到本周', 'document.querySelector(".week-state")?.textContent.trim() === "本周"')
    console.log('WEEK_SWITCH_OK')

    // 导入预览：年级课表 -> 280 条；教师课表 -> 选择李军庭 -> 6 条；不实际提交。
    await clickByText(client, '.top-actions .btn.primary', '导入课表')
    await waitFor(client, '导入弹窗', 'Boolean(document.querySelector(".modal-card"))')
    const modalState = await evaluate(
      client,
      `(() => ({
        kinds: document.querySelectorAll('.kind-option').length,
        steps: document.querySelectorAll('.import-steps li').length,
        hasFileInput: Boolean(document.querySelector('.modal-card input[type="file"]')),
      }))()`,
    )
    console.log('MODAL_STATE', JSON.stringify(modalState))
    if (modalState.kinds !== 2 || modalState.steps !== 3 || !modalState.hasFileInput) {
      throw new Error(`导入弹窗状态不符合预期：${JSON.stringify(modalState)}`)
    }

    await setFileInput(client, '.modal-card input[type="file"]', gradeFile)
    await waitFor(client, '已选择年级课表', 'Boolean(document.querySelector(".file-chosen"))')
    await clickByText(client, '.modal-footer .btn.primary', '解析并预览')
    await waitFor(
      client,
      '年级课表预览统计',
      `[...document.querySelectorAll('.preview-stats .stat-card')].some((el) => el.querySelector('span')?.textContent.trim() === '课程' && el.querySelector('strong')?.textContent.trim() === '280')`,
      30000,
    )
    const gradePreview = await evaluate(
      client,
      `(() => ({
        stats: [...document.querySelectorAll('.preview-stats .stat-card')].map((el) => el.textContent.replace(/\\s+/g, ' ').trim()),
        classChips: document.querySelectorAll('.class-chips .chip').length,
        rows: document.querySelectorAll('.preview-table tbody tr').length,
        issues: document.querySelectorAll('.issue-panel .issue-list li').length,
      }))()`,
    )
    console.log('GRADE_PREVIEW', JSON.stringify(gradePreview))
    if (gradePreview.classChips !== 6 || gradePreview.rows < 1 || gradePreview.issues !== 0) {
      throw new Error(`年级课表预览不符合预期：${JSON.stringify(gradePreview)}`)
    }
    await capture(client, 's3-import-preview-grade-1366.png')

    await clickByText(client, '.modal-footer .btn.ghost', '重新选择')
    await waitFor(client, '回到选择文件步骤', 'Boolean(document.querySelector(".kind-option"))')
    await clickByText(client, '.kind-option', '教师课表')
    await setFileInput(client, '.modal-card input[type="file"]', teacherFile)
    await waitFor(client, '已选择教师课表', 'Boolean(document.querySelector(".file-chosen"))')
    await clickByText(client, '.modal-footer .btn.primary', '解析并预览')
    await waitFor(client, '教师块下拉框', 'Boolean(document.querySelector("#teacher-block-select"))', 30000)
    await selectByText(client, '#teacher-block-select', '李军庭')
    await waitFor(
      client,
      '教师课表预览统计',
      `[...document.querySelectorAll('.preview-stats .stat-card')].some((el) => el.querySelector('span')?.textContent.trim() === '课程' && el.querySelector('strong')?.textContent.trim() === '6')`,
      30000,
    )
    const teacherPreview = await evaluate(
      client,
      `(() => ({
        note: document.querySelector('.picker-note')?.textContent.replace(/\\s+/g, ' ').trim(),
        stats: [...document.querySelectorAll('.preview-stats .stat-card')].map((el) => el.textContent.replace(/\\s+/g, ' ').trim()),
        canCommit: !document.querySelector('.modal-footer .btn.primary')?.disabled,
      }))()`,
    )
    console.log('TEACHER_PREVIEW', JSON.stringify(teacherPreview))
    if (!teacherPreview.note.includes('李军庭') || !teacherPreview.canCommit) {
      throw new Error(`教师课表预览不符合预期：${JSON.stringify(teacherPreview)}`)
    }
    await capture(client, 's3-import-preview-teacher-1366.png')

    await evaluate(client, 'document.querySelector(".close-btn").click()')
    await waitFor(client, '关闭导入弹窗', '!document.querySelector(".modal-card")')
    console.log('IMPORT_PREVIEW_OK')

    // 1920×1080 课表页
    await setViewport(client, 1920, 1080)
    await openTimetable(client)
    await clickByText(client, '.segmented button', '班级课表')
    await waitFor(client, '宽屏班级课表', 'Boolean(document.querySelector(".week-grid"))')
    await selectByText(client, '.context-select', '高三3班')
    await sleep(500)
    await checkNoOverflow(client, '1920 班级课表')
    await capture(client, 's3-timetable-class-1920.png')
    console.log('WIDE_OK')

    await clickByText(client, '.back-btn', '返回教学')
    await waitFor(client, '返回教学首页', 'Boolean(document.querySelector(".workbench-head h1"))')
    console.log('BACK_OK')

    console.log('ALL_TIMETABLE_CHECKS_PASSED')
  } finally {
    if (client) {
      client.close()
    }
    edge.kill()
    await sleep(400)
    await rm(tempDir, { recursive: true, force: true }).catch(() => {})
  }
}

main().catch((error) => {
  console.error('TIMETABLE_SMOKE_FAILED', error)
  process.exitCode = 1
})
