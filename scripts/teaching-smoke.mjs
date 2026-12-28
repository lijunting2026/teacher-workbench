// S5 教学冒烟验收：资源、备课/学期计划、作业、考试/成绩/错题/学情、A4 打印与 PDF、调代课与今日联动。
// 用法：node scripts/teaching-smoke.mjs

import { execFileSync, spawn } from 'node:child_process'
import { mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'

const ROOT = process.cwd()
const EDGE_PATH = process.env.EDGE_PATH || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
const DEBUG_PORT = 9337
const BASE_URL = process.env.WORKBENCH_URL || 'http://127.0.0.1:5173'
const OUTPUT_DIR = path.resolve('demo/preview-2026-12-21')
const PYTHON = path.resolve('backend/.venv/Scripts/python.exe')
const DB_PATH = path.resolve('backend/data/teacher_workbench.db')
const PREFIX = '【S5冒烟】'
const TEST_CLASS_NAME = `${PREFIX}99班`

const RESOURCE_TITLE = `${PREFIX}函数单调性课件`
const LESSON_TITLE = `${PREFIX}函数的单调性`
const TERM_TITLE = `${PREFIX}函数与导数单元计划`
const ANSWER_TITLE = `${PREFIX}函数单调性分层练习`
const EXAM_NAME = `${PREFIX}10月月考`
const PRINT_TITLE = `${PREFIX}高二数学月考试卷`
const WRONG_POINT = `${PREFIX}函数单调性定义`
const ADJUST_REASON = `${PREFIX}临时增加测试`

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

function weekdayIso(iso) {
  const day = new Date(`${iso}T00:00:00Z`).getUTCDay()
  return day === 0 ? 7 : day
}

function weekStartIso(iso) {
  const shifted = new Date(`${iso}T00:00:00Z`)
  shifted.setUTCDate(shifted.getUTCDate() - (weekdayIso(iso) - 1))
  return shifted.toISOString().slice(0, 10)
}

function runCleanup() {
  const code = `
import sqlite3, sys

db = sqlite3.connect(sys.argv[1], timeout=10)
prefix = sys.argv[2]
class_name = sys.argv[3]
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
    cursor = db.execute(f"delete from {table} where {column} in ({marks})", values)
    return cursor.rowcount

class_ids = ids("select id from school_classes where name = ? or name like ?", (class_name, prefix + "%"))
student_ids = ids(
    "select id from students where class_id in (" + ",".join("?" for _ in class_ids) + ")" if class_ids else "select id from students where 1 = 0",
    class_ids,
)
lesson_ids = ids(
    "select id from lesson_plans where owner_id = ? and (title like ? or class_id in (" + ",".join("?" for _ in class_ids) + "))"
    if class_ids else "select id from lesson_plans where owner_id = ? and title like ?",
    [uid, prefix + "%", *class_ids] if class_ids else [uid, prefix + "%"],
)
resource_ids = ids("select id from teaching_resources where owner_id = ? and title like ?", (uid, prefix + "%"))
exam_ids = ids(
    "select id from exams where owner_id = ? and (name like ? or class_id in (" + ",".join("?" for _ in class_ids) + "))"
    if class_ids else "select id from exams where owner_id = ? and name like ?",
    [uid, prefix + "%", *class_ids] if class_ids else [uid, prefix + "%"],
)
assignment_ids = ids(
    "select id from assignments where owner_id = ? and (title like ? or class_id in (" + ",".join("?" for _ in class_ids) + "))"
    if class_ids else "select id from assignments where owner_id = ? and title like ?",
    [uid, prefix + "%", *class_ids] if class_ids else [uid, prefix + "%"],
)
print_ids = ids("select id from print_documents where owner_id = ? and title like ?", (uid, prefix + "%"))
term_ids = ids("select id from term_plan_items where owner_id = ? and title like ?", (uid, prefix + "%"))
wrong_ids = ids(
    "select id from wrong_questions where owner_id = ? and (knowledge_point like ? or exam_id in (" + ",".join("?" for _ in exam_ids) + ") or class_id in (" + ",".join("?" for _ in class_ids) + "))"
    if exam_ids and class_ids else "select id from wrong_questions where owner_id = ? and knowledge_point like ?",
    [uid, prefix + "%", *exam_ids, *class_ids] if exam_ids and class_ids else [uid, prefix + "%"],
)
report_ids = ids(
    "select id from learning_reports where owner_id = ? and (title like ? or exam_id in (" + ",".join("?" for _ in exam_ids) + ") or class_id in (" + ",".join("?" for _ in class_ids) + "))"
    if exam_ids and class_ids else "select id from learning_reports where owner_id = ? and title like ?",
    [uid, prefix + "%", *exam_ids, *class_ids] if exam_ids and class_ids else [uid, prefix + "%"],
)
adjustment_ids = ids("select id from teaching_adjustments where owner_id = ? and reason like ?", (uid, prefix + "%"))
paper_ids = ids("select id from assessment_papers where owner_id = ? and title like ?", (uid, prefix + "%"))
question_ids = ids(
    "select id from assessment_questions where paper_id in (" + ",".join("?" for _ in paper_ids) + ")"
    if paper_ids else "select id from assessment_questions where 1 = 0",
    paper_ids,
)
record_ids = ids(
    "select id from grading_records where paper_id in (" + ",".join("?" for _ in paper_ids) + ")"
    if paper_ids else "select id from grading_records where 1 = 0",
    paper_ids,
)
bank_ids = ids(
    "select id from question_bank_items where owner_id = ? and (prompt like ? or source_question_id in (" + ",".join("?" for _ in question_ids) + "))"
    if question_ids else "select id from question_bank_items where owner_id = ? and prompt like ?",
    [uid, prefix + "%", *question_ids] if question_ids else [uid, prefix + "%"],
)
basket_conds = ["prompt like ?"]
basket_params = [uid, prefix + "%"]
if bank_ids:
    basket_conds.append("bank_item_id in (" + ",".join("?" for _ in bank_ids) + ")")
    basket_params.extend(bank_ids)
if question_ids:
    basket_conds.append("source_question_id in (" + ",".join("?" for _ in question_ids) + ")")
    basket_params.extend(question_ids)
basket_ids = ids(
    "select id from practice_basket_items where owner_id = ? and (" + " or ".join(basket_conds) + ")",
    basket_params,
)

removed = {}
removed["student_targets"] = delete_in("student_targets", "student_id", student_ids)
removed["exam_scores"] = delete_in("exam_scores", "exam_id", exam_ids) + delete_in("exam_scores", "student_id", student_ids)
removed["wrong_questions"] = delete_in("wrong_questions", "id", wrong_ids)
removed["learning_reports"] = delete_in("learning_reports", "id", report_ids)
removed["link_lesson_resource"] = delete_in("lesson_plan_resource_links", "lesson_plan_id", lesson_ids) + delete_in("lesson_plan_resource_links", "resource_id", resource_ids)
removed["assignments"] = delete_in("assignments", "id", assignment_ids)
removed["exams"] = delete_in("exams", "id", exam_ids)
removed["lesson_plans"] = delete_in("lesson_plans", "id", lesson_ids)
removed["resources"] = delete_in("teaching_resources", "id", resource_ids)
removed["term_plan_items"] = delete_in("term_plan_items", "id", term_ids)
removed["print_documents"] = delete_in("print_documents", "id", print_ids)
removed["adjustments"] = delete_in("teaching_adjustments", "id", adjustment_ids)
removed["practice_basket_items"] = delete_in("practice_basket_items", "id", basket_ids)
removed["question_bank_items"] = delete_in("question_bank_items", "id", bank_ids)
removed["grading_items"] = delete_in("grading_items", "record_id", record_ids)
removed["grading_records"] = delete_in("grading_records", "id", record_ids)
removed["assessment_questions"] = delete_in("assessment_questions", "id", question_ids)
removed["assessment_papers"] = delete_in("assessment_papers", "id", paper_ids)
for table in [
    "classroom_layouts",
    "seat_assignments",
    "seat_change_logs",
    "student_timeline_records",
    "family_contact_records",
    "class_weekly_reports",
    "students",
    "timetable_slots",
]:
    if class_ids:
        marks = ",".join("?" for _ in class_ids)
        removed[table] = db.execute(f"delete from {table} where class_id in ({marks})", class_ids).rowcount
removed["school_classes"] = delete_in("school_classes", "id", class_ids)
db.commit()
db.close()
print("CLEANED", {key: value for key, value in removed.items() if value})
`
  const output = execFileSync(PYTHON, ['-c', code, DB_PATH, PREFIX, TEST_CLASS_NAME], {
    encoding: 'utf8',
    stdio: ['ignore', 'pipe', 'pipe'],
  })
  console.log('TEACHING_SMOKE_CLEANUP', output.trim())
}

function generateWorkbookFiles(rosterPath, scoresPath) {
  const code = `
import sys
sys.path.insert(0, sys.argv[3])
from app.services.xlsx_writer import build_xlsx

prefix = sys.argv[4]
class_name = sys.argv[5]
roster_rows = [
    ["学号", "姓名", "性别", "备注"],
    ["20269901", prefix + "张一", "男", ""],
    ["20269902", prefix + "李二", "女", ""],
    ["20269903", prefix + "王三", "男", ""],
]
score_rows = [
    ["2026年秋季学期 10月月考成绩"],
    [],
    ["班级", class_name],
    ["学号", "姓名", "数学成绩", "备注"],
    ["20269901", prefix + "张一", "88", ""],
    ["20269902", prefix + "李二", "0", "实际 0 分"],
    ["20269903", prefix + "王三", "缺考", "缺考"],
    ["20269999", prefix + "赵四", "95", "不在名册"],
]
with open(sys.argv[1], "wb") as handle:
    handle.write(build_xlsx([("学生名册", roster_rows)]))
with open(sys.argv[2], "wb") as handle:
    handle.write(
        build_xlsx(
            [
                ("成绩表", score_rows),
                ("填写说明", [["填写说明"], ["第一张工作表为成绩数据。"]]),
            ]
        )
    )
`
  execFileSync(
    PYTHON,
    ['-c', code, rosterPath, scoresPath, path.resolve('backend'), PREFIX, TEST_CLASS_NAME],
    {
      encoding: 'utf8',
      stdio: ['ignore', 'pipe', 'pipe'],
    },
  )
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

async function clickByText(client, selector, text) {
  await evaluate(
    client,
    `(() => {
      const element = [...document.querySelectorAll(${JSON.stringify(selector)})]
        .find((item) => item.textContent.trim().includes(${JSON.stringify(text)}));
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

async function setFieldInItem(client, itemSelector, index, fieldSelector, value) {
  await evaluate(
    client,
    `(() => {
      const item = document.querySelectorAll(${JSON.stringify(itemSelector)})[${index}];
      if (!item) throw new Error('未找到第 ' + ${index + 1} + ' 个条目');
      const element = item.querySelector(${JSON.stringify(fieldSelector)});
      if (!element) throw new Error('未找到条目内元素：' + ${JSON.stringify(fieldSelector)});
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

async function setSelectByText(client, selector, text) {
  await evaluate(
    client,
    `(() => {
      const element = document.querySelector(${JSON.stringify(selector)});
      if (!element) throw new Error('未找到下拉框：' + ${JSON.stringify(selector)});
      const option = [...element.options].find((item) => item.textContent.trim().includes(${JSON.stringify(text)}));
      if (!option) throw new Error('未找到选项：' + ${JSON.stringify(text)});
      element.value = option.value;
      element.dispatchEvent(new Event('change', { bubbles: true }));
    })()`,
  )
}

async function setCheckbox(client, selector, checked) {
  await evaluate(
    client,
    `(() => {
      const element = document.querySelector(${JSON.stringify(selector)});
      if (!element) throw new Error('未找到勾选框：' + ${JSON.stringify(selector)});
      element.checked = ${checked ? 'true' : 'false'};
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

async function clickInNamedRow(client, rowSelector, nameSelector, value, actionSelector, contains = false) {
  await evaluate(
    client,
    `(() => {
      const row = [...document.querySelectorAll(${JSON.stringify(rowSelector)})].find((item) => {
        const text = item.querySelector(${JSON.stringify(nameSelector)})?.textContent.trim() ?? '';
        return ${contains ? 'text.includes' : 'text ==='}(${JSON.stringify(value)});
      });
      if (!row) throw new Error('未找到目标行：' + ${JSON.stringify(value)});
      const target = row.querySelector(${JSON.stringify(actionSelector)});
      if (!target) throw new Error('未找到行内操作：' + ${JSON.stringify(actionSelector)});
      target.click();
    })()`,
  )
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

async function returnTeachingHome(client) {
  await click(client, '.teaching-top .back-btn')
  await waitFor(
    client,
    '返回教学首页',
    'location.pathname === "/teaching" && !location.search && document.querySelectorAll(".teaching-home .work-item.is-clickable").length === 7',
  )
}

async function seedTestClass(client, rosterPath) {
  const rosterBase64 = (await readFile(rosterPath)).toString('base64')
  return evaluate(
    client,
    `(async () => {
      const binary = atob(${JSON.stringify(rosterBase64)});
      const bytes = new Uint8Array(binary.length);
      for (let index = 0; index < binary.length; index += 1) {
        bytes[index] = binary.charCodeAt(index);
      }
      const file = new File([bytes], 's5-roster.xlsx', {
        type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
      });
      const classResponse = await fetch('/api/v1/class/classes', {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: ${JSON.stringify(TEST_CLASS_NAME)}, grade_name: ${JSON.stringify(PREFIX)}, class_no: 99 }),
      });
      if (!classResponse.ok) {
        throw new Error('创建测试班级失败：' + classResponse.status + ' ' + await classResponse.text());
      }
      const schoolClass = await classResponse.json();
      const query = new URLSearchParams({ class_id: schoolClass.id, filename: 's5-roster.xlsx' });
      const rosterResponse = await fetch('/api/v1/class/roster/commit?' + query.toString(), {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': file.type },
        body: file,
      });
      if (!rosterResponse.ok) {
        throw new Error('导入测试名册失败：' + rosterResponse.status + ' ' + await rosterResponse.text());
      }
      const roster = await rosterResponse.json();
      return { classId: schoolClass.id, roster };
    })()`,
  )
}

async function main() {
  await mkdir(OUTPUT_DIR, { recursive: true })
  runCleanup()

  const workDir = await mkdtemp(path.join(tmpdir(), 'teacher-workbench-s5-'))
  const rosterPath = path.join(workDir, 's5-roster.xlsx')
  const scoresPath = path.join(workDir, 's5-scores.xlsx')
  generateWorkbookFiles(rosterPath, scoresPath)

  const userDataDir = await mkdtemp(path.join(tmpdir(), 'teacher-workbench-s5-edge-'))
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
    const seeded = await seedTestClass(client, rosterPath)
    const testClassId = seeded.classId
    if (!testClassId) {
      throw new Error('未取得测试班级 ID')
    }
    console.log('TEST_CLASS_OK', testClassId)

    const today = localDateIso()
    const weekStart = weekStartIso(today)
    const beforeWeek = await evaluate(
      client,
      `(async () => {
        const response = await fetch('/api/v1/timetable/view?scope=personal&week_start=${weekStart}', { credentials: 'include' });
        if (!response.ok) throw new Error('读取周课表失败');
        const data = await response.json();
        return data.slots.map((slot) => ({
          id: slot.id,
          weekday: slot.weekday,
          start_time: slot.start_time,
          end_time: slot.end_time,
          class_name: slot.class_name,
          subject_name: slot.subject_name,
          period_type: slot.period_type,
          week_pattern: slot.week_pattern,
        }));
      })()`,
    )

    // 教学首页：7 个工作项
    await navigate(client, '/teaching')
    await waitFor(
      client,
      '教学首页加载',
      'Boolean(document.querySelector(".teaching-home")) && document.querySelectorAll(".teaching-home .work-item.is-clickable").length === 7',
    )
    const homeKeys = await evaluate(
      client,
      '[...document.querySelectorAll(".teaching-home .work-item.is-clickable")].map((item) => item.dataset.workKey)',
    )
    const expectedKeys = ['timetable', 'lesson-prep', 'assignments', 'exams', 'print', 'adjustments', 'resources']
    if (JSON.stringify(homeKeys) !== JSON.stringify(expectedKeys)) {
      throw new Error(`教学首页工作项不符合预期：${JSON.stringify(homeKeys)}`)
    }
    await assertNoOverflow(client, '教学首页 1366×768')
    console.log('TEACHING_HOME_OK')

    // 资源：新建、收藏、课堂演示、使用次数、编辑
    await click(client, '.work-item[data-work-key="resources"]')
    await waitFor(
      client,
      '打开教学资源',
      'location.search.includes("view=resources") && Boolean(document.querySelector(".resources-panel"))',
    )
    await waitFor(client, '资源列表加载', '!document.querySelector(".resources-panel .cls-loading")')
    await click(client, '.new-resource-btn')
    await waitFor(client, '新建资源弹窗', 'Boolean(document.querySelector(".resource-modal"))')
    await setInput(client, '.resource-title-input', RESOURCE_TITLE)
    await setInput(client, '.resource-grade-input', '高二')
    await setInput(client, '.resource-tags-input', '函数，单调性，公开课')
    await setInput(client, '.resource-url-input', 'https://example.com/monotonicity')
    await setInput(client, '.resource-local-input', 'D:\\教学资料\\课件\\函数单调性.pptx')
    await setInput(client, '.resource-desc-input', '含图像动态演示，用于函数单调性第一课时。')
    await setInput(
      client,
      '.resource-content-input',
      '观察函数图像，判断单调区间。\\n例题：证明 f(x)=1/x 在 (0,+∞) 上单调递减。',
    )
    await evaluate(client, 'document.querySelector(".resource-modal").requestSubmit()')
    await waitFor(
      client,
      '教学资源创建完成',
      `!document.querySelector('.resource-modal') && [...document.querySelectorAll('.resource-card')].some((card) => card.dataset.resourceTitle === ${JSON.stringify(RESOURCE_TITLE)})`,
    )
    await clickInNamedRow(client, '.resource-card', '.resource-title', RESOURCE_TITLE, '.resource-favorite-btn')
    await waitFor(
      client,
      '资源收藏成功',
      `[...document.querySelectorAll('.resource-card')].some((card) => card.dataset.resourceTitle === ${JSON.stringify(RESOURCE_TITLE)} && card.classList.contains('favorite'))`,
    )
    await clickInNamedRow(client, '.resource-card', '.resource-title', RESOURCE_TITLE, '.resource-use-btn')
    await waitFor(
      client,
      '课堂演示层打开',
      `Boolean(document.querySelector('.resource-presentation-layer')) && document.querySelector('.presentation-title')?.textContent.trim() === ${JSON.stringify(RESOURCE_TITLE)} && document.querySelector('.presentation-content')?.textContent.includes('观察函数图像')`,
    )
    await capture(client, 's5-resource-presentation-1366.png')
    await evaluate(client, 'window.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }))')
    await waitFor(client, '课堂演示层关闭', '!document.querySelector(".resource-presentation-layer")')
    await waitFor(
      client,
      '资源使用次数更新',
      `[...document.querySelectorAll('.resource-card')].some((card) => card.dataset.resourceTitle === ${JSON.stringify(RESOURCE_TITLE)} && card.querySelector('.resource-usage')?.textContent.includes('使用 1 次'))`,
    )
    await clickInNamedRow(client, '.resource-card', '.resource-title', RESOURCE_TITLE, '.resource-edit-btn')
    await waitFor(client, '编辑资源弹窗', 'Boolean(document.querySelector(".resource-modal"))')
    const editTitle = await evaluate(client, 'document.querySelector(".resource-title-input")?.value')
    if (editTitle !== RESOURCE_TITLE) {
      throw new Error(`资源编辑未回填标题：${editTitle}`)
    }
    await setInput(client, '.resource-desc-input', '含图像动态演示，已按课堂反馈修订。')
    await evaluate(client, 'document.querySelector(".resource-modal").requestSubmit()')
    await waitFor(
      client,
      '资源编辑保存',
      `!document.querySelector('.resource-modal') && [...document.querySelectorAll('.resource-card')].some((card) => card.dataset.resourceTitle === ${JSON.stringify(RESOURCE_TITLE)} && card.textContent.includes('已按课堂反馈修订'))`,
    )
    await assertNoOverflow(client, '教学资源 1366×768')
    await capture(client, 's5-resources-1366.png')
    console.log('RESOURCES_OK')

    // 备课：教案关联资源，学期计划新增与编辑
    await returnTeachingHome(client)
    await click(client, '.work-item[data-work-key="lesson-prep"]')
    await waitFor(
      client,
      '打开备课',
      'location.search.includes("view=lesson-prep") && Boolean(document.querySelector(".lesson-prep-panel"))',
    )
    await waitFor(client, '备课数据加载', 'Boolean(document.querySelector(".lesson-layout"))')
    await click(client, '.new-lesson-btn')
    await setInput(client, '.lesson-title-input', LESSON_TITLE)
    await setSelect(client, '.lesson-class-select', testClassId)
    await setInput(client, '.lesson-date-input', today)
    await setSelect(client, '.lesson-status-select', 'ready')
    await setInput(client, '.lesson-objectives-input', '理解函数单调性的定义，会用定义证明简单函数的单调性。')
    await setInput(client, '.lesson-key-input', '单调区间与定义法证明')
    await setInput(client, '.lesson-difficulty-input', '作差变形与符号判断')
    await setInput(client, '.lesson-procedure-input', '图像观察—定义辨析—例题—变式—小结')
    await setInput(client, '.lesson-weak-input', '作差后因式分解不彻底')
    await evaluate(
      client,
      `(() => {
        const checkbox = [...document.querySelectorAll('.lesson-resource-check')]
          .find((item) => item.dataset.resourceTitle === ${JSON.stringify(RESOURCE_TITLE)});
        if (!checkbox) throw new Error('未找到关联资源勾选框');
        if (!checkbox.checked) checkbox.click();
      })()`,
    )
    await waitFor(client, '关联资源已勾选', 'Boolean([...document.querySelectorAll(".lesson-resource-check")].find((item) => item.dataset.resourceTitle === ' + JSON.stringify(RESOURCE_TITLE) + ' && item.checked))')
    await click(client, '.save-lesson-btn')
    await waitFor(
      client,
      '教案保存并选中',
      `[...document.querySelectorAll('.lesson-list-item.active')].some((item) => item.querySelector('.lesson-title')?.textContent.trim() === ${JSON.stringify(LESSON_TITLE)} && item.querySelector('.lesson-item-foot')?.textContent.includes('关联资源 1 个'))`,
    )
    await assertNoOverflow(client, '备课 1366×768')
    await capture(client, 's5-lesson-prep-1366.png')

    await click(client, '.term-tab-btn')
    await waitFor(client, '学期计划列表', 'Boolean(document.querySelector(".new-term-btn"))')
    await click(client, '.new-term-btn')
    await waitFor(client, '新建学期计划弹窗', 'Boolean(document.querySelector(".term-title-input"))')
    await setInput(client, '.term-title-input', TERM_TITLE)
    await setInput(client, '.term-week-input', '5')
    await setInput(client, '.term-focus-input', '单调性、极值与最值，配合分层作业与错题讲评。')
    await evaluate(client, 'document.querySelector(".cls-modal").requestSubmit()')
    await waitFor(
      client,
      '学期计划创建',
      `!document.querySelector('.cls-modal') && [...document.querySelectorAll('.term-item-title')].some((item) => item.textContent.trim() === ${JSON.stringify(TERM_TITLE)})`,
    )
    await clickInNamedRow(client, '.term-item', '.term-item-title', TERM_TITLE, '.term-edit-btn')
    await waitFor(client, '编辑学期计划弹窗', 'Boolean(document.querySelector(".term-title-input"))')
    await setSelect(client, '.term-status-select', 'in_progress')
    await evaluate(client, 'document.querySelector(".cls-modal").requestSubmit()')
    await waitFor(
      client,
      '学期计划编辑保存',
      `!document.querySelector('.cls-modal') && [...document.querySelectorAll('.term-item')].some((row) => row.querySelector('.term-item-title')?.textContent.trim() === ${JSON.stringify(TERM_TITLE)} && row.textContent.includes('进行中'))`,
    )
    await capture(client, 's5-term-plan-1366.png')
    console.log('LESSON_PREP_TERM_OK')

    // 考试：新建、成绩预览、错误行、导入、错题、学情、成绩修改
    await returnTeachingHome(client)
    await click(client, '.work-item[data-work-key="exams"]')
    await waitFor(
      client,
      '打开考试与学情',
      'location.search.includes("view=exams") && Boolean(document.querySelector(".exams-panel"))',
    )
    await waitFor(client, '考试列表加载', '!document.querySelector(".exams-panel .cls-loading")')
    await click(client, '.new-exam-btn')
    await waitFor(client, '新建考试弹窗', 'Boolean(document.querySelector(".exam-modal"))')
    await setInput(client, '.exam-name-input', EXAM_NAME)
    await setSelect(client, '.exam-class-select', testClassId)
    await setInput(client, '.exam-full-input', '100')
    await setInput(client, '.exam-pass-input', '60')
    await setInput(client, '.exam-desc-input', `${PREFIX}用于验证成绩导入与学情。`)
    await evaluate(client, 'document.querySelector(".exam-modal").requestSubmit()')
    await waitFor(
      client,
      '考试创建并加载详情',
      `!document.querySelector('.exam-modal') && document.querySelector('.exam-detail h3')?.textContent.trim() === ${JSON.stringify(EXAM_NAME)} && document.querySelectorAll('.exam-detail .stat-tile').length === 6`,
    )

    await setFileInput(client, '.exam-score-file-input', scoresPath)
    await waitFor(
      client,
      '成绩预览完成',
      'Boolean(document.querySelector(".score-preview-summary")) && document.querySelectorAll(".score-preview-table tbody tr").length === 4',
      25000,
    )
    const previewState = await evaluate(
      client,
      `(() => {
        const chips = [...document.querySelectorAll('.score-preview-summary .cls-chip')].map((item) => item.textContent.replace(/\\s+/g, ' ').trim());
        const rows = [...document.querySelectorAll('.score-preview-table tbody tr')].map((row) => ({
          status: row.dataset.previewStatus,
          text: row.textContent.replace(/\\s+/g, ' ').trim(),
        }));
        return {
          chips,
          rows,
          issues: document.querySelector('.preview-issues')?.textContent ?? '',
          sheets: [...document.querySelectorAll('.score-sheet-select option')].map((item) => item.textContent.trim()),
          selectedSheet: document.querySelector('.score-sheet-select')?.value ?? '',
        };
      })()`,
    )
    console.log('SCORE_PREVIEW', JSON.stringify(previewState))
    if (
      !previewState.chips.some((item) => item.includes('可导入 3')) ||
      !previewState.chips.some((item) => item.includes('错误 1')) ||
      !previewState.issues.includes('赵四') ||
      previewState.sheets.length !== 2 ||
      !previewState.rows.some((row) => row.status === 'error' && row.text.includes('赵四')) ||
      !previewState.rows.some((row) => row.status === 'new' && row.text.includes('李二') && row.text.includes('0 分')) ||
      !previewState.rows.some((row) => row.status === 'missing' && row.text.includes('王三'))
    ) {
      throw new Error(`成绩预览不符合预期：${JSON.stringify(previewState)}`)
    }
    await capture(client, 's5-exams-import-preview-1366.png')

    await click(client, '.commit-scores-btn')
    await waitFor(
      client,
      '成绩导入完成',
      'Boolean(document.querySelector(".commit-result")?.textContent.includes("成绩导入完成")) && document.querySelectorAll(".score-row").length === 3',
      25000,
    )
    const afterImport = await evaluate(
      client,
      `(() => {
        const stats = [...document.querySelectorAll('.exam-stats .stat-tile strong')].map((item) => item.textContent.trim());
        const rows = [...document.querySelectorAll('.score-row')].map((row) => row.textContent.replace(/\\s+/g, ' ').trim());
        return { stats, rows };
      })()`,
    )
    console.log('SCORE_AFTER_IMPORT', JSON.stringify(afterImport))
    if (
      afterImport.stats[0] !== '2 / 3' ||
      afterImport.stats[1] !== '1' ||
      !afterImport.rows.some((row) => row.includes('李二') && row.includes('已录入')) ||
      !afterImport.rows.some((row) => row.includes('王三') && row.includes('未录入'))
    ) {
      throw new Error(`成绩导入结果不符合预期：${JSON.stringify(afterImport)}`)
    }

    // S9-4 汇总对比：指标、10 段分布、平行班、学生名册与画像弹窗
    await click(client, '.exam-tab-overview')
    await waitFor(
      client,
      '汇总对比页加载',
      'Boolean(document.querySelector(".overview-panel .overview-metrics")) && !document.querySelector(".overview-panel .cls-loading")',
    )
    const overviewState = await evaluate(
      client,
      `(() => {
        const metrics = [...document.querySelectorAll('.overview-metrics .overview-metric')]
          .map((item) => item.textContent.replace(/\\s+/g, ' ').trim());
        return {
          metricCount: metrics.length,
          metrics,
          bands: document.querySelectorAll('.overview-distribution .overview-band').length,
          bandTotal: [...document.querySelectorAll('.overview-band-count')]
            .reduce((sum, item) => sum + Number(item.textContent.trim()), 0),
          classHeaders: [...document.querySelectorAll('.overview-class-table thead th')]
            .map((item) => item.textContent.trim()),
          classRows: [...document.querySelectorAll('.overview-class-table tbody tr')]
            .map((row) => row.textContent.replace(/\\s+/g, ' ').trim()),
          classScrollable: (() => {
            const wrap = document.querySelector('.overview-class-table')?.parentElement;
            return wrap ? wrap.scrollWidth > wrap.clientWidth + 1 : true;
          })(),
          studentRows: [...document.querySelectorAll('.overview-student-table tbody tr')]
            .map((row) => row.textContent.replace(/\\s+/g, ' ').trim()),
          studentScrollable: (() => {
            const wrap = document.querySelector('.overview-student-table')?.parentElement;
            return wrap ? wrap.scrollWidth > wrap.clientWidth + 1 : true;
          })(),
          trendScrollable: (() => {
            const list = document.querySelector('.overview-trend-list');
            return list ? list.scrollWidth > list.clientWidth + 1 : true;
          })(),
          profileButtons: document.querySelectorAll('.overview-profile-btn').length,
          bandLabelOverflow: [...document.querySelectorAll('.overview-band')].filter((band) => {
            const label = band.querySelector('.overview-band-label');
            return label && label.getBoundingClientRect().width > band.getBoundingClientRect().width + 0.5;
          }).length,
          itemEmpty: document.querySelector('.overview-panel')?.innerText.includes('暂无分项得分数据') ?? false,
        };
      })()`,
    )
    console.log('S9_OVERVIEW', JSON.stringify(overviewState))
    if (
      overviewState.metricCount !== 7 ||
      !overviewState.metrics[0].includes('44') ||
      !overviewState.metrics[2].includes('50%') ||
      !overviewState.metrics[6].includes('2 / 1') ||
      overviewState.bands !== 10 ||
      overviewState.bandTotal !== 2 ||
      overviewState.classHeaders[3] !== '得分率' ||
      overviewState.classHeaders[4] !== '平均分' ||
      overviewState.classRows.length !== 1 ||
      !overviewState.classRows[0].includes('当前') ||
      overviewState.studentRows.length !== 3 ||
      !overviewState.studentRows.some((row) => row.includes('李二') && row.includes('0')) ||
      !overviewState.studentRows.some((row) => row.includes('王三') && row.includes('未录入')) ||
      overviewState.profileButtons !== 3 ||
      overviewState.bandLabelOverflow !== 0 ||
      overviewState.classScrollable ||
      overviewState.studentScrollable ||
      overviewState.trendScrollable ||
      !overviewState.itemEmpty
    ) {
      throw new Error(`汇总对比展示异常：${JSON.stringify(overviewState)}`)
    }
    await assertNoOverflow(client, '考试汇总对比 1366×768')
    await sleep(3200)
    await evaluate(
      client,
      `(() => {
        const panel = document.querySelector('.overview-panel');
        if (!panel) return;
        window.scrollTo({ top: panel.getBoundingClientRect().top + window.scrollY - 82, behavior: 'instant' });
      })()`,
    )
    await sleep(250)
    await capture(client, 's9-exam-overview-1366.png')
    await evaluate(
      client,
      `(() => {
        const stack = document.querySelector('.overview-stack');
        if (!stack) return;
        window.scrollTo({ top: stack.getBoundingClientRect().top + window.scrollY - 82, behavior: 'instant' });
      })()`,
    )
    await sleep(250)
    await capture(client, 's9-exam-overview-students-1366.png')

    await clickInNamedRow(
      client,
      '.overview-student-table tbody tr',
      '.overview-student-cell strong',
      `${PREFIX}李二`,
      '.overview-profile-btn',
      true,
    )
    await waitFor(
      client,
      '学生画像弹窗加载',
      `Boolean(document.querySelector('.overview-profile-modal')) && document.querySelector('.overview-profile-modal h2')?.textContent.includes('李二') && !document.querySelector('.overview-profile-modal .cls-loading')`,
    )
    const profileState = await evaluate(
      client,
      `(() => {
        const modal = document.querySelector('.overview-profile-modal');
        return {
          title: modal?.querySelector('h2')?.textContent.trim() ?? '',
          summary: [...modal.querySelectorAll('.overview-profile-summary .overview-metric')]
            .map((item) => item.textContent.replace(/\\s+/g, ' ').trim()),
          historyRows: modal.querySelectorAll('.overview-history-table tbody tr').length,
          historyScrollable: (() => {
            const wrap = modal.querySelector('.overview-history-table')?.parentElement;
            return wrap ? wrap.scrollWidth > wrap.clientWidth + 1 : false;
          })(),
          hasEmptyItemTip: modal.innerText.includes('最近一次考试暂无逐题批改数据'),
        };
      })()`,
    )
    console.log('S9_PROFILE', JSON.stringify(profileState))
    if (
      !profileState.title.includes('李二') ||
      !profileState.summary.some((item) => item.includes('0%')) ||
      !profileState.summary.some((item) => item.includes('暂无趋势')) ||
      profileState.historyRows !== 1 ||
      profileState.historyScrollable ||
      !profileState.hasEmptyItemTip
    ) {
      throw new Error(`学生画像展示异常：${JSON.stringify(profileState)}`)
    }
    await sleep(350)
    await capture(client, 's9-student-profile-1366.png')
    await click(client, '.overview-profile-modal .cls-modal-close')
    await waitFor(client, '关闭学生画像', '!document.querySelector(".overview-profile-modal")')

    // S9-5 关注与目标生：自动标记、规则弹窗、手动目标生与二次确认删除
    await click(client, '.exam-tab-attention')
    await waitFor(
      client,
      '关注目标页加载',
      'Boolean(document.querySelector(".attention-panel .attention-metrics")) && !document.querySelector(".attention-panel .cls-loading")',
    )
    const attentionState = await evaluate(
      client,
      `(() => {
        const rows = [...document.querySelectorAll('.attention-student-table tbody tr')];
        return {
          metrics: [...document.querySelectorAll('.attention-metrics .attention-metric')]
            .map((item) => item.textContent.replace(/\\s+/g, ' ').trim()),
          filters: [...document.querySelectorAll('.attention-toolbar .cls-segmented button')]
            .map((item) => item.textContent.replace(/\\s+/g, ' ').trim()),
          rows: rows.map((row) => row.textContent.replace(/\\s+/g, ' ').trim()),
          targetButtons: document.querySelectorAll('.attention-target-btn').length,
          ruleText: document.querySelector('.attention-rule-line')?.textContent.replace(/\\s+/g, ' ').trim() ?? '',
          tableScrollable: (() => {
            const wrap = document.querySelector('.attention-table-wrap');
            return wrap ? wrap.scrollWidth > wrap.clientWidth + 1 : true;
          })(),
          notes: document.querySelectorAll('.attention-notes li').length,
        };
      })()`,
    )
    console.log('S9_ATTENTION', JSON.stringify(attentionState))
    if (
      attentionState.metrics.length !== 4 ||
      !attentionState.metrics[0].includes('1 / 3') ||
      !attentionState.metrics[1].includes('目标生0') ||
      !attentionState.metrics[3].includes('及格 60') ||
      attentionState.filters.length !== 4 ||
      !attentionState.filters[0].includes('全部 3') ||
      !attentionState.filters[1].includes('需关注 1') ||
      attentionState.rows.length !== 3 ||
      !attentionState.rows.some((row) => row.includes('李二') && row.includes('低分关注') && row.includes('0')) ||
      !attentionState.rows.some((row) => row.includes('王三') && row.includes('未录入')) ||
      attentionState.targetButtons !== 3 ||
      !attentionState.ruleText.includes('及格临界 ±5%') ||
      attentionState.tableScrollable ||
      attentionState.notes !== 3
    ) {
      throw new Error(`关注目标展示异常：${JSON.stringify(attentionState)}`)
    }
    await assertNoOverflow(client, '关注目标 1366×768')
    await evaluate(
      client,
      `(() => {
        const panel = document.querySelector('.attention-panel');
        if (!panel) return;
        window.scrollTo({ top: panel.getBoundingClientRect().top + window.scrollY - 82, behavior: 'instant' });
      })()`,
    )
    await sleep(300)
    await capture(client, 's9-attention-1366.png')

    await click(client, '.attention-rules-btn')
    await waitFor(client, '关注规则弹窗', 'Boolean(document.querySelector(".attention-rules-modal"))')
    const rulesState = await evaluate(
      client,
      `(() => {
        const modal = document.querySelector('.attention-rules-modal');
        return {
          fields: modal.querySelectorAll('.attention-form-grid .cls-field').length,
          passBand: modal.querySelector('.attention-rules-pass-band-input')?.value ?? '',
          excellentBand: modal.querySelector('.attention-rules-excellent-band-input')?.value ?? '',
          window: modal.querySelector('.attention-rules-window-input')?.value ?? '',
          count: modal.querySelector('.attention-rules-count-input')?.value ?? '',
          hasReset: modal.querySelector('.attention-reset-btn')?.textContent.includes('恢复默认值') ?? false,
        };
      })()`,
    )
    console.log('S9_ATTENTION_RULES', JSON.stringify(rulesState))
    if (
      rulesState.fields !== 10 ||
      rulesState.passBand !== '5' ||
      rulesState.excellentBand !== '5' ||
      rulesState.window !== '3' ||
      rulesState.count !== '2' ||
      !rulesState.hasReset
    ) {
      throw new Error(`关注规则弹窗异常：${JSON.stringify(rulesState)}`)
    }
    await sleep(250)
    await capture(client, 's9-attention-rules-1366.png')
    await click(client, '.attention-rules-modal .cls-modal-close')
    await waitFor(client, '关闭关注规则弹窗', '!document.querySelector(".attention-rules-modal")')

    await clickInNamedRow(
      client,
      '.attention-student-table tbody tr',
      '.attention-student-cell strong',
      `${PREFIX}李二`,
      '.attention-target-btn',
      true,
    )
    await waitFor(
      client,
      '目标生弹窗',
      'Boolean(document.querySelector(".attention-target-modal")) && document.querySelector(".attention-target-modal h2")?.textContent.includes("李二")',
    )
    const targetExamValue = await evaluate(
      client,
      'document.querySelector(".attention-target-exam-select")?.value ?? ""',
    )
    if (!targetExamValue) {
      throw new Error('目标生弹窗未默认选中当前考试')
    }
    await setInput(client, '.attention-target-category-input', '稳定及格')
    await setInput(client, '.attention-target-score-input', '62')
    await waitFor(
      client,
      '目标得分率联动',
      'document.querySelector(".attention-target-rate-input")?.value === "62"',
    )
    await sleep(250)
    await capture(client, 's9-attention-target-modal-1366.png')
    await evaluate(client, 'document.querySelector(".attention-target-modal").requestSubmit()')
    await waitFor(
      client,
      '目标生保存',
      `!document.querySelector('.attention-target-modal') && [...document.querySelectorAll('.attention-student-table tbody tr')].some((row) => row.textContent.includes('李二') && row.textContent.includes('稳定及格')) && [...document.querySelectorAll('.attention-metrics .attention-metric')][1]?.textContent.includes('目标生1')`,
    )
    await click(client, '.attention-filter-target')
    await waitFor(
      client,
      '筛选目标生',
      'document.querySelectorAll(".attention-student-table tbody tr").length === 1 && document.querySelector(".attention-student-table tbody tr")?.textContent.includes("李二")',
    )
    await sleep(250)
    await capture(client, 's9-attention-target-1366.png')

    await click(client, '.attention-target-btn')
    await waitFor(
      client,
      '编辑目标生弹窗',
      'Boolean(document.querySelector(".attention-target-modal")) && document.querySelector(".attention-target-modal h2")?.textContent.includes("编辑目标生")',
    )
    const targetState = await evaluate(
      client,
      `(() => {
        const modal = document.querySelector('.attention-target-modal');
        return {
          category: modal.querySelector('.attention-target-category-input')?.value ?? '',
          score: modal.querySelector('.attention-target-score-input')?.value ?? '',
          rate: modal.querySelector('.attention-target-rate-input')?.value ?? '',
        };
      })()`,
    )
    console.log('S9_TARGET', JSON.stringify(targetState))
    if (targetState.category !== '稳定及格' || targetState.score !== '62' || targetState.rate !== '62') {
      throw new Error(`目标生回填异常：${JSON.stringify(targetState)}`)
    }
    await click(client, '.attention-target-modal .cls-modal-close')
    await waitFor(client, '关闭目标生弹窗', '!document.querySelector(".attention-target-modal")')

    await click(client, '.attention-target-btn')
    await waitFor(client, '再次打开目标生弹窗', 'Boolean(document.querySelector(".attention-target-modal"))')
    await click(client, '.attention-target-delete-btn')
    await waitFor(
      client,
      '目标生删除二次确认',
      'document.querySelector(".attention-target-delete-btn")?.textContent.includes("再次点击确认删除")',
    )
    await click(client, '.attention-target-delete-btn')
    await waitFor(
      client,
      '删除目标生',
      `!document.querySelector('.attention-target-modal') && [...document.querySelectorAll('.attention-metrics .attention-metric')][1]?.textContent.includes('目标生0')`,
    )
    await click(client, '.attention-filter-all')
    await waitFor(
      client,
      '恢复全部关注名单',
      `document.querySelectorAll('.attention-student-table tbody tr').length === 3 && ![...document.querySelectorAll('.attention-student-table tbody tr')].some((row) => row.textContent.includes('稳定及格'))`,
    )

    // 错题：新增并关联教案
    await click(client, '.exam-tab-wrongs')
    await waitFor(client, '错题页', 'Boolean(document.querySelector(".add-wrong-btn"))')
    await click(client, '.add-wrong-btn')
    await waitFor(client, '新增错题弹窗', 'Boolean(document.querySelector(".wrong-modal"))')
    await setInput(client, '.wrong-no-input', '18')
    await setInput(client, '.wrong-point-input', WRONG_POINT)
    await setSelect(client, '.wrong-type-select', '解答题')
    await setSelect(client, '.wrong-difficulty-select', 'hard')
    await setInput(client, '.wrong-count-input', '2')
    await setInput(client, '.wrong-total-input', '3')
    await setSelectByText(client, '.wrong-lesson-select', LESSON_TITLE)
    await setInput(client, '.wrong-note-input', '作差变形后未判断符号，步骤书写不完整。')
    await evaluate(client, 'document.querySelector(".wrong-modal").requestSubmit()')
    await waitFor(
      client,
      '错题保存并关联教案',
      `!document.querySelector('.wrong-modal') && [...document.querySelectorAll('.wrong-question-card')].some((card) => card.textContent.includes(${JSON.stringify(WRONG_POINT)}) && card.textContent.includes(${JSON.stringify(LESSON_TITLE)}))`,
    )
    await capture(client, 's5-exams-wrongs-1366.png')

    // 学情报告：班级草案、个人 0 分与未录入分离
    await click(client, '.exam-tab-reports')
    await waitFor(client, '学情报告页', 'Boolean(document.querySelector(".generate-report-btn"))')
    await click(client, '.generate-report-btn')
    await waitFor(
      client,
      '班级学情草案生成',
      `document.querySelector('.report-content-input')?.value.includes('未录入与 0 分分开统计') && document.querySelector('.report-content-input')?.value.includes(${JSON.stringify(WRONG_POINT)})`,
    )
    const classDraft = await evaluate(client, 'document.querySelector(".report-content-input")?.value ?? ""')
    if (!classDraft.includes('平均分 44.0 分')) {
      throw new Error(`班级学情草案成绩统计不正确：${classDraft}`)
    }
    await click(client, '.save-report-btn')
    await waitFor(client, '班级学情报告保存', 'document.querySelector(".report-saved-meta")?.textContent.includes("上次保存")')
    await capture(client, 's5-exams-report-1366.png')

    await click(client, '.report-scope-student')
    await waitFor(client, '个人学情视角', 'Boolean(document.querySelector(".report-student-select"))')
    await setSelectByText(client, '.report-student-select', `${PREFIX}李二`)
    await waitFor(
      client,
      '切到李二学情',
      `document.querySelector('.report-student-select')?.selectedOptions[0]?.textContent.includes(${JSON.stringify(PREFIX + '李二')}) && document.querySelector('.report-content-input')?.value === ''`,
    )
    await click(client, '.generate-report-btn')
    await waitFor(
      client,
      '0 分个人学情草案',
      `document.querySelector('.report-content-input')?.value.includes('得分 0 分') && !document.querySelector('.report-content-input')?.value.includes('尚未录入')`,
    )
    await click(client, '.save-report-btn')
    await waitFor(client, '0 分个人学情保存', 'document.querySelector(".report-saved-meta")?.textContent.includes("上次保存")')

    await setSelectByText(client, '.report-student-select', `${PREFIX}王三`)
    await waitFor(client, '切到王三学情', 'document.querySelector(".report-content-input")?.value === ""')
    await click(client, '.generate-report-btn')
    await waitFor(client, '未录入个人学情草案', 'document.querySelector(".report-content-input")?.value.includes("尚未录入成绩")')
    await click(client, '.save-report-btn')
    await waitFor(client, '未录入个人学情保存', 'document.querySelector(".report-saved-meta")?.textContent.includes("上次保存")')

    // 手动补录王三成绩，验证未录入与 0 分分开统计
    await click(client, '.exam-tab-scores')
    await waitFor(client, '回到成绩页', 'Boolean(document.querySelector(".score-table"))')
    await clickInNamedRow(client, '.score-row', 'td:nth-child(2)', `${PREFIX}王三`, '.edit-score-btn', true)
    await waitFor(client, '修改成绩弹窗', 'Boolean(document.querySelector(".score-modal"))')
    await setSelect(client, '.score-status-select', 'recorded')
    await setInput(client, '.score-value-input', '60')
    await evaluate(client, 'document.querySelector(".score-modal").requestSubmit()')
    await waitFor(
      client,
      '王三成绩补录完成',
      `!document.querySelector('.score-modal') && [...document.querySelectorAll('.score-row')].some((row) => row.textContent.includes(${JSON.stringify(PREFIX + '王三')}) && row.textContent.includes('60') && row.textContent.includes('已录入')) && [...document.querySelectorAll('.exam-stats .stat-tile strong')][0]?.textContent.trim() === '3 / 3'`,
      18000,
    )
    const zeroStillRecorded = await evaluate(
      client,
      `[...document.querySelectorAll('.score-row')].some((row) => row.textContent.includes(${JSON.stringify(PREFIX + '李二')}) && row.querySelector('.score-value')?.textContent.trim() === '0' && row.textContent.includes('已录入'))`,
    )
    if (!zeroStillRecorded) {
      throw new Error('0 分未保持为已录入状态')
    }
    await capture(client, 's5-exams-scores-1366.png')
    console.log('EXAMS_OK')

    // S9-6 重练：正式错题 → 一键巩固练习 → 练习篮组题 → A4 打印衔接 → 本地题库
    const practiceSeed = await evaluate(
      client,
      `(async () => {
        const jsonHeaders = { 'Content-Type': 'application/json' }
        const examList = await (await fetch('/api/v1/teaching/exams', { credentials: 'include' })).json()
        const exam = examList.find((item) => item.name === ${JSON.stringify(EXAM_NAME)})
        if (!exam) throw new Error('未找到冒烟考试')
        const roster = await (await fetch('/api/v1/class/roster?class_id=' + encodeURIComponent(${JSON.stringify(testClassId)}), { credentials: 'include' })).json()
        const student = roster.students.find((item) => item.name === ${JSON.stringify(PREFIX + '张一')})
        if (!student) throw new Error('未找到冒烟学生张一')
        const paperRes = await fetch('/api/v1/teaching/assessment-papers', {
          method: 'POST',
          credentials: 'include',
          headers: jsonHeaders,
          body: JSON.stringify({
            exam_id: exam.id,
            class_id: ${JSON.stringify(testClassId)},
            title: ${JSON.stringify(PREFIX + '重练试卷')},
            paper_type: 'exam',
            subject_name: '数学',
            paper_date: '2026-10-20',
            questions: [
              {
                question_no: '1',
                question_type: 'choice',
                prompt: ${JSON.stringify(PREFIX + '判断函数单调性')},
                options: ['A. 增', 'B. 减', 'C. 不变', 'D. 无法判断'],
                answer: 'B',
                score: 5,
                knowledge_points: ['函数的单调性'],
                difficulty: 'medium',
                explanation: '根据定义判断单调性。',
              },
              {
                question_no: '2',
                question_type: 'fill',
                prompt: ${JSON.stringify(PREFIX + '写出单调递增区间')},
                answer: '(0,+∞)',
                score: 4,
                knowledge_points: ['单调性'],
                difficulty: 'easy',
              },
              {
                question_no: '3',
                question_type: 'solution',
                prompt: ${JSON.stringify(PREFIX + '证明函数单调递减')},
                answer: '略',
                score: 10,
                knowledge_points: ['单调性', '导数'],
                difficulty: 'hard',
              },
            ],
          }),
        })
        if (!paperRes.ok) throw new Error('创建重练试卷失败：' + paperRes.status + ' ' + await paperRes.text())
        const paper = await paperRes.json()
        const byNo = Object.fromEntries(paper.questions.map((item) => [item.question_no, item]))
        const recordRes = await fetch('/api/v1/teaching/assessment-papers/' + paper.id + '/grading-records', {
          method: 'POST',
          credentials: 'include',
          headers: jsonHeaders,
          body: JSON.stringify({
            student_id: student.id,
            source: 'manual',
            status: 'confirmed',
            items: [
              { question_id: byNo['1'].id, student_answer: 'A' },
              { question_id: byNo['2'].id, student_answer: 'x<0' },
            ],
          }),
        })
        if (!recordRes.ok) throw new Error('创建正式错题失败：' + recordRes.status + ' ' + await recordRes.text())
        const bankItems = [
          {
            subject_name: '数学',
            question_type: 'choice',
            prompt: ${JSON.stringify(PREFIX + '题库同类函数单调性选择题甲')},
            options: ['A. 增', 'B. 减', 'C. 不变', 'D. 其他'],
            answer: 'A',
            explanation: '利用定义判断。',
            knowledge_points: ['函数的单调性'],
            difficulty: 'medium',
            score: 5,
            source: 'manual',
          },
          {
            subject_name: '数学',
            question_type: 'choice',
            prompt: ${JSON.stringify(PREFIX + '题库同类函数单调性选择题乙')},
            options: ['A. 1', 'B. 2', 'C. 3', 'D. 4'],
            answer: 'B',
            explanation: '代入验证。',
            knowledge_points: ['函数的单调性'],
            difficulty: 'medium',
            score: 5,
            source: 'manual',
          },
          {
            subject_name: '数学',
            question_type: 'fill',
            prompt: ${JSON.stringify(PREFIX + '题库单调性填空题')},
            answer: '(0,+∞)',
            explanation: '观察定义域。',
            knowledge_points: ['单调性'],
            difficulty: 'easy',
            score: 4,
            source: 'manual',
          },
        ]
        for (const item of bankItems) {
          const res = await fetch('/api/v1/teaching/evaluation/practice/bank', {
            method: 'POST',
            credentials: 'include',
            headers: jsonHeaders,
            body: JSON.stringify(item),
          })
          if (!res.ok) throw new Error('创建题库题目失败：' + res.status + ' ' + await res.text())
        }
        return { paperId: paper.id, examId: exam.id, questionId: byNo['1'].id }
      })()`,
    )
    console.log('S9_PRACTICE_SEED', JSON.stringify(practiceSeed))

    await click(client, '.exam-tab-practice')
    await waitFor(
      client,
      '重练面板加载',
      'Boolean(document.querySelector(".practice-panel .practice-metrics")) && !document.querySelector(".practice-panel .cls-loading") && Boolean(document.querySelector(".practice-wrong-card")) && document.querySelectorAll(".practice-bank-item").length === 3',
    )
    const practiceInitial = await evaluate(
      client,
      `(() => ({
        wrongCards: document.querySelectorAll('.practice-wrong-card').length,
        bankItems: document.querySelectorAll('.practice-bank-item').length,
        basketItems: document.querySelectorAll('.practice-basket-item').length,
        metrics: [...document.querySelectorAll('.practice-metrics .practice-metric')].map((item) => item.textContent.replace(/\\s+/g, ' ').trim()),
        generateDisabled: document.querySelectorAll('.practice-wrong-card .practice-generate-btn').length,
      }))()`,
    )
    console.log('S9_PRACTICE_INITIAL', JSON.stringify(practiceInitial))
    if (
      practiceInitial.wrongCards < 1 ||
      practiceInitial.bankItems !== 3 ||
      practiceInitial.basketItems !== 0 ||
      !practiceInitial.metrics[0].includes('本次正式错题') ||
      !practiceInitial.metrics[1].includes('本地题库') ||
      !practiceInitial.metrics[2].includes('0 题')
    ) {
      throw new Error(`重练初始状态异常：${JSON.stringify(practiceInitial)}`)
    }

    await click(client, '.practice-new-bank-btn')
    await waitFor(client, '手动添加题库弹窗', 'Boolean(document.querySelector(".practice-bank-modal"))')
    await setSelect(client, '.practice-bank-modal .practice-type-select', 'choice')
    await waitFor(
      client,
      '选择题选项输入框',
      'Boolean(document.querySelector(".practice-bank-modal .practice-options-input"))',
    )
    await setInput(client, '.practice-bank-modal .practice-score-input', '5')
    await setInput(client, '.practice-bank-modal .practice-prompt-input', `${PREFIX}手动添加单调性选择题`)
    await setInput(
      client,
      '.practice-bank-modal .practice-options-input',
      ['A. 增', 'B. 减', 'C. 不变', 'D. 其他'].join(String.fromCharCode(10)),
    )
    await setInput(client, '.practice-bank-modal .practice-answer-input', 'B')
    await setInput(client, '.practice-bank-modal .practice-explanation-input', '按定义判断单调性。')
    await setInput(client, '.practice-bank-modal .practice-knowledge-input', '函数的单调性')
    await evaluate(client, 'document.querySelector(".practice-bank-modal").requestSubmit()')
    await waitFor(
      client,
      '手动题目入库',
      `!document.querySelector('.practice-bank-modal') && document.querySelectorAll('.practice-bank-item').length === 4 && [...document.querySelectorAll('.practice-bank-item')].some((item) => item.textContent.includes(${JSON.stringify(PREFIX + '手动添加单调性选择题')}))`,
    )

    await click(client, '.practice-import-btn')
    await waitFor(
      client,
      '导入本卷题目到题库',
      `document.querySelectorAll('.practice-bank-item').length === 7 && [...document.querySelectorAll('.practice-bank-item')].some((item) => item.textContent.includes(${JSON.stringify(PREFIX + '证明函数单调递减')}))`,
      25000,
    )

    await click(
      client,
      `.practice-wrong-card[data-question-id="${practiceSeed.questionId}"] .practice-generate-btn`,
    )
    await waitFor(
      client,
      '一键生成巩固练习',
      'document.querySelectorAll(".practice-basket-item").length === 3 && document.querySelectorAll(".practice-basket-item[data-source-type=original]").length === 1 && document.querySelectorAll(".practice-basket-item[data-source-type=similar]").length === 2',
      20000,
    )
    const practiceBasket = await evaluate(
      client,
      `(() => ({
        items: [...document.querySelectorAll('.practice-basket-item')].map((item) => ({ source: item.dataset.sourceType, text: item.textContent.replace(/\\s+/g, ' ').trim() })),
        metrics: [...document.querySelectorAll('.practice-metrics .practice-metric')].map((item) => item.textContent.replace(/\\s+/g, ' ').trim()),
      }))()`,
    )
    console.log('S9_PRACTICE_BASKET', JSON.stringify(practiceBasket))
    if (
      !practiceBasket.items[0].text.includes(`${PREFIX}判断函数单调性`) ||
      !practiceBasket.items[0].text.includes('原题重做') ||
      !practiceBasket.items[1].text.includes('同知识点') && !practiceBasket.items[1].text.includes('同题型') ||
      !practiceBasket.metrics[2].includes('3 题') ||
      !practiceBasket.metrics[2].includes('15 分')
    ) {
      throw new Error(`巩固练习生成结果异常：${JSON.stringify(practiceBasket)}`)
    }

    await click(
      client,
      `.practice-wrong-card[data-question-id="${practiceSeed.questionId}"] .practice-generate-btn`,
    )
    await waitFor(
      client,
      '重复生成幂等提示',
      'Boolean(document.querySelector(".practice-notes li")) && document.querySelector(".practice-notes")?.textContent.includes("原题已在练习篮中") && document.querySelectorAll(".practice-basket-item").length === 3',
    )

    await click(client, '.practice-new-variant-btn')
    await waitFor(client, '变式题弹窗', 'Boolean(document.querySelector(".practice-variant-modal"))')
    await setSelect(client, '.practice-variant-modal .practice-type-select', 'solution')
    await setInput(client, '.practice-variant-modal .practice-score-input', '10')
    await setInput(client, '.practice-variant-modal .practice-prompt-input', `${PREFIX}变式题 判断复合函数单调性`)
    await setInput(client, '.practice-variant-modal .practice-answer-input', '先拆分内外层函数再判断。')
    await setInput(client, '.practice-variant-modal .practice-explanation-input', '同增异减。')
    await setInput(client, '.practice-variant-modal .practice-knowledge-input', '单调性')
    await evaluate(client, 'document.querySelector(".practice-variant-modal").requestSubmit()')
    await waitFor(
      client,
      '变式题加入练习篮',
      '!document.querySelector(".practice-variant-modal") && document.querySelectorAll(".practice-basket-item").length === 4 && document.querySelectorAll(".practice-basket-item[data-source-type=variant]").length === 1 && Boolean(document.querySelector(".practice-basket-item[data-source-type=variant] .practice-item-note")?.textContent.includes("教师变式题"))',
    )

    await click(client, '.practice-basket-item[data-source-type=variant] .practice-move-up-btn')
    await waitFor(
      client,
      '变式题上移一位',
      '[...document.querySelectorAll(".practice-basket-item")][2]?.dataset.sourceType === "variant"',
    )

    const addedBankPrompt = await evaluate(
      client,
      `(() => {
        const row = [...document.querySelectorAll('.practice-bank-item')].find((item) => {
          const button = item.querySelector('.practice-bank-add-btn')
          return button && !button.disabled
        })
        if (!row) throw new Error('未找到可加入练习篮的题库题目')
        const prompt = row.querySelector('.practice-prompt')?.textContent.trim() ?? ''
        row.querySelector('.practice-bank-add-btn').click()
        return prompt
      })()`,
    )
    console.log('S9_PRACTICE_BANK_ADD', addedBankPrompt)
    await waitFor(
      client,
      '题库题目加入练习篮',
      'document.querySelectorAll(".practice-basket-item").length === 5',
    )

    await evaluate(client, '[...document.querySelectorAll(".practice-basket-item")].at(-1).querySelector(".practice-remove-btn").click()')
    await waitFor(
      client,
      '移除练习篮题目',
      'document.querySelectorAll(".practice-basket-item").length === 4 && ![...document.querySelectorAll(".practice-basket-item .practice-prompt")].some((item) => item.textContent.trim() === ' + JSON.stringify(addedBankPrompt) + ')',
    )

    await assertNoOverflow(client, '重练面板 1366×768')
    await sleep(3400)
    await capture(client, 's9-practice-1366.png')

    await setInput(client, '.practice-print-title-input', `${PREFIX}巩固练习`)
    await setSelect(client, '.practice-orientation-select', 'landscape')
    await click(client, '.practice-print-btn')
    await waitFor(
      client,
      '跳转到打印页并打开巩固练习',
      `location.search.includes('view=print') && location.search.includes('documentId=') && Boolean(document.querySelector('.print-panel')) && document.querySelector('.print-doc-item.active h3')?.textContent.trim() === ${JSON.stringify(PREFIX + '巩固练习')} && document.querySelector('.print-doc-type-select')?.value === 'practice'`,
      20000,
    )
    const practicePrint = await evaluate(
      client,
      `(() => ({
        title: document.querySelector('.print-title-input')?.value ?? '',
        docType: document.querySelector('.print-doc-type-select')?.value ?? '',
        orientation: document.querySelector('.print-orientation-select')?.value ?? '',
        questionCount: document.querySelectorAll('.print-question-item').length,
        answerContent: document.querySelector('.print-answer-content')?.value ?? '',
        chips: [...document.querySelectorAll('.editor-chips .cls-chip')].map((item) => item.textContent.replace(/\\s+/g, ' ').trim()),
      }))()`,
    )
    console.log('S9_PRACTICE_PRINT', JSON.stringify(practicePrint))
    if (
      practicePrint.title !== `${PREFIX}巩固练习` ||
      practicePrint.docType !== 'practice' ||
      practicePrint.orientation !== 'landscape' ||
      practicePrint.questionCount !== 4 ||
      !practicePrint.answerContent.includes('先拆分内外层函数再判断。') ||
      !practicePrint.answerContent.includes('解析：同增异减。') ||
      !practicePrint.chips.some((item) => item.includes('4 题'))
    ) {
      throw new Error(`巩固练习打印文档异常：${JSON.stringify(practicePrint)}`)
    }
    await assertNoOverflow(client, '巩固练习打印编辑 1366×768')
    await sleep(3400)
    await capture(client, 's9-practice-print-1366.png')

    await click(client, '.print-preview-btn')
    await waitFor(
      client,
      '巩固练习 A4 预览',
      'Boolean(document.querySelector(".teaching-print-layer")) && document.querySelectorAll(".teaching-print-page.landscape").length >= 2 && Boolean(document.querySelector("[data-page-type=answer]"))',
    )
    await click(client, '.teaching-print-close')
    await waitFor(client, '关闭巩固练习预览', '!document.querySelector(".teaching-print-layer")')

    await click(client, '.teaching-top .back-btn')
    await waitFor(
      client,
      '打印页返回教学首页',
      'location.pathname === "/teaching" && !location.search && document.querySelectorAll(".teaching-home .work-item.is-clickable").length === 7',
    )
    await click(client, '.work-item[data-work-key="exams"]')
    await waitFor(
      client,
      '重新打开考试与学情',
      'location.search.includes("view=exams") && Boolean(document.querySelector(".exams-panel")) && !document.querySelector(".exams-panel .cls-loading")',
    )
    await evaluate(
      client,
      `(() => {
        const exam = [...document.querySelectorAll('.exam-item')].find((item) => item.querySelector('h3')?.textContent.trim() === ${JSON.stringify(EXAM_NAME)})
        if (!exam) throw new Error('未找到冒烟考试条目')
        exam.click()
      })()`,
    )
    await waitFor(
      client,
      '考试详情重新加载',
      `Boolean(document.querySelector('.exam-detail')) && document.querySelector('.exam-detail h3')?.textContent.trim() === ${JSON.stringify(EXAM_NAME)}`,
    )
    await click(client, '.exam-tab-practice')
    await waitFor(
      client,
      '重练练习篮恢复',
      'Boolean(document.querySelector(".practice-panel .practice-metrics")) && !document.querySelector(".practice-panel .cls-loading") && document.querySelectorAll(".practice-basket-item").length === 4',
    )
    await click(client, '.practice-clear-btn')
    await waitFor(
      client,
      '清空练习篮二次确认',
      'document.querySelector(".practice-clear-btn")?.textContent.includes("再次点击确认清空")',
    )
    await click(client, '.practice-clear-btn')
    await waitFor(
      client,
      '练习篮清空',
      'document.querySelectorAll(".practice-basket-item").length === 0 && [...document.querySelectorAll(".practice-metrics .practice-metric")][2]?.textContent.includes("0 题")',
    )
    console.log('S9_PRACTICE_OK')

    // 作业：新建、按真实薄弱点生成分层草稿、编辑批改状态
    await returnTeachingHome(client)
    await click(client, '.work-item[data-work-key="assignments"]')
    await waitFor(
      client,
      '打开作业',
      'location.search.includes("view=assignments") && Boolean(document.querySelector(".assignments-panel"))',
    )
    await waitFor(client, '作业列表加载', '!document.querySelector(".assignments-panel .cls-loading")')
    await click(client, '.new-assignment-btn')
    await waitFor(client, '新建作业弹窗', 'Boolean(document.querySelector(".assignment-modal"))')
    await setInput(client, '.assignment-title-input', ANSWER_TITLE)
    await setSelect(client, '.assignment-class-select', testClassId)
    await waitFor(
      client,
      '读取本班错题',
      `Boolean(document.querySelector('.weak-point-line')) && document.querySelector('.weak-point-line')?.textContent.includes(${JSON.stringify(WRONG_POINT)})`,
    )
    await setInput(client, '.assignment-submitted-input', '2')
    await setInput(client, '.assignment-graded-input', '1')
    await setInput(client, '.assignment-desc-input', '基础题、变式题与综合应用题三层布置。')
    await setInput(client, '.assignment-review-input', '重点讲评第 18 题，强调作差变形的符号判断。')
    await click(client, '.generate-layered-btn')
    await waitFor(
      client,
      '分层作业草稿生成',
      `document.querySelector('.layered-plan-input')?.value.includes(${JSON.stringify(WRONG_POINT)}) && document.querySelector('.layered-plan-input')?.value.includes('基础层') && document.querySelector('.layered-plan-input')?.value.includes('提升层') && document.querySelector('.layered-plan-input')?.value.includes('拓展层')`,
    )
    await evaluate(client, 'document.querySelector(".assignment-modal").requestSubmit()')
    await waitFor(
      client,
      '作业创建',
      `!document.querySelector('.assignment-modal') && [...document.querySelectorAll('.assignment-card')].some((card) => card.querySelector('.assignment-title')?.textContent.trim() === ${JSON.stringify(ANSWER_TITLE)} && card.textContent.includes('2 / 3 人') && card.textContent.includes('1 / 2 份'))`,
    )
    await clickInNamedRow(client, '.assignment-card', '.assignment-title', ANSWER_TITLE, '.edit-assignment-btn')
    await waitFor(client, '编辑作业弹窗', 'Boolean(document.querySelector(".assignment-modal"))')
    await setInput(client, '.assignment-submitted-input', '3')
    await setInput(client, '.assignment-graded-input', '3')
    await setSelect(client, '.assignment-status-select', 'reviewed')
    await evaluate(client, 'document.querySelector(".assignment-modal").requestSubmit()')
    await waitFor(
      client,
      '作业批改完成',
      `!document.querySelector('.assignment-modal') && [...document.querySelectorAll('.assignment-card')].some((card) => card.querySelector('.assignment-title')?.textContent.trim() === ${JSON.stringify(ANSWER_TITLE)} && card.textContent.includes('3 / 3 人') && card.textContent.includes('3 / 3 份') && card.textContent.includes('已讲评'))`,
    )
    await capture(client, 's5-assignments-1366.png')
    console.log('ASSIGNMENTS_OK')

    // 打印：A4 纵向/横向、答题卡、答案页、预览与 PDF
    await returnTeachingHome(client)
    await click(client, '.work-item[data-work-key="print"]')
    await waitFor(
      client,
      '打开试卷打印',
      'location.search.includes("view=print") && Boolean(document.querySelector(".print-panel"))',
    )
    await waitFor(client, '打印文档列表加载', '!document.querySelector(".print-panel .cls-loading")')
    await click(client, '.new-print-btn')
    await waitFor(client, '新建打印文档', 'Boolean(document.querySelector(".print-editor"))')
    await setInput(client, '.print-title-input', PRINT_TITLE)
    await setInput(client, '.print-class-input', TEST_CLASS_NAME)
    await setInput(client, '.print-date-input', today)
    await setInput(client, '.print-duration-input', '120')
    await setSelect(client, '.print-orientation-select', 'landscape')
    await setInput(client, '.print-margin-input', '12')
    await setInput(client, '.print-header-input', '2026年秋季学期 · 高二数学')
    await setInput(client, '.print-footer-input', '命题人：数学备课组')
    await setInput(
      client,
      '.print-answer-card-content',
      '选择题请用 2B 铅笔填涂；主观题请在对应答题区域作答。',
    )
    await setInput(
      client,
      '.print-answer-content',
      ['1. B', '2. 略', '3. 证明：作差后判断符号，结论成立。'].join(String.fromCharCode(10)),
    )
    await click(client, '.add-question-btn')
    await click(client, '.add-question-btn')
    await click(client, '.add-question-btn')
    await waitFor(client, '添加 3 道题', 'document.querySelectorAll(".print-question-item").length === 3')

    await setFieldInItem(client, '.print-question-item', 0, '.question-type-select', 'choice')
    await waitFor(client, '选择题选项框', 'Boolean(document.querySelectorAll(".print-question-item")[0]?.querySelector(".question-options-input"))')
    await setFieldInItem(client, '.print-question-item', 0, '.question-score-input', '5')
    await setFieldInItem(client, '.print-question-item', 0, '.question-prompt-input', '函数 y=x² 的单调递增区间是（ ）')
    await setFieldInItem(
      client,
      '.print-question-item',
      0,
      '.question-options-input',
      ['A. (-∞,0)', 'B. (0,+∞)', 'C. R', 'D. (1,+∞)'].join(String.fromCharCode(10)),
    )

    await setFieldInItem(client, '.print-question-item', 1, '.question-type-select', 'fill')
    await setFieldInItem(client, '.print-question-item', 1, '.question-score-input', '5')
    await setFieldInItem(client, '.print-question-item', 1, '.question-space-input', '25')
    await setFieldInItem(client, '.print-question-item', 1, '.question-prompt-input', '若 f(x)=2x+1，则 f(2)=____。')

    await setFieldInItem(client, '.print-question-item', 2, '.question-type-select', 'solution')
    await setFieldInItem(client, '.print-question-item', 2, '.question-score-input', '12')
    await setFieldInItem(client, '.print-question-item', 2, '.question-space-input', '60')
    await setFieldInItem(
      client,
      '.print-question-item',
      2,
      '.question-prompt-input',
      '证明函数 f(x)=1/x 在 (0,+∞) 上单调递减，并说明每一步依据。',
    )

    await evaluate(client, 'document.querySelector(".print-editor").requestSubmit()')
    await waitFor(
      client,
      '打印文档保存',
      `[...document.querySelectorAll('.print-doc-item.active')].some((item) => item.querySelector('h3')?.textContent.trim() === ${JSON.stringify(PRINT_TITLE)})`,
    )
    await assertNoOverflow(client, '试卷打印编辑 1366×768')
    await capture(client, 's5-print-editor-1366.png')

    await click(client, '.print-preview-btn')
    await waitFor(
      client,
      'A4 横向预览',
      'Boolean(document.querySelector(".teaching-print-layer")) && document.querySelectorAll(".teaching-print-page").length >= 3 && document.querySelectorAll("[data-page-type=paper]").length >= 1 && document.querySelectorAll("[data-page-type=answer-card]").length >= 1 && document.querySelectorAll("[data-page-type=answer]").length >= 1',
    )
    const landscapePreview = await evaluate(
      client,
      `(() => {
        const page = document.querySelector('.teaching-print-page');
        const rect = page.getBoundingClientRect();
        const bodies = [...document.querySelectorAll('.teaching-paper-body, .answer-card-body, .teaching-answer-body')];
        return {
          width: Math.round(rect.width),
          height: Math.round(rect.height),
          pages: document.querySelectorAll('.teaching-print-page').length,
          paper: document.querySelectorAll('[data-page-type=paper]').length,
          answerCard: document.querySelectorAll('[data-page-type=answer-card]').length,
          answer: document.querySelectorAll('[data-page-type=answer]').length,
          pageStyle: document.querySelector('#teaching-print-page-style')?.textContent ?? '',
          header: document.querySelector('.paper-header-text')?.textContent.trim() ?? '',
          title: document.querySelector('.paper-title-block h1')?.textContent.trim() ?? '',
          footer: document.querySelector('.teaching-paper-footer')?.textContent.replace(/\\s+/g, ' ').trim() ?? '',
          choiceBubbles: document.querySelectorAll('.choice-bubble').length,
          writingAreas: document.querySelectorAll('.answer-writing-area').length,
          bodiesOverflow: bodies.filter((body) => body.scrollHeight > body.clientHeight + 2).length,
          pagesOverflow: [...document.querySelectorAll('.teaching-print-page')].filter((item) => item.scrollHeight > item.clientHeight + 2).length,
        };
      })()`,
    )
    console.log('PRINT_LANDSCAPE', JSON.stringify(landscapePreview))
    if (
      landscapePreview.width < 1110 ||
      landscapePreview.width > 1135 ||
      landscapePreview.height < 780 ||
      landscapePreview.height > 805 ||
      landscapePreview.pageStyle.includes('portrait') ||
      !landscapePreview.pageStyle.includes('landscape') ||
      landscapePreview.title !== PRINT_TITLE ||
      !landscapePreview.header.includes('2026年秋季学期') ||
      !landscapePreview.footer.includes('命题人：数学备课组') ||
      landscapePreview.choiceBubbles !== 4 ||
      landscapePreview.writingAreas !== 2 ||
      landscapePreview.bodiesOverflow > 0 ||
      landscapePreview.pagesOverflow > 0
    ) {
      throw new Error(`A4 横向预览异常：${JSON.stringify(landscapePreview)}`)
    }
    await capture(client, 's5-print-preview-landscape-1366.png')

    await click(client, '.preview-orientation-portrait')
    await waitFor(
      client,
      'A4 纵向切换',
      'Boolean(document.querySelector(".teaching-print-page.portrait")) && document.querySelector(".preview-orientation-portrait")?.classList.contains("active")',
    )
    const portraitPreview = await evaluate(
      client,
      `(() => {
        const page = document.querySelector('.teaching-print-page');
        const rect = page.getBoundingClientRect();
        const bodies = [...document.querySelectorAll('.teaching-paper-body, .answer-card-body, .teaching-answer-body')];
        return {
          width: Math.round(rect.width),
          height: Math.round(rect.height),
          pageStyle: document.querySelector('#teaching-print-page-style')?.textContent ?? '',
          pages: document.querySelectorAll('.teaching-print-page').length,
          overflow: bodies.some((body) => body.scrollHeight > body.clientHeight + 2),
        };
      })()`,
    )
    console.log('PRINT_PORTRAIT', JSON.stringify(portraitPreview))
    if (
      portraitPreview.width < 780 ||
      portraitPreview.width > 805 ||
      portraitPreview.height < 1110 ||
      portraitPreview.height > 1135 ||
      !portraitPreview.pageStyle.includes('portrait') ||
      portraitPreview.overflow
    ) {
      throw new Error(`A4 纵向预览异常：${JSON.stringify(portraitPreview)}`)
    }
    await capture(client, 's5-print-preview-portrait-1366.png')

    await click(client, '.preview-orientation-landscape')
    await waitFor(client, '切回横向', 'Boolean(document.querySelector(".teaching-print-page.landscape")) && document.querySelector("#teaching-print-page-style")?.textContent.includes("landscape")')
    await client.send('Emulation.setEmulatedMedia', { media: 'print' })
    await sleep(250)
    const printMediaState = await evaluate(
      client,
      `(() => ({
        toolbarDisplay: getComputedStyle(document.querySelector('.teaching-print-toolbar')).display,
        pages: document.querySelectorAll('.teaching-print-page').length,
        pageWidth: Math.round(document.querySelector('.teaching-print-page').getBoundingClientRect().width),
        pageHeight: Math.round(document.querySelector('.teaching-print-page').getBoundingClientRect().height),
      }))()`,
    )
    if (printMediaState.toolbarDisplay !== 'none' || printMediaState.pages < 3) {
      throw new Error(`打印媒体样式异常：${JSON.stringify(printMediaState)}`)
    }
    const pdfResult = await client.send('Page.printToPDF', {
      printBackground: true,
      preferCSSPageSize: true,
      marginTop: 0,
      marginBottom: 0,
      marginLeft: 0,
      marginRight: 0,
    })
    const pdfBuffer = Buffer.from(pdfResult.data, 'base64')
    const pdfPath = path.join(OUTPUT_DIR, 's5-print.pdf')
    await writeFile(pdfPath, pdfBuffer)
    await client.send('Emulation.setEmulatedMedia', { media: 'screen' })
    const pdfText = pdfBuffer.toString('latin1')
    const mediaBox = pdfText.match(/\/MediaBox\s*\[\s*0\s+0\s+([0-9.]+)\s+([0-9.]+)\s*\]/)
    const pageCount = (pdfText.match(/\/Type\s*\/Page\b/g) || []).length
    const pdfState = {
      header: pdfText.slice(0, 5),
      size: pdfBuffer.length,
      pageCount,
      mediaBox: mediaBox ? [Number(mediaBox[1]), Number(mediaBox[2])] : null,
    }
    console.log('PRINT_PDF', JSON.stringify(pdfState))
    if (
      pdfState.header !== '%PDF-' ||
      pdfBuffer.length < 10000 ||
      !pdfState.mediaBox ||
      pdfState.mediaBox[0] <= pdfState.mediaBox[1]
    ) {
      throw new Error(`打印 PDF 异常：${JSON.stringify(pdfState)}`)
    }

    await click(client, '.teaching-print-close')
    await waitFor(client, '关闭打印预览', '!document.querySelector(".teaching-print-layer")')

    // 关闭答案页后预览只保留试卷与答题卡
    await setCheckbox(client, '.show-answer-page-check', false)
    await waitFor(client, '答案页关闭', '!document.querySelector(".print-answer-content")')
    await click(client, '.print-preview-btn')
    await waitFor(
      client,
      '无答案页预览',
      'Boolean(document.querySelector(".teaching-print-layer")) && document.querySelectorAll("[data-page-type=answer]").length === 0 && document.querySelectorAll("[data-page-type=answer-card]").length >= 1',
    )
    await click(client, '.teaching-print-close')
    await waitFor(client, '再次关闭打印预览', '!document.querySelector(".teaching-print-layer")')
    await setCheckbox(client, '.show-answer-page-check', true)
    console.log('PRINT_OK')

    // 调代课：人工确认、今日联动、不改正式周课表
    await returnTeachingHome(client)
    await click(client, '.work-item[data-work-key="adjustments"]')
    await waitFor(
      client,
      '打开调代课',
      'location.search.includes("view=adjustments") && Boolean(document.querySelector(".adjustments-panel"))',
    )
    await waitFor(client, '调代课数据加载', 'Boolean(document.querySelector(".adjustment-form-card")) && !document.querySelector(".adjustments-panel .cls-loading")')
    await setInput(client, '.adjustment-date-input', today)
    await setSelect(client, '.adjustment-type-select', 'extra')
    await setSelect(client, '.adjustment-class-select', testClassId)
    await setInput(client, '.adjustment-subject-input', '数学')
    await setInput(client, '.adjustment-start-input', '21:00')
    await setInput(client, '.adjustment-end-input', '21:40')
    await setInput(client, '.adjustment-room-input', '录播室')
    await setInput(client, '.adjustment-reason-input', ADJUST_REASON)
    await waitFor(client, '未确认时保存按钮禁用', 'Boolean(document.querySelector(".save-adjustment-btn")?.disabled)')
    await setCheckbox(client, '.adjust-confirm-check', true)
    await waitFor(client, '确认后保存按钮可用', '!document.querySelector(".save-adjustment-btn")?.disabled')
    await click(client, '.save-adjustment-btn')
    await waitFor(
      client,
      '调代课记录保存',
      `[...document.querySelectorAll('.adjustment-item')].some((item) => item.textContent.includes(${JSON.stringify(ADJUST_REASON)}) && item.textContent.includes(${JSON.stringify(TEST_CLASS_NAME)}))`,
      18000,
    )
    await assertNoOverflow(client, '调代课 1366×768')
    await capture(client, 's5-adjustments-1366.png')
    await evaluate(client, 'document.querySelector(".history-card")?.scrollIntoView({ block: "start" })')
    await sleep(250)
    await capture(client, 's5-adjustments-history-1366.png')

    const afterWeek = await evaluate(
      client,
      `(async () => {
        const response = await fetch('/api/v1/timetable/view?scope=personal&week_start=${weekStart}', { credentials: 'include' });
        if (!response.ok) throw new Error('读取周课表失败');
        const data = await response.json();
        return data.slots.map((slot) => ({
          id: slot.id,
          weekday: slot.weekday,
          start_time: slot.start_time,
          end_time: slot.end_time,
          class_name: slot.class_name,
          subject_name: slot.subject_name,
          period_type: slot.period_type,
          week_pattern: slot.week_pattern,
        }));
      })()`,
    )
    if (JSON.stringify(beforeWeek) !== JSON.stringify(afterWeek)) {
      throw new Error('调代课记录修改了正式周课表')
    }

    await navigate(client, '/today')
    await waitFor(
      client,
      '今日工作台显示调整',
      `Boolean(document.querySelector('.today-grid')) && [...document.querySelectorAll('.plan-row.adjusted')].some((row) => row.textContent.includes(${JSON.stringify(TEST_CLASS_NAME)}) && row.textContent.includes('临时增加'))`,
      18000,
    )
    await assertNoOverflow(client, '今日工作台调代课联动 1366×768')
    await capture(client, 's5-today-adjusted-1366.png')
    console.log('ADJUSTMENTS_TODAY_OK')

    // 教学首页有数据后的预览与宽屏检查
    await setViewport(client, 1366, 768)
    await navigate(client, '/teaching')
    await waitFor(
      client,
      '教学首页数据汇总',
      'Boolean(document.querySelector(".teaching-home")) && document.querySelector(".teaching-home .banner-stats")?.textContent.includes("1")',
    )
    await assertNoOverflow(client, '教学首页数据态 1366×768')
    await capture(client, 's5-teaching-home-1366.png')

    await setViewport(client, 1920, 1080)
    await navigate(client, '/teaching')
    await waitFor(client, '宽屏教学首页', 'document.querySelectorAll(".teaching-home .work-item.is-clickable").length === 7')
    await assertNoOverflow(client, '教学首页 1920×1080')
    await capture(client, 's5-teaching-home-1920.png')

    await click(client, '.work-item[data-work-key="timetable"]')
    await waitFor(client, '教学首页进入课表', 'location.search.includes("view=timetable") && Boolean(document.querySelector(".timetable-page"))')
    await click(client, '.timetable-page .back-btn')
    await waitFor(client, '课表返回教学首页', 'Boolean(document.querySelector(".teaching-home"))')

    const hasClassroomInteraction = await evaluate(client, 'document.body.innerText.includes("课堂互动")')
    if (hasClassroomInteraction) {
      throw new Error('页面中仍出现已取消的课堂互动模块')
    }
    console.log('WIDE_AND_GLOBAL_OK')
    console.log('ALL_TEACHING_CHECKS_PASSED')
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
  console.error('TEACHING_SMOKE_FAILED', error)
  process.exitCode = 1
})
