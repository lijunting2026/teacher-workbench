// S6 成长与总结冒烟验收：档案与提醒、活动图片、课后复盘、总结聚合/证据/导出。
// 用法：node scripts/growth-smoke.mjs

import { execFileSync, spawn } from 'node:child_process'
import { mkdir, mkdtemp, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'

const ROOT = process.cwd()
const EDGE_PATH = process.env.EDGE_PATH || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
const DEBUG_PORT = 9338
const BASE_URL = process.env.WORKBENCH_URL || 'http://127.0.0.1:5173'
const OUTPUT_DIR = path.resolve('demo/preview-2026-12-21')
const PYTHON = path.resolve('backend/.venv/Scripts/python.exe')
const DB_PATH = path.resolve('backend/data/teacher_workbench.db')
const DATA_DIR = path.resolve('backend/data')
const PREFIX = '【S6冒烟】'

const RECORD_TITLE = `${PREFIX}高中数学教师资格证`
const TEMP_RECORD_TITLE = `${PREFIX}待删除测试档案`
const ACTIVITY_TITLE = `${PREFIX}函数与生活主题班会`
const LESSON_TITLE = `${PREFIX}函数的单调性`
const SUMMARY_TITLE = `${PREFIX}月度工作总结`
const REFLECTION_TEXT = `${PREFIX}图像引入后学生能主动说出单调区间。`
const REFLECTION_NEXT = `${PREFIX}下节课先安排 5 分钟作差变形小练。`
const PNG_BASE64 =
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Wl2nWQAAAAASUVORK5CYII='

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

function localDateIso() {
  return new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Shanghai' }).format(new Date())
}

function addDaysIso(iso, delta) {
  const date = new Date(`${iso}T00:00:00Z`)
  date.setUTCDate(date.getUTCDate() + delta)
  return date.toISOString().slice(0, 10)
}

function runCleanup() {
  const code = `
import os, shutil, sqlite3, sys

db = sqlite3.connect(sys.argv[1], timeout=10)
prefix = sys.argv[2]
data_dir = sys.argv[3]
row = db.execute("select id from users where lower(username) = 'teacher'").fetchone()
if not row:
    print("NO_TEACHER")
    sys.exit(0)
uid = row[0]
db.execute("PRAGMA foreign_keys = OFF")

def ids(sql, params):
    return [item[0] for item in db.execute(sql, params).fetchall()]

def delete_in(table, column, values):
    if not values:
        return 0
    marks = ",".join("?" for _ in values)
    return db.execute(f"delete from {table} where {column} in ({marks})", values).rowcount

activity_ids = ids("select id from education_activities where owner_id = ? and title like ?", (uid, prefix + "%"))
summary_ids = ids("select id from work_summaries where owner_id = ? and title like ?", (uid, prefix + "%"))
lesson_ids = ids("select id from lesson_plans where owner_id = ? and title like ?", (uid, prefix + "%"))

removed = {}
removed["activity_images"] = delete_in("activity_images", "activity_id", activity_ids)
removed["education_activities"] = delete_in("education_activities", "id", activity_ids)
removed["growth_records"] = db.execute(
    "delete from growth_records where owner_id = ? and (title like ? or title like ?)",
    (uid, prefix + "%", prefix + "%"),
).rowcount
removed["after_class_reflections"] = db.execute(
    "delete from after_class_reflections where owner_id = ? and (smooth like ? or lesson_title like ? or next_adjustment like ?)",
    (uid, prefix + "%", prefix + "%", prefix + "%"),
).rowcount
removed["work_summary_evidences"] = delete_in("work_summary_evidences", "summary_id", summary_ids)
removed["work_summary_sections"] = delete_in("work_summary_sections", "summary_id", summary_ids)
removed["work_summary_versions"] = delete_in("work_summary_versions", "summary_id", summary_ids)
removed["work_summaries"] = delete_in("work_summaries", "id", summary_ids)
removed["lesson_plan_resource_links"] = delete_in("lesson_plan_resource_links", "lesson_plan_id", lesson_ids)
removed["lesson_plans"] = delete_in("lesson_plans", "id", lesson_ids)
try:
    removed["notifications"] = db.execute(
        "delete from notifications where owner_id = ? and (title like ? or body like ?)",
        (uid, "%" + prefix + "%", "%" + prefix + "%"),
    ).rowcount
except sqlite3.Error:
    pass
db.commit()
db.close()

for activity_id in activity_ids:
    shutil.rmtree(os.path.join(data_dir, "growth", uid, activity_id), ignore_errors=True)

print("S6_SMOKE_CLEANUP", {key: value for key, value in removed.items() if value})
`
  const output = execFileSync(PYTHON, ['-c', code, DB_PATH, PREFIX, DATA_DIR], {
    encoding: 'utf8',
    stdio: ['ignore', 'pipe', 'pipe'],
  })
  console.log(output.trim())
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

async function waitFor(client, description, expression, timeout = 18000) {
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

async function capture(client, fileName, settleMs = 0) {
  if (settleMs > 0) {
    await sleep(settleMs)
  }
  await evaluate(client, 'window.scrollTo(0, 0)')
  await sleep(180)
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
    'location.pathname === "/today" && Boolean(document.querySelector(".today-grid"))',
    18000,
  )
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

async function clickInNamedRow(client, rowSelector, nameSelector, value, actionSelector) {
  await evaluate(
    client,
    `(() => {
      const row = [...document.querySelectorAll(${JSON.stringify(rowSelector)})]
        .find((item) => item.querySelector(${JSON.stringify(nameSelector)})?.textContent.trim() === ${JSON.stringify(value)});
      if (!row) throw new Error('未找到目标行：' + ${JSON.stringify(value)});
      const target = row.querySelector(${JSON.stringify(actionSelector)});
      if (!target) throw new Error('未找到行内操作：' + ${JSON.stringify(actionSelector)});
      target.click();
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

async function setFieldByLabel(client, labelText, value) {
  await evaluate(
    client,
    `(() => {
      const labels = [...document.querySelectorAll('.cls-field')];
      const label = labels.find((item) => item.querySelector(':scope > span')?.textContent.trim().includes(${JSON.stringify(labelText)}));
      if (!label) throw new Error('未找到字段：' + ${JSON.stringify(labelText)});
      const element = label.querySelector('input, textarea, select');
      if (!element) throw new Error('字段内没有可编辑控件：' + ${JSON.stringify(labelText)});
      const prototype = element instanceof HTMLTextAreaElement
        ? HTMLTextAreaElement.prototype
        : element instanceof HTMLSelectElement
          ? HTMLSelectElement.prototype
          : HTMLInputElement.prototype;
      const setter = Object.getOwnPropertyDescriptor(prototype, 'value').set;
      setter.call(element, ${JSON.stringify(String(value))});
      element.dispatchEvent(new Event('input', { bubbles: true }));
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

async function returnGrowthHome(client) {
  await click(client, '.growth-back-btn')
  await waitFor(
    client,
    '返回成长首页',
    'location.pathname === "/growth" && !location.search && document.querySelectorAll(".growth-home .work-item.is-clickable").length === 5',
  )
}

async function main() {
  await mkdir(OUTPUT_DIR, { recursive: true })
  runCleanup()

  const workDir = await mkdtemp(path.join(tmpdir(), 'teacher-workbench-s6-'))
  const pngPath = path.join(workDir, 'activity.png')
  await writeFile(pngPath, Buffer.from(PNG_BASE64, 'base64'))

  const userDataDir = await mkdtemp(path.join(tmpdir(), 'teacher-workbench-s6-edge-'))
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

    await setViewport(client, 1366, 768)
    await navigate(client, '/login')
    await submitLogin(client, 'teacher', 'teacher123')

    const today = localDateIso()
    const issuedOn = addDaysIso(today, -30)
    const expiresOn = addDaysIso(today, 20)

    const lesson = await evaluate(
      client,
      `(async () => {
        const response = await fetch('/api/v1/teaching/lesson-plans', {
          method: 'POST',
          credentials: 'include',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            title: ${JSON.stringify(LESSON_TITLE)},
            lesson_date: ${JSON.stringify(today)},
            key_points: '函数单调性定义与作差证明',
            reflection: '定义辨析需要增加反例。',
          }),
        });
        if (!response.ok) throw new Error('创建测试教案失败：' + response.status + ' ' + await response.text());
        return await response.json();
      })()`,
    )
    if (!lesson.id) {
      throw new Error('未取得测试教案 ID')
    }

    // 成长首页
    await navigate(client, '/growth')
    await waitFor(
      client,
      '成长首页加载',
      'Boolean(document.querySelector(".growth-home")) && document.querySelectorAll(".growth-home .work-item.is-clickable").length === 5',
    )
    const homeKeys = await evaluate(
      client,
      '[...document.querySelectorAll(".growth-home .work-item.is-clickable")].map((item) => item.dataset.workKey)',
    )
    const expectedKeys = ['records', 'summaries', 'activities', 'reflection', 'reminders']
    if (JSON.stringify(homeKeys) !== JSON.stringify(expectedKeys)) {
      throw new Error(`成长首页工作项不符合预期：${JSON.stringify(homeKeys)}`)
    }
    await assertNoOverflow(client, '成长首页 1366×768')
    await capture(client, 's6-growth-home-1366.png')
    console.log('GROWTH_HOME_OK')

    // 成长档案：新建、提醒、搜索、编辑、二次确认删除
    await click(client, '.work-item[data-work-key="records"]')
    await waitFor(
      client,
      '打开成长档案',
      'location.search.includes("view=records") && Boolean(document.querySelector(".records-panel"))',
    )
    await waitFor(client, '档案列表加载', '!document.querySelector(".records-panel .cls-loading")')
    await click(client, '.new-record-btn')
    await waitFor(client, '新建档案弹窗', 'Boolean(document.querySelector(".records-panel")) && Boolean(document.querySelector(".cls-modal"))')
    await setSelect(client, '.record-type-select', 'certificate')
    await setFieldByLabel(client, '标题', RECORD_TITLE)
    await setFieldByLabel(client, '颁发 / 签发机构', '自治区教育厅')
    await setFieldByLabel(client, '证书编号', 'JS-2026-S6')
    await setFieldByLabel(client, '取得日期', issuedOn)
    await setFieldByLabel(client, '到期日期', expiresOn)
    await setFieldByLabel(client, '学时', '36')
    await setFieldByLabel(client, '核验状态', 'verified')
    await setFieldByLabel(client, '佐证说明', '证书原件保存在教师档案盒，扫描件在本机。')
    await setFieldByLabel(client, '标签', '资格证，数学，S6')
    await click(client, '.save-record-btn')
    await waitFor(
      client,
      '成长档案创建与提醒',
      `!document.querySelector('.cls-modal') && [...document.querySelectorAll('.growth-record-card')].some((card) => card.querySelector('.growth-card-title')?.textContent.trim() === ${JSON.stringify(RECORD_TITLE)}) && Boolean(document.querySelector('.growth-reminders')) && document.querySelector('.growth-reminders')?.textContent.includes(${JSON.stringify(RECORD_TITLE)})`,
    )
    await assertNoOverflow(client, '成长档案 1366×768')
    await capture(client, 's6-records-1366.png', 3400)

    await setInput(client, '.records-panel .growth-search-input', '教师资格')
    await waitFor(
      client,
      '档案搜索过滤',
      'document.querySelectorAll(".growth-record-card").length === 1',
    )
    await setInput(client, '.records-panel .growth-search-input', '')
    await waitFor(
      client,
      '清空档案搜索',
      'document.querySelectorAll(".growth-record-card").length >= 1',
    )

    await clickInNamedRow(client, '.growth-record-card', '.growth-card-title', RECORD_TITLE, '.edit-record-btn')
    await waitFor(client, '编辑档案弹窗', 'Boolean(document.querySelector(".cls-modal"))')
    await setFieldByLabel(client, '备注与描述', '已核验，原件与扫描件齐全。')
    await click(client, '.save-record-btn')
    await waitFor(
      client,
      '档案编辑保存',
      `!document.querySelector('.cls-modal') && [...document.querySelectorAll('.growth-record-card')].some((card) => card.querySelector('.growth-card-title')?.textContent.trim() === ${JSON.stringify(RECORD_TITLE)} && card.textContent.includes('原件与扫描件齐全'))`,
    )

    await click(client, '.new-record-btn')
    await waitFor(client, '新建待删除档案', 'Boolean(document.querySelector(".cls-modal"))')
    await setFieldByLabel(client, '标题', TEMP_RECORD_TITLE)
    await click(client, '.save-record-btn')
    await waitFor(
      client,
      '待删除档案创建',
      `[
        ...document.querySelectorAll('.growth-record-card')
      ].some((card) => card.querySelector('.growth-card-title')?.textContent.trim() === ${JSON.stringify(TEMP_RECORD_TITLE)})`,
    )
    await clickInNamedRow(client, '.growth-record-card', '.growth-card-title', TEMP_RECORD_TITLE, '.record-delete-btn')
    await waitFor(
      client,
      '进入删除确认态',
      `[
        ...document.querySelectorAll('.growth-record-card')
      ].some((card) => card.querySelector('.growth-card-title')?.textContent.trim() === ${JSON.stringify(TEMP_RECORD_TITLE)} && card.querySelector('.record-delete-btn')?.textContent.includes('确认删除'))`,
    )
    await clickInNamedRow(client, '.growth-record-card', '.growth-card-title', TEMP_RECORD_TITLE, '.record-delete-btn')
    await waitFor(
      client,
      '档案二次确认删除',
      `![...document.querySelectorAll('.growth-record-card')].some((card) => card.querySelector('.growth-card-title')?.textContent.trim() === ${JSON.stringify(TEMP_RECORD_TITLE)})`,
    )
    console.log('RECORDS_OK')

    // 教育活动：新建、上传图片、验证缩略图、删除图片、再次上传保留
    await returnGrowthHome(client)
    await click(client, '.work-item[data-work-key="activities"]')
    await waitFor(
      client,
      '打开教育活动',
      'location.search.includes("view=activities") && Boolean(document.querySelector(".activities-panel"))',
    )
    await waitFor(client, '活动列表加载', '!document.querySelector(".activities-panel .cls-loading")')
    await click(client, '.new-activity-btn')
    await waitFor(client, '新建活动弹窗', 'Boolean(document.querySelector(".cls-modal"))')
    await setFieldByLabel(client, '活动标题', ACTIVITY_TITLE)
    await setFieldByLabel(client, '我的角色', '组织者')
    await setFieldByLabel(client, '活动日期', today)
    await setFieldByLabel(client, '地点', '高二4班教室')
    await setFieldByLabel(client, '参与范围', '全班学生')
    await setFieldByLabel(client, '过程描述', '围绕函数模型在生活中的应用开展讨论。')
    await setFieldByLabel(client, '活动成效', '学生完成 3 组情境建模展示。')
    await setFieldByLabel(client, '标签', '班会，函数，S6')
    await click(client, '.save-activity-btn')
    await waitFor(
      client,
      '教育活动创建',
      `!document.querySelector('.cls-modal') && [...document.querySelectorAll('.growth-activity-card')].some((card) => card.querySelector('.growth-card-title')?.textContent.trim() === ${JSON.stringify(ACTIVITY_TITLE)})`,
    )
    await setInput(client, '.growth-activity-caption-input', '班会现场')
    await setFileInput(client, '.growth-upload-btn input[type=file]', pngPath)
    await waitFor(
      client,
      '活动图片上传并显示',
      'Boolean(document.querySelector(".growth-activity-photo img")) && document.querySelector(".growth-activity-photo img").complete && document.querySelector(".growth-activity-photo img").naturalWidth > 0 && document.querySelector(".growth-activity-photo")?.textContent.includes("班会现场")',
      18000,
    )
    await assertNoOverflow(client, '教育活动 1366×768')
    await capture(client, 's6-activities-1366.png', 3400)
    await click(client, '.growth-photo-delete')
    await waitFor(client, '图片进入确认态', 'document.querySelector(".growth-photo-delete")?.textContent.includes("确认")')
    await click(client, '.growth-photo-delete')
    await waitFor(client, '图片删除', '!document.querySelector(".growth-activity-photo")')
    await setInput(client, '.growth-activity-caption-input', '班会现场留档')
    await setFileInput(client, '.growth-upload-btn input[type=file]', pngPath)
    await waitFor(
      client,
      '再次上传活动图片',
      'Boolean(document.querySelector(".growth-activity-photo img")) && document.querySelector(".growth-activity-photo")?.textContent.includes("班会现场留档")',
    )
    console.log('ACTIVITIES_OK')

    // 课后复盘：任填一项即可保存，再编辑补充
    await returnGrowthHome(client)
    await click(client, '.work-item[data-work-key="reflection"]')
    await waitFor(
      client,
      '打开课后复盘',
      'location.search.includes("view=reflection") && Boolean(document.querySelector(".reflections-panel"))',
    )
    await waitFor(client, '复盘列表加载', '!document.querySelector(".reflections-panel .cls-loading")')
    await setFieldByLabel(client, '课题 / 课堂标题', LESSON_TITLE)
    await setInput(client, '.reflection-smooth-input', REFLECTION_TEXT)
    await click(client, '.save-reflection-btn')
    await waitFor(
      client,
      '课后复盘保存',
      `Boolean(document.querySelector('.growth-reflection-card')) && document.querySelector('.growth-reflection-card')?.textContent.includes(${JSON.stringify(REFLECTION_TEXT)})`,
    )
    await click(client, '.edit-reflection-btn')
    await waitFor(client, '复盘回填编辑', `document.querySelector('.reflection-smooth-input')?.value === ${JSON.stringify(REFLECTION_TEXT)}`)
    await setInput(client, '.reflection-next-input', REFLECTION_NEXT)
    await click(client, '.save-reflection-btn')
    await waitFor(
      client,
      '课后复盘编辑保存',
      `document.querySelector('.growth-reflection-card')?.textContent.includes(${JSON.stringify(REFLECTION_NEXT)})`,
    )
    await assertNoOverflow(client, '课后复盘 1366×768')
    await capture(client, 's6-reflections-1366.png', 3400)
    console.log('REFLECTIONS_OK')

    // 工作总结：生成、8 段、证据跳转、编辑定稿、导出
    await returnGrowthHome(client)
    await click(client, '.work-item[data-work-key="summaries"]')
    await waitFor(
      client,
      '打开工作总结',
      'location.search.includes("view=summaries") && Boolean(document.querySelector(".summaries-panel"))',
    )
    await waitFor(client, '总结列表加载', '!document.querySelector(".growth-summary-list-card .cls-loading")')
    await setInput(client, '.growth-summary-generator input[type="text"]', SUMMARY_TITLE)
    await click(client, '.growth-summary-generate-btn')
    await waitFor(
      client,
      '生成月度总结',
      `Boolean(document.querySelector('.growth-summary-section')) && document.querySelectorAll('.growth-summary-section').length === 8 && document.querySelector('.growth-summary-title-input')?.value === ${JSON.stringify(SUMMARY_TITLE)} && document.querySelector('.growth-summary-head-card')?.textContent.includes('条真实记录')`,
      24000,
    )
    const summaryState = await evaluate(
      client,
      `(() => ({
        sections: document.querySelectorAll('.growth-summary-section').length,
        title: document.querySelector('.growth-summary-title-input')?.value ?? '',
        stats: document.querySelector('.growth-summary-stats')?.textContent ?? '',
        sourceCount: Number((document.querySelector('.growth-summary-stats')?.textContent.match(/(\\d+) 条真实记录/) || [0, 0])[1]),
        aiDisabled: Boolean(document.querySelector('.ai-polish-btn')?.disabled),
        aiText: document.querySelector('.growth-summary-head-card')?.textContent ?? '',
      }))()`,
    )
    console.log('SUMMARY_STATE', JSON.stringify(summaryState))
    if (summaryState.sections !== 8 || summaryState.sourceCount < 3) {
      throw new Error(`总结生成结果异常：${JSON.stringify(summaryState)}`)
    }
    if (!summaryState.aiDisabled && !summaryState.aiText.includes('DeepSeek')) {
      throw new Error('AI 状态提示缺失')
    }
    await assertNoOverflow(client, '工作总结 1366×768')
    await capture(client, 's6-summaries-1366.png', 3400)

    // 证据可点击并跳转到原始记录
    await evaluate(
      client,
      `document.querySelector('.growth-summary-section[data-section-key="teaching"] details summary')?.click()`,
    )
    await waitFor(
      client,
      '教学证据展开',
      'Boolean(document.querySelector(".growth-summary-section[data-section-key=teaching] .growth-evidence-item"))',
    )
    const evidenceRoute = await evaluate(
      client,
      `(() => {
        const button = document.querySelector('.growth-summary-section[data-section-key="teaching"] .growth-evidence-item');
        if (!button) return null;
        return button.textContent.trim();
      })()`,
    )
    await click(client, '.growth-summary-section[data-section-key="teaching"] .growth-evidence-item')
    await waitFor(
      client,
      '证据跳转到教学备课',
      'location.pathname === "/teaching" && location.search.includes("view=lesson-prep")',
    )
    console.log('EVIDENCE_JUMP_OK', evidenceRoute)

    await navigate(client, '/growth?view=summaries')
    await waitFor(
      client,
      '返回总结详情',
      'Boolean(document.querySelector(".growth-summary-section")) && document.querySelectorAll(".growth-summary-section").length === 8',
    )

    const overviewSelector = '.growth-summary-section[data-section-key="overview"] textarea'
    const overviewText = await evaluate(client, `document.querySelector(${JSON.stringify(overviewSelector)})?.value ?? ''`)
    await setInput(client, overviewSelector, `${overviewText}\n手动补充：S6 冒烟教师审定记录。`)
    await setSelect(client, '.summary-status-select', 'final')
    await click(client, '.save-summary-btn')
    await waitFor(
      client,
      '总结保存并定稿',
      'document.querySelector(".growth-summary-head-card")?.textContent.includes("已定稿") && document.querySelector(".growth-summary-stats")?.textContent.includes("v2") && document.querySelectorAll(".growth-version-item").length >= 2',
      18000,
    )
    await capture(client, 's6-summaries-edited-1366.png', 3400)

    await click(client, '.export-docx-btn')
    await sleep(1200)
    await click(client, '.export-pdf-btn')
    await sleep(1200)
    const exportState = await evaluate(
      client,
      `(async () => {
        const list = await (await fetch('/api/v1/growth/summaries', { credentials: 'include' })).json();
        const target = list.find((item) => item.title === ${JSON.stringify(SUMMARY_TITLE)});
        if (!target) throw new Error('未找到已生成总结');
        const docx = await fetch('/api/v1/growth/summaries/' + target.id + '/export?format=docx', { credentials: 'include' });
        const docxBytes = new Uint8Array(await docx.arrayBuffer());
        const pdf = await fetch('/api/v1/growth/summaries/' + target.id + '/export?format=pdf', { credentials: 'include' });
        const pdfBytes = new Uint8Array(await pdf.arrayBuffer());
        return {
          docxStatus: docx.status,
          docxSize: docxBytes.length,
          docxMagic: String.fromCharCode(...docxBytes.slice(0, 2)),
          pdfStatus: pdf.status,
          pdfSize: pdfBytes.length,
          pdfMagic: String.fromCharCode(...pdfBytes.slice(0, 5)),
        };
      })()`,
    )
    console.log('EXPORT_STATE', JSON.stringify(exportState))
    if (
      exportState.docxStatus !== 200 ||
      exportState.docxMagic !== 'PK' ||
      exportState.pdfStatus !== 200 ||
      exportState.pdfMagic !== '%PDF-'
    ) {
      throw new Error(`总结导出异常：${JSON.stringify(exportState)}`)
    }
    console.log('SUMMARIES_OK')

    // 宽屏成长首页与总结页
    await setViewport(client, 1920, 1080)
    await navigate(client, '/growth')
    await waitFor(
      client,
      '宽屏成长首页',
      'document.querySelectorAll(".growth-home .work-item.is-clickable").length === 5',
    )
    await assertNoOverflow(client, '成长首页 1920×1080')
    await capture(client, 's6-growth-home-1920.png')

    await navigate(client, '/growth?view=summaries')
    await waitFor(
      client,
      '宽屏总结页',
      'Boolean(document.querySelector(".growth-summary-section")) && document.querySelectorAll(".growth-summary-section").length === 8',
    )
    await assertNoOverflow(client, '工作总结 1920×1080')
    await capture(client, 's6-summaries-1920.png')

    const hasClassroomInteraction = await evaluate(client, 'document.body.innerText.includes("课堂互动")')
    if (hasClassroomInteraction) {
      throw new Error('页面中仍出现已取消的课堂互动模块')
    }
    console.log('WIDE_AND_GLOBAL_OK')
    console.log('ALL_GROWTH_CHECKS_PASSED')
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
  console.error('GROWTH_SMOKE_FAILED', error)
  process.exitCode = 1
})
