// S2 今日工作台冒烟验收：状态胶囊、健康提醒、天气、通知、待办、收集箱、周简报与课表跳转。
// 用法：node scripts/today-smoke.mjs

import { spawn } from 'node:child_process'
import { mkdir, mkdtemp, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'

const EDGE_PATH = process.env.EDGE_PATH || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
const DEBUG_PORT = 9334
const BASE_URL = process.env.WORKBENCH_URL || 'http://127.0.0.1:5173'
const OUTPUT_DIR = path.resolve('demo/preview-2026-12-21')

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
  await client.send('Page.addScriptToEvaluateOnNewDocument', {
    source: "Object.defineProperty(Document.prototype, 'hasFocus', { value: () => true, configurable: true });",
  })
  await client.send('Emulation.setFocusEmulationEnabled', { enabled: true })
  await client.send('Runtime.enable')
  await client.send('Network.enable')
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

async function waitFor(client, description, expression, timeout = 12000) {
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
}

async function waitForToday(client) {
  await waitFor(
    client,
    '进入今日工作台',
    'location.pathname === "/today" && document.querySelectorAll(".nav-item").length === 7 && Boolean(document.querySelector(".workbench-head h1"))',
  )
  await waitFor(client, '今日卡片加载', 'Boolean(document.querySelector(".today-grid") && document.querySelector(".hero-card") && document.querySelector(".todo-card"))')
  await waitFor(
    client,
    '顶栏状态与通知初始化',
    'Boolean(document.querySelector(".status-capsule") && document.querySelector(".notice-trigger")) && document.querySelector(".capsule-copy strong")?.textContent.trim() !== "状态"',
    15000,
  )
  await waitFor(
    client,
    '天气卡加载完成',
    'Boolean(document.querySelector(".weather-card .weather-now") || document.querySelector(".weather-card .card-empty .link-btn"))',
    25000,
  )
  await evaluate(client, 'window.dispatchEvent(new Event("focus"))')
  await waitFor(
    client,
    '健康计时激活',
    '!document.querySelector(".health-status")?.textContent.includes("未检测到活跃使用")',
    10000,
  )
  await sleep(300)
}

async function fillAndSubmit(client, formSelector, value) {
  await evaluate(
    client,
    `(() => {
      const form = document.querySelector(${JSON.stringify(formSelector)});
      if (!form) throw new Error('未找到表单');
      const input = form.querySelector('input');
      const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
      setter.call(input, ${JSON.stringify(value)});
      input.dispatchEvent(new Event('input', { bubbles: true }));
      form.requestSubmit();
    })()`,
  )
}

async function waitForRow(client, description, rowSelector, itemSelector, value) {
  await waitFor(
    client,
    description,
    `[...document.querySelectorAll(${JSON.stringify(rowSelector)})].some((row) => row.querySelector(${JSON.stringify(itemSelector)})?.textContent.trim() === ${JSON.stringify(value)})`,
  )
}

async function clickInRow(client, rowSelector, itemSelector, value, actionSelector) {
  await evaluate(
    client,
    `(() => {
      const row = [...document.querySelectorAll(${JSON.stringify(rowSelector)})].find((item) => item.querySelector(${JSON.stringify(itemSelector)})?.textContent.trim() === ${JSON.stringify(value)});
      if (!row) throw new Error('未找到目标行');
      const target = row.querySelector(${JSON.stringify(actionSelector)});
      if (!target) throw new Error('未找到行内操作按钮');
      target.click();
    })()`,
  )
}

async function waitForRowGone(client, description, rowSelector, itemSelector, value) {
  await waitFor(
    client,
    description,
    `![...document.querySelectorAll(${JSON.stringify(rowSelector)})].some((row) => row.querySelector(${JSON.stringify(itemSelector)})?.textContent.trim() === ${JSON.stringify(value)})`,
  )
}

async function deleteRowWithConfirm(client, rowSelector, itemSelector, value) {
  await clickInRow(client, rowSelector, itemSelector, value, '.row-action')
  await waitFor(
    client,
    '删除二次确认状态',
    `[...document.querySelectorAll(${JSON.stringify(rowSelector)})].some((row) => row.querySelector(${JSON.stringify(itemSelector)})?.textContent.trim() === ${JSON.stringify(value)} && row.querySelector('.row-action.confirming'))`,
  )
  await clickInRow(client, rowSelector, itemSelector, value, '.row-action')
  await waitForRowGone(client, '删除完成', rowSelector, itemSelector, value)
}

async function cleanupSmokeTodos(client) {
  await evaluate(
    client,
    `(async () => {
      const response = await fetch('/api/v1/today/todos?include_done=true', { credentials: 'include' });
      if (!response.ok) return false;
      const data = await response.json();
      const items = Array.isArray(data.items) ? data.items : [];
      for (const item of items) {
        if (item.title.startsWith('冒烟待办') || item.title.startsWith('冒烟收集')) {
          await fetch('/api/v1/today/todos/' + encodeURIComponent(item.id), { method: 'DELETE', credentials: 'include' });
        }
      }
      return true;
    })()`,
  )
}

async function main() {
  await mkdir(OUTPUT_DIR, { recursive: true })
  const userDataDir = await mkdtemp(path.join(tmpdir(), 'teacher-workbench-s2-edge-'))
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
    await waitForToday(client)

    const initialState = await evaluate(
      client,
      `(() => {
        const selectors = ['.hero-card', '.plan-card', '.weather-card', '.todo-card', '.health-card', '.inbox-card', '.brief-card'];
        const cards = selectors.map((selector) => {
          const element = document.querySelector(selector);
          if (!element) return { selector, visible: false };
          const rect = element.getBoundingClientRect();
          return { selector, visible: rect.width > 0 && rect.height > 0 };
        });
        return {
          path: location.pathname,
          navCount: document.querySelectorAll('.nav-item').length,
          heading: document.querySelector('.workbench-head h1')?.textContent.trim(),
          cards,
          overflowX: document.documentElement.scrollWidth > document.documentElement.clientWidth,
          hasStatus: Boolean(document.querySelector('.status-capsule')),
          hasNotice: Boolean(document.querySelector('.notice-trigger')),
          weatherState: document.querySelector('.weather-card .weather-now') ? 'available' : 'fallback',
        };
      })()`,
    )
    console.log('TODAY_STATE', JSON.stringify(initialState))
    if (
      initialState.path !== '/today' ||
      initialState.navCount !== 7 ||
      initialState.heading !== '今日' ||
      initialState.overflowX ||
      initialState.cards.some((card) => !card.visible) ||
      !initialState.hasStatus ||
      !initialState.hasNotice
    ) {
      throw new Error(`今日首屏状态不符合预期：${JSON.stringify(initialState)}`)
    }
    await capture(client, 's2-today-1366.png')

    // 1920×1080（在写入冒烟数据前截取干净预览）
    await setViewport(client, 1920, 1080)
    await navigate(client, '/today')
    await waitForToday(client)
    const wideOverflow = await evaluate(
      client,
      'document.documentElement.scrollWidth > document.documentElement.clientWidth',
    )
    if (wideOverflow) {
      throw new Error('1920×1080 出现横向溢出')
    }
    await capture(client, 's2-today-1920.png')
    console.log('WIDE_OK')

    await setViewport(client, 1366, 768)
    await navigate(client, '/today')
    await waitForToday(client)

    // 周简报弹窗（在写入冒烟数据前截取干净预览）
    await evaluate(client, 'document.querySelector(".brief-btn")?.click()')
    await waitFor(client, '周简报弹窗', 'Boolean(document.querySelector(".brief-modal"))')
    await waitFor(
      client,
      '周简报内容加载',
      'Boolean(document.querySelector(".brief-modal .brief-notice") && document.querySelectorAll(".brief-modal .brief-section").length >= 1)',
      15000,
    )
    await sleep(250)
    await capture(client, 's2-weekly-brief-1366.png')
    await evaluate(client, 'document.querySelector(".brief-modal .modal-foot .btn.ghost")?.click()')
    await waitFor(client, '周简报弹窗关闭', '!document.querySelector(".brief-modal")')
    console.log('WEEKLY_BRIEF_OK')


    // 待办：新增 → 完成；新增 → 二次确认删除
    const stamp = Date.now()
    const todoDoneTitle = `冒烟待办完成-${stamp}`
    const todoDeleteTitle = `冒烟待办删除-${stamp}`
    await fillAndSubmit(client, '.todo-card .quick-form', todoDoneTitle)
    await waitForRow(client, '待办新增', '.todo-row', '.todo-title', todoDoneTitle)
    await clickInRow(client, '.todo-row', '.todo-title', todoDoneTitle, '.check-btn')
    await waitForRowGone(client, '待办完成归档', '.todo-row', '.todo-title', todoDoneTitle)

    await fillAndSubmit(client, '.todo-card .quick-form', todoDeleteTitle)
    await waitForRow(client, '待办再次新增', '.todo-row', '.todo-title', todoDeleteTitle)
    await deleteRowWithConfirm(client, '.todo-row', '.todo-title', todoDeleteTitle)
    console.log('TODO_CRUD_OK')

    // 收集箱：新增 → 转待办 → 删除
    const inboxTitle = `冒烟收集-${stamp}`
    await fillAndSubmit(client, '.inbox-card .quick-form', inboxTitle)
    await waitForRow(client, '收集箱新增', '.inbox-row', '.inbox-text', inboxTitle)
    const inboxItemId = await evaluate(
      client,
      `(async () => {
        const response = await fetch('/api/v1/today/inbox', { credentials: 'include' });
        const data = await response.json();
        return data.items.find((item) => item.content === ${JSON.stringify(inboxTitle)})?.id || '';
      })()`,
    )
    if (!inboxItemId) {
      throw new Error('未能读取收集项 ID')
    }
    await clickInRow(client, '.inbox-row', '.inbox-text', inboxTitle, '.mini-text')
    await waitForRowGone(client, '收集箱转待办', '.inbox-row', '.inbox-text', inboxTitle)
    await waitForRow(client, '收集内容进入待办', '.todo-row', '.todo-title', inboxTitle)
    await deleteRowWithConfirm(client, '.todo-row', '.todo-title', inboxTitle)
    await evaluate(
      client,
      `fetch('/api/v1/today/inbox/' + encodeURIComponent(${JSON.stringify(inboxItemId)}), { method: 'DELETE', credentials: 'include' })`,
    )
    console.log('INBOX_CONVERT_OK')

    // 健康打卡：起身与喝水
    await evaluate(client, 'document.querySelector(".health-card .soft-btn")?.click()')
    await waitFor(client, '起身记录完成', 'document.querySelector(".health-card .soft-btn") && !document.querySelector(".health-card .soft-btn").disabled')
    await evaluate(client, 'document.querySelector(".health-card .soft-btn.water")?.click()')
    await waitFor(client, '喝水记录完成', 'document.querySelector(".health-card .soft-btn.water") && !document.querySelector(".health-card .soft-btn.water").disabled')
    console.log('WELLNESS_ACTIONS_OK')

    // 健康设置弹窗
    await evaluate(client, 'document.querySelector(".health-card .text-icon-btn")?.click()')
    await waitFor(client, '健康设置弹窗', 'Boolean(document.querySelector(".settings-modal"))')
    await evaluate(client, 'document.querySelector(".settings-modal .icon-btn")?.click()')
    await waitFor(client, '健康设置弹窗关闭', '!document.querySelector(".settings-modal")')

    // 状态胶囊：切换备课 → 延长入口可见 → 结束手动状态
    await evaluate(client, 'document.querySelector(".status-capsule")?.click()')
    await waitFor(client, '状态面板打开', 'Boolean(document.querySelector(".status-popover"))')
    await evaluate(
      client,
      `(() => {
        const option = [...document.querySelectorAll('.status-popover .option-btn')].find((item) => item.textContent.trim().startsWith('备课'));
        if (!option) throw new Error('未找到备课状态');
        option.click();
      })()`,
    )
    await waitFor(
      client,
      '切换为手动备课',
      'document.querySelector(".status-capsule")?.textContent.includes("备课") && document.querySelector(".status-capsule")?.textContent.includes("手动")',
    )
    await sleep(3500)
    await evaluate(client, 'document.querySelector(".status-capsule")?.click()')
    await waitFor(client, '手动状态操作区', 'Boolean(document.querySelector(".status-popover .manual-actions"))')
    await sleep(250)
    await capture(client, 's2-status-1366.png')
    await evaluate(client, 'document.querySelector(".status-popover .manual-btn.end")?.click()')
    await waitFor(
      client,
      '结束手动状态',
      '!document.querySelector(".status-capsule")?.textContent.includes("手动")',
    )
    await evaluate(client, 'document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }))')
    await waitFor(client, '状态面板关闭', '!document.querySelector(".status-popover")')
    console.log('STATUS_SWITCH_OK')

    // 通知中心：打开、读取列表、关闭
    await evaluate(client, 'document.querySelector(".notice-trigger")?.click()')
    await waitFor(client, '通知中心打开', 'Boolean(document.querySelector(".notice-panel"))')
    await sleep(300)
    await evaluate(client, 'document.querySelector(".notice-panel .panel-actions .icon-btn")?.click()')
    await waitFor(client, '通知中心关闭', '!document.querySelector(".notice-panel")')
    console.log('NOTIFICATION_CENTER_OK')

    // 天气：在线时切换 7 天并切回 24 小时；离线降级时验证重试入口
    const weatherOnline = await evaluate(client, 'Boolean(document.querySelector(".weather-card .weather-now"))')
    if (weatherOnline) {
      await evaluate(
        client,
        `(() => {
          const button = [...document.querySelectorAll('.weather-tabs button')].find((item) => item.textContent.includes('7'));
          if (!button) throw new Error('未找到 7 天标签');
          button.click();
        })()`,
      )
      await waitFor(client, '切换到 7 天预报', 'document.querySelectorAll(".weather-tabs button")[1]?.classList.contains("active")')
      await evaluate(client, 'document.querySelectorAll(".weather-tabs button")[0]?.click()')
      await waitFor(client, '切回 24 小时预报', 'document.querySelectorAll(".weather-tabs button")[0]?.classList.contains("active")')
      await evaluate(client, 'document.querySelector(".weather-card .icon-btn")?.click()')
      await waitFor(client, '天气刷新完成', 'document.querySelector(".weather-card .icon-btn") && !document.querySelector(".weather-card .icon-btn").disabled', 20000)
    } else {
      const hasWeatherRetry = await evaluate(client, 'Boolean(document.querySelector(".weather-card .card-empty .link-btn"))')
      if (!hasWeatherRetry) {
        throw new Error('天气不可用时未展示重试入口')
      }
    }
    console.log('WEATHER_OK', weatherOnline ? 'online' : 'fallback')


    // 今日页跳转课表
    await evaluate(client, 'document.querySelector(".hero-card .link-btn")?.click()')
    await waitFor(
      client,
      '进入课表视图',
      'location.pathname === "/teaching" && location.search.includes("view=timetable") && Boolean(document.querySelector(".timetable-page"))',
    )
    await evaluate(client, 'document.querySelector(".timetable-page .back-btn")?.click()')
    await waitFor(client, '返回教学总览', 'Boolean(document.querySelector(".workbench-page")) && !document.querySelector(".timetable-page")')
    console.log('TIMETABLE_LINK_OK')

    await cleanupSmokeTodos(client)
    console.log('SMOKE_DATA_CLEANED')


    console.log('ALL_TODAY_CHECKS_PASSED')
  } finally {
    if (client) {
      client.close()
    }
    edge.kill()
  }
}

main().catch((error) => {
  console.error('TODAY_SMOKE_FAILED', error)
  process.exitCode = 1
})
