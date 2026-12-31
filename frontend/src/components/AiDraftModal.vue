<script setup lang="ts">
import { ref, watch } from 'vue'

import AppIcon from './AppIcon.vue'
import type { AiResponse } from '../api/teaching'
import { copyText } from '../views/teaching/ai-draft'

const props = withDefaults(
  defineProps<{
    open: boolean
    title: string
    subtitle?: string
    response: AiResponse<unknown> | null
    loading: boolean
    error: string
    generateLabel?: string
    applyLabel?: string
    showApply?: boolean
    generateDisabled?: boolean
    generateDisabledHint?: string
  }>(),
  {
    subtitle: '',
    generateLabel: '生成草稿',
    applyLabel: '应用草稿',
    showApply: true,
    generateDisabled: false,
    generateDisabledHint: '',
  },
)

const emit = defineEmits<{
  (event: 'close'): void
  (event: 'generate'): void
  (event: 'parse-paste', value: string): void
  (event: 'apply'): void
}>()

const pastedText = ref('')
const copied = ref('')
let copyTimer: number | undefined

const MODE_LABELS: Record<string, string> = {
  api: 'DeepSeek API 已生成',
  prompt: '提示词降级模式',
  paste: '粘贴解析结果',
}

async function handleCopy(text: string, kind: string): Promise<void> {
  const ok = await copyText(text)
  copied.value = ok ? kind : ''
  if (copyTimer !== undefined) {
    window.clearTimeout(copyTimer)
  }
  if (ok) {
    copyTimer = window.setTimeout(() => {
      copied.value = ''
    }, 2000)
  }
}

function handleParsePaste(): void {
  emit('parse-paste', pastedText.value)
}

function closeModal(): void {
  if (!props.loading) {
    emit('close')
  }
}

watch(
  () => props.open,
  (open) => {
    if (!open) {
      pastedText.value = ''
      copied.value = ''
    }
  },
)

watch(
  () => props.response?.mode,
  (mode) => {
    if (mode === 'prompt') {
      pastedText.value = ''
    } else if (mode === 'paste') {
      pastedText.value = ''
    }
  },
)
</script>

<template>
  <Teleport to="body">
    <div
      v-if="open"
      class="cls-modal-layer ai-draft-layer"
      role="dialog"
      aria-modal="true"
      :aria-label="title"
    >
      <div class="cls-modal-backdrop" @click="closeModal"></div>
      <div class="cls-modal wide ai-draft-modal">
        <header class="cls-modal-head">
          <div>
            <h2>{{ title }}</h2>
            <p v-if="subtitle">{{ subtitle }}</p>
          </div>
          <button type="button" class="cls-modal-close" aria-label="关闭" @click="closeModal">
            <AppIcon name="close" :size="17" />
          </button>
        </header>

        <div class="cls-modal-body ai-draft-body">
          <slot name="controls" />

          <p v-if="error" class="cls-error ai-draft-error" role="alert">
            <span>{{ error }}</span>
          </p>

          <div v-if="loading" class="ai-draft-loading">
            <span class="ai-draft-spinner" aria-hidden="true"></span>
            <span>正在生成草稿，请稍候…</span>
          </div>

          <template v-else-if="response">
            <div class="ai-draft-meta">
              <span class="cls-tag primary">{{ MODE_LABELS[response.mode] || response.mode }}</span>
              <span v-if="response.model" class="ai-draft-model">{{ response.model }}</span>
              <span class="cls-tag muted">草稿不自动写入正式数据</span>
              <span v-if="response.privacy?.desensitized" class="cls-tag accent">
                学生姓名脱敏{{ response.privacy.student_count ? `（${response.privacy.student_count} 名）` : '' }}
              </span>
            </div>

            <p v-if="response.message" class="ai-draft-message">{{ response.message }}</p>

            <template v-if="response.mode === 'prompt' && !response.draft">
              <section class="ai-draft-prompt-box">
                <div class="ai-draft-section-head">
                  <div>
                    <h3>提示词</h3>
                    <p>复制到任意网页 AI，再把返回的 JSON 粘贴到下方即可解析。</p>
                  </div>
                  <button
                    type="button"
                    class="cls-btn secondary small ai-draft-copy-btn"
                    @click="handleCopy(response.prompt, 'prompt')"
                  >
                    {{ copied === 'prompt' ? '已复制' : '复制提示词' }}
                  </button>
                </div>
                <textarea
                  class="cls-textarea ai-draft-prompt-input"
                  rows="9"
                  readonly
                  :value="response.prompt"
                ></textarea>
              </section>

              <section class="ai-draft-paste-box">
                <div class="ai-draft-section-head">
                  <div>
                    <h3>粘贴 AI 返回的 JSON</h3>
                    <p>系统会按当前任务校验字段、规范化分值，并还原学生姓名。</p>
                  </div>
                </div>
                <textarea
                  v-model="pastedText"
                  class="cls-textarea ai-draft-paste-input"
                  rows="6"
                  placeholder="把 AI 返回的完整 JSON 粘贴到这里…"
                ></textarea>
                <div class="ai-draft-paste-actions">
                  <button
                    type="button"
                    class="cls-btn primary small ai-draft-parse-btn"
                    :disabled="loading || !pastedText.trim()"
                    @click="handleParsePaste"
                  >
                    {{ loading ? '解析中…' : '解析粘贴结果' }}
                  </button>
                </div>
              </section>
            </template>

            <template v-else-if="response.draft">
              <div class="ai-draft-result">
                <slot name="draft" />
              </div>
            </template>
          </template>

          <div v-else class="ai-draft-empty">
            <span class="ai-draft-empty-icon"><AppIcon name="knowledge" :size="22" /></span>
            <p>填写上方条件后生成草稿；未配置 API 时会自动切换为提示词复制与粘贴回填模式。</p>
          </div>
        </div>

        <footer class="cls-modal-foot ai-draft-foot">
          <span v-if="generateDisabled && generateDisabledHint" class="ai-draft-hint">
            {{ generateDisabledHint }}
          </span>
          <button type="button" class="cls-btn ghost" :disabled="loading" @click="closeModal">
            关闭
          </button>
          <button
            type="button"
            class="cls-btn secondary ai-draft-generate-btn"
            :disabled="loading || generateDisabled"
            @click="emit('generate')"
          >
            {{ loading ? '生成中…' : generateLabel }}
          </button>
          <button
            v-if="showApply && response?.draft"
            type="button"
            class="cls-btn primary ai-draft-apply-btn"
            :disabled="loading"
            @click="emit('apply')"
          >
            {{ applyLabel }}
          </button>
        </footer>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.ai-draft-layer {
  z-index: 190;
}

