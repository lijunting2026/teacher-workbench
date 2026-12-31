// S7 申报材料包冒烟验收：新建项目、评审标准、材料包、缺口、快照、预览与导出。
// 用法：node scripts/application-smoke.mjs

import { execFileSync, spawn } from 'node:child_process'
import { mkdir, mkdtemp, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'

const EDGE_PATH = process.env.EDGE_PATH || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
const DEBUG_PORT = 9340
const BASE_URL = process.env.WORKBENCH_URL || 'http://127.0.0.1:5173'
const OUTPUT_DIR = path.resolve('demo/preview-2026-12-21')
const PYTHON = path.resolve('backend/.venv/Scripts/python.exe')
const DB_PATH = path.resolve('backend/data/teacher_workbench.db')
const PREFIX = '【S7冒烟】'
const PROJECT_NAME = `${PREFIX}2026年高级教师职称申报`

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

function runCleanup() {
  const code = `
import sqlite3, sys

db = sqlite3.connect(sys.argv[1], timeout=10)
prefix = sys.argv[2]
row = db.execute("select id from users where lower(username) = 'teacher'").fetchone()
if not row:
    print("NO_TEACHER")
    sys.exit(0)
uid = row[0]
db.execute("PRAGMA foreign_keys = OFF")
project_ids = [item[0] for item in db.execute(
    "select id from application_projects where owner_id = ? and name like ?",
    (uid, prefix + "%"),
).fetchall()]
removed = {}
for table in ("application_snapshots", "application_gaps", "application_materials", "application_criteria", "application_sections"):
    if not project_ids:
        removed[table] = 0
        continue
    marks = ",".join("?" for _ in project_ids)
    removed[table] = db.execute(f"delete from {table} where project_id in ({marks})", project_ids).rowcount
if project_ids:
    marks = ",".join("?" for _ in project_ids)
    removed["application_projects"] = db.execute(f"delete from application_projects where id in ({marks})", project_ids).rowcount
else:
    removed["application_projects"] = 0
db.commit()
db.close()
print("S7_SMOKE_CLEANUP", {key: value for key, value in removed.items() if value})
`
  const output = execFileSync(PYTHON, ['-c', code, DB_PATH, PREFIX], {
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
  await sleep(500)
}

async function capture(client, fileName, settleMs = 0) {
  if (settleMs > 0) {
    await sleep(settleMs)
  }
  await evaluate(client, 'window.scrollTo(0, 0)')
  await sleep(200)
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

async function clickButton(client, text, scope = 'document') {
  await evaluate(
    client,
    `(() => {
      const root = ${scope === 'document' ? 'document' : `document.querySelector(${JSON.stringify(scope)})`};
      if (!root) throw new Error('未找到区域：' + ${JSON.stringify(scope)});
      const button = [...root.querySelectorAll('button')].find((item) =>
        item.textContent.replace(/\\s+/g, '').includes(${JSON.stringify(text.replace(/\s+/g, ''))}));
      if (!button) throw new Error('未找到按钮：' + ${JSON.stringify(text)});
      button.click();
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

async function setSelectByLabelText(client, labelText, optionIncludes) {
  await evaluate(
    client,
    `(() => {
      const labels = [...document.querySelectorAll('.cls-field')];
      const label = labels.find((item) => item.querySelector(':scope > span')?.textContent.trim().includes(${JSON.stringify(labelText)}));
      if (!label) throw new Error('未找到字段：' + ${JSON.stringify(labelText)});
      const select = label.querySelector('select');
      if (!select) throw new Error('字段不是下拉框：' + ${JSON.stringify(labelText)});
      const option = [...select.options].find((item) => item.textContent.includes(${JSON.stringify(optionIncludes)}));
      if (!option) throw new Error('未找到选项：' + ${JSON.stringify(optionIncludes)});
      select.value = option.value;
      select.dispatchEvent(new Event('change', { bubbles: true }));
    })()`,
  )
}

async function toggleCheckField(client, labelText) {
  await evaluate(
    client,
    `(() => {
      const fields = [...document.querySelectorAll('.application-check-field')];
      const field = fields.find((item) => item.textContent.includes(${JSON.stringify(labelText)}));
      if (!field) throw new Error('未找到勾选项：' + ${JSON.stringify(labelText)});
      const input = field.querySelector('input[type="checkbox"]');
      if (!input) throw new Error('勾选项没有复选框');
      if (!input.checked) input.click();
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

async function main() {
  await mkdir(OUTPUT_DIR, { recursive: true })
  runCleanup()

  const userDataDir = await mkdtemp(path.join(tmpdir(), 'teacher-workbench-s7-edge-'))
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

    // 1. 申报首页
    await navigate(client, '/application')
    await waitFor(
      client,
      '申报首页加载',
      'Boolean(document.querySelector(".application-home")) && document.querySelectorAll(".application-home .work-item.is-clickable").length === 5',
    )
    await assertNoOverflow(client, '申报首页 1366×768')
    await capture(client, 's7-application-home-1366.png')
    console.log('HOME_OK')

    // 2. 新建项目
    await click(client, '[data-work-key="project"]')
    await waitFor(client, '新建项目表单', 'Boolean(document.querySelector(".application-create-card"))')
    await setFieldByLabel(client, '项目名称', PROJECT_NAME)
    await setFieldByLabel(client, '申报截止日期', '2027-01-15')
    await setFieldByLabel(client, '申报人', '李老师')
    await evaluate(client, 'document.querySelector(".application-create-card form").requestSubmit()')
    await waitFor(
      client,
      '项目创建完成',
      'Boolean(document.querySelector(".application-project-card")) && document.body.innerText.includes(' + JSON.stringify(PROJECT_NAME) + ')',
    )
    await waitFor(
      client,
      '默认板块与指标',
      'document.querySelectorAll(".application-metric-tile").length === 4 && document.body.innerText.includes("待录标准")',
    )
    console.log('PROJECT_CREATED')

    // 3. 录入评审标准
    await navigate(client, '/application?view=criteria')
    await waitFor(client, '评审标准页', 'Boolean(document.querySelector(".application-panel"))')
    await clickButton(client, '新增评审标准')
    await waitFor(client, '标准弹窗', 'Boolean(document.querySelector(".cls-modal"))')
    await setFieldByLabel(client, '标准编号', 'C1')
    await setFieldByLabel(client, '类别', '教学工作量')
    await setFieldByLabel(client, '标准标题', '近五年年均教学工作量达到规定要求')
    await setFieldByLabel(client, '要求原文', '近五年年均课时量达到规定要求。')
    await setFieldByLabel(client, '原文出处（文件名称）', '桂人社规〔2025〕2号')
    await setFieldByLabel(client, '出处位置', '附件 1 第 3 页')
    await toggleCheckField(client, '标记为硬性条件')
    await evaluate(client, 'document.querySelector("form.cls-modal").requestSubmit()')
    await waitFor(
      client,
      '标准保存完成',
      'document.querySelectorAll(".application-criterion-card").length === 1 && !document.querySelector(".cls-modal")',
    )
    const criterionText = await evaluate(
      client,
      'document.querySelector(".application-criterion-card").innerText',
    )
    if (!criterionText.includes('桂人社规〔2025〕2号') || !criterionText.includes('待补材料')) {
      throw new Error(`评审标准内容异常：${criterionText}`)
    }
    await capture(client, 's7-application-criteria-1366.png')
    console.log('CRITERIA_OK')

    // 4. 缺口清单：自动生成阻断级缺口
    await navigate(client, '/application?view=gaps')
    await waitFor(client, '缺口清单', 'document.querySelectorAll(".application-gap-card").length === 1')
    const gapText = await evaluate(client, 'document.querySelector(".application-gap-card").innerText')
    if (!gapText.includes('缺少佐证') || !gapText.includes('阻断') || !gapText.includes('缺少材料')) {
      throw new Error(`自动缺口内容异常：${gapText}`)
    }
    await assertNoOverflow(client, '缺口清单 1366×768')
    await capture(client, 's7-application-gaps-1366.png')
    console.log('GAPS_OK')

    // 5. 材料包：填写个人简介 + 新增材料并关联标准
    await navigate(client, '/application?view=package')
    await waitFor(
      client,
      '材料包板块加载',
      'document.querySelectorAll(".application-section-card").length === 6',
    )
    await evaluate(
      client,
      `(() => {
        const cards = [...document.querySelectorAll('.application-section-card')];
        const card = cards.find((item) => item.querySelector('.application-section-title-input')?.value === '个人简介');
        if (!card) throw new Error('未找到个人简介板块');
        const textarea = card.querySelector('textarea');
        const setter = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set;
        setter.call(textarea, '李老师，高中数学一级教师，从教十二年，主持校级课题一项。');
        textarea.dispatchEvent(new Event('input', { bubbles: true }));
        const button = [...card.querySelectorAll('button')].find((item) => item.textContent.includes('保存板块'));
        button.click();
      })()`,
    )
    await sleep(900)
    await clickButton(client, '新增材料')
    await waitFor(client, '材料弹窗', 'Boolean(document.querySelector(".cls-modal"))')
    await setFieldByLabel(client, '材料标题', '近五年教学工作量证明')
    await setSelectByLabelText(client, '对应评审标准', '近五年年均教学工作量')
    await setFieldByLabel(client, '落款 / 取得日期', '2026-09-01')
    await setFieldByLabel(client, '来源 / 存放位置', '教务处档案室')
    await setFieldByLabel(client, '说明（可选）', '教务处盖章')
    await evaluate(client, 'document.querySelector("form.cls-modal").requestSubmit()')
    await waitFor(
      client,
      '材料保存完成',
      'document.querySelectorAll(".application-material-card").length === 1 && !document.querySelector(".cls-modal")',
    )
    const materialText = await evaluate(
      client,
      'document.querySelector(".application-material-card").innerText',
    )
    if (!materialText.includes('近五年教学工作量证明') || !materialText.includes('近五年年均教学工作量')) {
      throw new Error(`材料卡片内容异常：${materialText}`)
    }
    // 刷新校验简介已落库
    await navigate(client, '/application?view=package')
    await waitFor(
      client,
      '材料包重新加载',
      'document.querySelectorAll(".application-material-card").length === 1',
    )
    const profileSaved = await evaluate(
      client,
      `(() => {
        const cards = [...document.querySelectorAll('.application-section-card')];
        const card = cards.find((item) => item.querySelector('.application-section-title-input')?.value === '个人简介');
        return Boolean(card && card.querySelector('textarea')?.value.includes('从教十二年'));
      })()`,
    )
    if (!profileSaved) {
      throw new Error('个人简介未成功保存')
    }
    await assertNoOverflow(client, '材料包 1366×768')
    await capture(client, 's7-application-package-1366.png')
    console.log('PACKAGE_OK')

    // 6. 缺口自动关闭
    await navigate(client, '/application?view=gaps')
    await waitFor(
      client,
      '待处理缺口清空',
      'Boolean(document.querySelector(".application-empty")) && document.body.innerText.includes("没有待处理缺口")',
    )
    await clickButton(client, '全部')
    await waitFor(client, '全部缺口显示', 'document.querySelectorAll(".application-gap-card").length === 1')
    const resolvedText = await evaluate(client, 'document.querySelector(".application-gap-card").innerText')
    if (!resolvedText.includes('已补齐')) {
      throw new Error(`缺口状态未自动关闭：${resolvedText}`)
    }
    console.log('GAPS_AUTO_RESOLVED')

    // 7. 项目页指标与预览
    await navigate(client, '/application?view=project')
    await waitFor(
      client,
      '项目指标更新',
      'document.querySelectorAll(".application-metric-tile").length === 4 && document.body.innerText.includes("100%")',
    )
    const noticeText = await evaluate(client, 'document.querySelector(".application-metrics-note").innerText')
    if (!noticeText.includes('辅助参考')) {
      throw new Error(`缺少完整度辅助说明：${noticeText}`)
    }
    await assertNoOverflow(client, '当前项目 1366×768')
    await capture(client, 's7-application-project-1366.png')

    await clickButton(client, '预览', '.application-toolbar-actions')
    await waitFor(
      client,
      '预览分页加载',
      'document.querySelectorAll(".application-preview-page").length >= 4',
    )
    const previewText = await evaluate(
      client,
      'document.querySelector(".application-preview-modal").innerText',
    )
    if (!previewText.includes('材料包预览') || !previewText.includes('附件 1：近五年教学工作量证明')) {
      throw new Error('预览内容缺少附件或标题')
    }
    if (!previewText.includes('个人简介') || !previewText.includes('第 1 页')) {
      throw new Error('预览目录或页码缺失')
    }
    await capture(client, 's7-application-preview-1366.png')
    await click(client, '.cls-modal-close')
    await sleep(200)
    console.log('PREVIEW_OK')

    // 8. 导出 DOCX/PDF 与导出快照
    const exportState = await evaluate(
      client,
      `(async () => {
        const overview = await (await fetch('/api/v1/application/overview', { credentials: 'include' })).json();
        const id = overview.current_project.id;
        const docx = await fetch('/api/v1/application/projects/' + id + '/export?format=docx', { credentials: 'include' });
        const pdf = await fetch('/api/v1/application/projects/' + id + '/export?format=pdf', { credentials: 'include' });
        const docxBuf = new Uint8Array(await docx.arrayBuffer());
        const pdfBuf = new Uint8Array(await pdf.arrayBuffer());
        const snapshots = await (await fetch('/api/v1/application/projects/' + id + '/snapshots', { credentials: 'include' })).json();
        return {
          docxStatus: docx.status,
          docxMagic: String.fromCharCode(docxBuf[0], docxBuf[1]),
          pdfStatus: pdf.status,
          pdfMagic: String.fromCharCode(...pdfBuf.slice(0, 5)),
          snapshotCount: snapshots.length,
          snapshotTriggers: snapshots.map((item) => item.trigger),
        };
      })()`,
    )
    console.log('EXPORT_STATE', JSON.stringify(exportState))
    if (
      exportState.docxStatus !== 200 ||
      exportState.docxMagic !== 'PK' ||
      exportState.pdfStatus !== 200 ||
      exportState.pdfMagic !== '%PDF-' ||
      !exportState.snapshotTriggers.includes('export')
    ) {
      throw new Error(`导出或导出快照异常：${JSON.stringify(exportState)}`)
    }
    console.log('EXPORT_OK')

    // 9. 历史与快照页
    await navigate(client, '/application?view=history')
    await waitFor(client, '快照列表', 'document.querySelectorAll(".application-snapshot-card").length >= 1')
    const historyText = await evaluate(client, 'document.querySelector(".application-snapshot-card").innerText')
    if (!historyText.includes('导出快照')) {
      throw new Error(`快照列表缺少导出快照：${historyText}`)
    }
    await assertNoOverflow(client, '历史与快照 1366×768')
    await capture(client, 's7-application-history-1366.png')
    console.log('HISTORY_OK')

    // 10. 宽屏与全局检查
    await setViewport(client, 1920, 1080)
    await navigate(client, '/application')
    await waitFor(
      client,
      '宽屏申报首页',
      'document.querySelectorAll(".application-home .work-item.is-clickable").length === 5',
    )
    await assertNoOverflow(client, '申报首页 1920×1080')
    await capture(client, 's7-application-home-1920.png')

    await navigate(client, '/application?view=package')
    await waitFor(
      client,
      '宽屏材料包',
      'document.querySelectorAll(".application-section-card").length === 6',
    )
    await assertNoOverflow(client, '材料包 1920×1080')
    await capture(client, 's7-application-package-1920.png')

    const hasClassroomInteraction = await evaluate(client, 'document.body.innerText.includes("课堂互动")')
    if (hasClassroomInteraction) {
      throw new Error('页面中仍出现已取消的课堂互动模块')
    }
    console.log('WIDE_AND_GLOBAL_OK')
    console.log('ALL_APPLICATION_CHECKS_PASSED')
  } finally {
    if (client) {
      client.close()
    }
    edge.kill()
    await sleep(400)
    await rm(userDataDir, { recursive: true, force: true }).catch(() => undefined)
    runCleanup()
  }
}

main().catch((error) => {
  console.error('APPLICATION_SMOKE_FAILED', error)
  process.exitCode = 1
})
