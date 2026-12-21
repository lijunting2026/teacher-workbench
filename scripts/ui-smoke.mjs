// UI 冒烟验收：用 Edge 无头浏览器走真实登录、刷新保持、7 个一级菜单切换，并输出截图。
// 用法：node scripts/ui-smoke.mjs

import { spawn } from 'node:child_process'
import { mkdir, mkdtemp, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'

const EDGE_PATH = process.env.EDGE_PATH || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
const DEBUG_PORT = 9333
const BASE_URL = process.env.WORKBENCH_URL || 'http://127.0.0.1:5173'
const OUTPUT_DIR = path.resolve('demo/preview-2026-12-20')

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
  await sleep(400)
}

async function main() {
  await mkdir(OUTPUT_DIR, { recursive: true })
  const userDataDir = await mkdtemp(path.join(tmpdir(), 'teacher-workbench-edge-'))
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

    // 1. 1366×768 登录页、错误密码提示、登录进场
    await setViewport(client, 1366, 768)
    await navigate(client, '/login')
    await waitFor(client, '登录页渲染', 'Boolean(document.querySelector(".login-card"))')
    await sleep(700)
    await capture(client, 's1-login-1366.png')

    await submitLogin(client, 'teacher', 'wrong-password')
    await waitFor(
      client,
      '错误密码提示',
      'Boolean(document.querySelector(".login-error")) && document.querySelector(".login-error").textContent.includes("用户名或密码错误")',
    )

    await submitLogin(client, 'teacher', 'teacher123')
    await waitForToday(client)

    const homeState = await evaluate(
      client,
      `(() => ({
        path: location.pathname,
        navCount: document.querySelectorAll('.nav-item').length,
        navLabels: [...document.querySelectorAll('.nav-item')].map((el) => el.textContent.trim()),
        heading: document.querySelector('.workbench-head h1')?.textContent.trim(),
        user: document.querySelector('.topbar-user')?.textContent.trim(),
        overflowX: document.documentElement.scrollWidth > document.documentElement.clientWidth,
        cards: document.querySelectorAll('.work-item').length,
      }))()`,
    )
    console.log('HOME_STATE', JSON.stringify(homeState))
    if (homeState.path !== '/today' || homeState.navCount !== 7 || homeState.overflowX) {
      throw new Error(`首页状态不符合预期：${JSON.stringify(homeState)}`)
    }
    await capture(client, 's1-today-1366.png')

    // 2. 刷新保持登录
    await client.send('Page.reload')
    await waitForToday(client)
    const reloadUser = await evaluate(client, 'document.querySelector(".topbar-user")?.textContent.trim()')
    if (reloadUser !== homeState.user) {
      throw new Error(`刷新后登录状态丢失：${reloadUser}`)
    }
    console.log('REFRESH_OK')

    // 3. 7 个一级菜单切换 + 手动收起侧栏（不自动收起/展开其他项）
    const routes = [
      ['教学', '/teaching'],
      ['班级', '/class'],
      ['成长', '/growth'],
      ['申报', '/application'],
      ['知识库', '/knowledge'],
      ['设置', '/settings'],
      ['今日', '/today'],
    ]
    for (const [label, expectedPath] of routes) {
      await evaluate(
        client,
        `(() => {
          const button = [...document.querySelectorAll('.nav-item')].find((el) => el.textContent.trim() === ${JSON.stringify(label)});
          if (!button) throw new Error('未找到菜单：' + ${JSON.stringify(label)});
          button.click();
        })()`,
      )
      await waitFor(client, `切换到 ${label}`, `location.pathname === ${JSON.stringify(expectedPath)}`)
      await sleep(320)
      const collapsedAfterSwitch = await evaluate(
        client,
        'document.querySelector(".app-shell")?.classList.contains("is-collapsed") || false',
      )
      if (collapsedAfterSwitch) {
        throw new Error(`切换菜单时侧栏被自动收起：${label}`)
      }
      if (label === '教学') {
        await capture(client, 's1-teaching-1366.png')
      }
      if (label === '设置') {
        const hasPasswordForm = await evaluate(client, 'Boolean(document.querySelector(".password-form"))')
        if (!hasPasswordForm) {
          throw new Error('设置页未渲染修改密码表单')
        }
        await capture(client, 's1-settings-1366.png')
      }
    }

    await evaluate(client, 'document.querySelector(".sidebar-toggle").click()')
    await sleep(350)
    const collapsedNow = await evaluate(
      client,
      'document.querySelector(".app-shell")?.classList.contains("is-collapsed") || false',
    )
    if (!collapsedNow) {
      throw new Error('手动收起侧栏失败')
    }
    await evaluate(client, 'document.querySelector(".sidebar-toggle").click()')
    await sleep(350)
    const expandedNow = await evaluate(
      client,
      '!document.querySelector(".app-shell")?.classList.contains("is-collapsed")',
    )
    if (!expandedNow) {
      throw new Error('手动展开侧栏失败')
    }
    console.log('NAV_AND_SIDEBAR_OK')

    // 4. 1920×1080 登录页与今日页
    await client.send('Network.clearBrowserCookies')
    await setViewport(client, 1920, 1080)
    await navigate(client, '/login')
    await waitFor(client, '1920 登录页', 'Boolean(document.querySelector(".login-card"))')
    await sleep(700)
    await capture(client, 's1-login-1920.png')

    await submitLogin(client, 'teacher', 'teacher123')
    await waitForToday(client)
    const wideOverflow = await evaluate(
      client,
      'document.documentElement.scrollWidth > document.documentElement.clientWidth',
    )
    if (wideOverflow) {
      throw new Error('1920×1080 出现横向溢出')
    }
    await capture(client, 's1-today-1920.png')
    console.log('WIDE_OK')

    // 5. 退出登录回到登录页
    await evaluate(client, 'document.querySelector(".logout-btn").click()')
    await waitFor(client, '退出后回到登录页', 'location.pathname === "/login"')
    console.log('LOGOUT_OK')

    console.log('ALL_UI_CHECKS_PASSED')
  } finally {
    if (client) {
      client.close()
    }
    edge.kill()
  }
}

main().catch((error) => {
  console.error('UI_SMOKE_FAILED', error)
  process.exitCode = 1
})