.ai-draft-modal {
  width: min(980px, 100%);
}

.ai-draft-body {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.ai-draft-error {
  margin: 0;
}

.ai-draft-loading {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 34px 16px;
  border: 1px dashed var(--color-line);
  border-radius: var(--radius-md);
  color: var(--color-muted);
  font-size: 15px;
}

.ai-draft-spinner {
  width: 18px;
  height: 18px;
  border: 2px solid var(--color-line);
  border-top-color: var(--color-primary);
  border-radius: 50%;
  animation: ai-draft-spin 0.8s linear infinite;
}

@keyframes ai-draft-spin {
  to {
    transform: rotate(360deg);
  }
}

.ai-draft-meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px 8px;
}

.ai-draft-model {
  color: var(--color-muted);
  font-size: 13.5px;
}

.ai-draft-message {
  margin: 0;
  padding: 9px 12px;
  border: 1px solid rgba(31, 91, 82, 0.18);
  border-radius: 10px;
  background: rgba(220, 235, 229, 0.55);
  color: #28594f;
  font-size: 14px;
  line-height: 1.55;
}

.ai-draft-section-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 8px;
}

.ai-draft-section-head h3 {
  margin: 0;
  color: var(--color-ink);
  font-size: 15px;
  line-height: 1.4;
}

.ai-draft-section-head p {
  margin: 2px 0 0;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.5;
}

.ai-draft-prompt-box,
.ai-draft-paste-box {
  padding: 12px 14px;
  border: 1px solid var(--color-line-soft);
  border-radius: 14px;
  background: rgba(255, 253, 248, 0.78);
}

.ai-draft-prompt-input,
.ai-draft-paste-input {
  width: 100%;
  font-family: var(--font-mono, 'Consolas', 'Courier New', monospace);
  font-size: 13px;
  line-height: 1.55;
}

.ai-draft-paste-actions {
  display: flex;
  justify-content: flex-end;
  margin-top: 8px;
}

.ai-draft-result {
  min-width: 0;
}

.ai-draft-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  padding: 32px 20px;
  border: 1px dashed var(--color-line);
  border-radius: var(--radius-md);
  color: var(--color-muted);
  font-size: 14.5px;
  line-height: 1.6;
  text-align: center;
}

.ai-draft-empty p {
  margin: 0;
  max-width: 520px;
}

.ai-draft-empty-icon {
  display: grid;
  place-items: center;
  width: 46px;
  height: 46px;
  border-radius: 14px;
  background: var(--color-primary-soft);
  color: var(--color-primary);
}

.ai-draft-foot {
  justify-content: flex-end;
}

.ai-draft-hint {
  margin-right: auto;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.45;
}
</style>
