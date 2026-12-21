import { onBeforeUnmount, onMounted } from 'vue'

import { sendWellnessHeartbeat, type WellnessToday } from '../api/today'

const IDLE_LIMIT_MS = 5 * 60 * 1000
const HEARTBEAT_INTERVAL_MS = 30 * 1000

export function usePresence(): void {
  let lastActivityAt = Date.now()
  let focused = typeof document !== 'undefined' ? document.hasFocus() : true
  let timer: number | undefined
  let stopped = false
  let sending = false

  function isActive(): boolean {
    if (typeof document === 'undefined' || document.visibilityState !== 'visible') {
      return false
    }
    return focused && Date.now() - lastActivityAt <= IDLE_LIMIT_MS
  }

  function markActivity(): void {
    lastActivityAt = Date.now()
  }

  function notifyHeartbeat(data: WellnessToday): void {
    window.dispatchEvent(new CustomEvent('workbench:heartbeat', { detail: data }))
    window.dispatchEvent(new CustomEvent('workbench:notifications-refresh'))
  }

  async function send(active: boolean): Promise<void> {
    if (stopped || sending) {
      return
    }
    sending = true
    try {
      const data = await sendWellnessHeartbeat(active)
      notifyHeartbeat(data)
    } catch {
      // 心跳属于后台辅助能力，失败时不打扰当前工作
    } finally {
      sending = false
    }
  }

  function handleFocus(): void {
    focused = true
    markActivity()
    void send(isActive())
  }

  function handleBlur(): void {
    focused = false
    void send(false)
  }

  function handleVisibility(): void {
    if (document.visibilityState === 'visible') {
      focused = document.hasFocus()
      markActivity()
      void send(isActive())
    } else {
      void send(false)
    }
  }

  onMounted(() => {
    focused = document.hasFocus()
    lastActivityAt = Date.now()
    window.addEventListener('pointerdown', markActivity, { passive: true })
    window.addEventListener('keydown', markActivity, { passive: true })
    window.addEventListener('mousemove', markActivity, { passive: true })
    window.addEventListener('wheel', markActivity, { passive: true })
    window.addEventListener('scroll', markActivity, { passive: true })
    window.addEventListener('focus', handleFocus)
    window.addEventListener('blur', handleBlur)
    document.addEventListener('visibilitychange', handleVisibility)
    void send(isActive())
    timer = window.setInterval(() => {
      void send(isActive())
    }, HEARTBEAT_INTERVAL_MS)
  })

  onBeforeUnmount(() => {
    stopped = true
    if (timer !== undefined) {
      window.clearInterval(timer)
    }
    window.removeEventListener('pointerdown', markActivity)
    window.removeEventListener('keydown', markActivity)
    window.removeEventListener('mousemove', markActivity)
    window.removeEventListener('wheel', markActivity)
    window.removeEventListener('scroll', markActivity)
    window.removeEventListener('focus', handleFocus)
    window.removeEventListener('blur', handleBlur)
    document.removeEventListener('visibilitychange', handleVisibility)
  })
}
