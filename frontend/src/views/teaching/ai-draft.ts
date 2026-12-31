import { ref, shallowRef } from 'vue'

import type { AiDraftCommonPayload, AiResponse } from '../../api/teaching'
import { errorMessage } from './teaching-utils'

type AiRunner<T> = (payload: AiDraftCommonPayload) => Promise<AiResponse<T>>

export async function copyText(text: string): Promise<boolean> {
  const value = String(text || '')
  if (!value) {
    return false
  }
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(value)
      return true
    }
  } catch {
    // 回退到临时文本框复制
  }
  try {
    const textarea = document.createElement('textarea')
    textarea.value = value
    textarea.setAttribute('readonly', '')
    textarea.style.position = 'fixed'
    textarea.style.opacity = '0'
    document.body.appendChild(textarea)
    textarea.select()
    const copied = document.execCommand('copy')
    textarea.remove()
    return copied
  } catch {
    return false
  }
}

export function useAiDraft<T>() {
  const loading = ref(false)
  const error = ref('')
  const response = shallowRef<AiResponse<T> | null>(null)
  let lastRunner: AiRunner<T> | null = null
  let lastPayload: AiDraftCommonPayload | null = null

  async function generate<P extends AiDraftCommonPayload>(
    runner: (payload: P) => Promise<AiResponse<T>>,
    payload: P,
  ): Promise<AiResponse<T> | null> {
    if (loading.value) {
      return response.value
    }
    loading.value = true
    error.value = ''
    lastRunner = (nextPayload) => runner(nextPayload as P)
    lastPayload = payload
    try {
      const result = await runner({ ...payload, mode: 'auto' })
      response.value = result
      return result
    } catch (caught) {
      error.value = errorMessage(caught)
      response.value = null
      return null
    } finally {
      loading.value = false
    }
  }

  async function parsePaste(pasted: string): Promise<AiResponse<T> | null> {
    if (loading.value) {
      return response.value
    }
    if (!lastRunner || !lastPayload) {
      error.value = '请先生成提示词，再解析粘贴结果'
      return null
    }
    if (!pasted.trim()) {
      error.value = '请先粘贴 AI 返回的 JSON 结果'
      return null
    }
    loading.value = true
    error.value = ''
    try {
      const result = await lastRunner({
        ...lastPayload,
        mode: 'paste',
        pasted_result: pasted,
      })
      response.value = result
      return result
    } catch (caught) {
      error.value = errorMessage(caught)
      return null
    } finally {
      loading.value = false
    }
  }

  function reset(): void {
    response.value = null
    error.value = ''
    loading.value = false
    lastRunner = null
    lastPayload = null
  }

  return {
    loading,
    error,
    response,
    generate,
    parsePaste,
    reset,
  }
}
