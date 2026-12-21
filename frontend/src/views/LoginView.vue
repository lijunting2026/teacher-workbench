<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { NButton, NInput } from 'naive-ui'

import { ApiError } from '../api/client'
import { useAuthStore } from '../stores/auth'

const router = useRouter()
const auth = useAuthStore()

const form = reactive({
  username: '',
  password: '',
})
const errorMessage = ref('')
const entering = ref(false)

function prefersReducedMotion(): boolean {
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches
}

async function handleSubmit(): Promise<void> {
  if (auth.loading || entering.value) {
    return
  }
  errorMessage.value = ''
  if (!form.username.trim() || !form.password) {
    errorMessage.value = '请输入账号和密码'
    return
  }
  try {
    await auth.login(form.username.trim(), form.password)
    entering.value = true
    const delay = prefersReducedMotion() ? 0 : 720
    window.setTimeout(() => {
      void router.replace({ name: 'today' })
    }, delay)
  } catch (error) {
    entering.value = false
    errorMessage.value = error instanceof ApiError ? error.message : '登录失败，请稍后重试'
  }
}
</script>

<template>
  <div class="login-page" :class="{ 'is-entering': entering }">
    <section class="login-visual">
      <video
        class="ambient-video"
        autoplay
        muted
        loop
        playsinline
        poster="/assets/brand-ambient-poster.jpg"
        aria-hidden="true"
      >
        <source src="/assets/brand-ambient.mp4" type="video/mp4" />
      </video>
      <div class="visual-overlay" aria-hidden="true"></div>
      <div class="visual-orbit" aria-hidden="true"><span></span><span></span><span></span></div>

      <div class="visual-content">
        <p class="visual-eyebrow">TEACHER WORKBENCH · 2026</p>
        <h1>把讲台之外的事，<br />安顿好。</h1>
        <p class="visual-sub">课表、备课、班级、成长与申报，收在一张安静的工作台上。</p>
        <div class="visual-points">
          <span><i></i>本地优先，数据留在自己电脑</span>
          <span><i></i>7 个一级工作台，不绕弯路</span>
          <span><i></i>健康与天气提醒，有分寸地出现</span>
        </div>
      </div>
    </section>

    <section class="login-panel">
      <div class="login-card">
        <p class="login-eyebrow">欢迎回来</p>
        <h2>登录教师工作台</h2>
        <p class="login-desc">使用本机账号进入工作台。首次使用请先按文档初始化数据库。</p>

        <form class="login-form" @submit.prevent="handleSubmit">
          <div class="field">
            <span>账号</span>
            <n-input
              v-model:value="form.username"
              size="large"
              placeholder="请输入账号"
              autocomplete="username"
              :disabled="auth.loading || entering"
            />
          </div>
          <div class="field">
            <span>密码</span>
            <n-input
              v-model:value="form.password"
              type="password"
              show-password-on="click"
              size="large"
              placeholder="请输入密码"
              autocomplete="current-password"
              :disabled="auth.loading || entering"
            />
          </div>

          <p v-if="errorMessage" class="login-error" role="alert">{{ errorMessage }}</p>

          <n-button
            attr-type="submit"
            type="primary"
            size="large"
            block
            :loading="auth.loading"
            :disabled="entering"
          >
            进入工作台
          </n-button>
        </form>

        <div class="login-foot">
          <span>本地单机版 v1.0</span>
          <span>数据只保存在此设备</span>
        </div>
      </div>
    </section>

    <div v-if="entering" class="enter-transition" aria-hidden="true"><span></span></div>
  </div>
</template>

<style scoped>
.login-page {
  display: grid;
  grid-template-columns: minmax(0, 1.12fr) minmax(430px, 0.88fr);
  min-height: 100vh;
  overflow: hidden;
  background: var(--color-paper);
}

.login-visual {
  position: relative;
  min-height: 100vh;
  overflow: hidden;
  background: #122b27 url('/assets/brand-ambient-poster.jpg') center / cover no-repeat;
}

.ambient-video {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
  filter: saturate(0.9) brightness(0.72);
  transform: scale(1.02);
}

.visual-overlay {
  position: absolute;
  inset: 0;
  background:
    linear-gradient(180deg, rgba(9, 25, 22, 0.34) 0%, rgba(9, 25, 22, 0.52) 46%, rgba(9, 25, 22, 0.88) 100%),
    radial-gradient(circle at 20% 18%, rgba(216, 178, 110, 0.28), transparent 42%);
}

.visual-content {
  position: relative;
  z-index: 2;
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
  min-height: 100vh;
  padding: clamp(32px, 6vw, 88px);
  color: #f4f7f3;
}

.visual-eyebrow {
  margin-bottom: 18px;
  color: #e7c98e;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.2em;
}

.visual-content h1 {
  font-family: var(--font-display);
  font-size: clamp(40px, 5.2vw, 72px);
  line-height: 1.14;
  letter-spacing: -0.04em;
  font-weight: 700;
  text-shadow: 0 4px 28px rgba(0, 0, 0, 0.28);
}

.visual-sub {
  max-width: 520px;
  margin-top: 20px;
  color: rgba(244, 247, 243, 0.82);
  font-size: 16px;
  line-height: 1.7;
}

.visual-points {
  display: flex;
  flex-wrap: wrap;
  gap: 10px 22px;
  margin-top: 34px;
  color: rgba(244, 247, 243, 0.72);
  font-size: 13.5px;
}

.visual-points span {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.visual-points i {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #e7c98e;
  box-shadow: 0 0 0 4px rgba(231, 201, 142, 0.12);
}

.visual-orbit {
  position: absolute;
  top: 10%;
  right: 8%;
  z-index: 1;
  width: 280px;
  height: 280px;
  opacity: 0.55;
  pointer-events: none;
}

.visual-orbit span {
  position: absolute;
  inset: 0;
  border: 1px solid rgba(231, 201, 142, 0.4);
  border-radius: 50%;
  animation: orbit 18s linear infinite;
}

.visual-orbit span:nth-child(2) {
  inset: 32px;
  border-color: rgba(255, 255, 255, 0.26);
  animation-duration: 24s;
  animation-direction: reverse;
}

.visual-orbit span:nth-child(3) {
  inset: 70px;
  border-color: rgba(255, 255, 255, 0.18);
  animation-duration: 30s;
}

.visual-orbit span::after {
  content: "";
  position: absolute;
  top: -4px;
  left: 50%;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #e7c98e;
  box-shadow: 0 0 18px rgba(231, 201, 142, 0.75);
}

@keyframes orbit {
  to {
    transform: rotate(360deg);
  }
}

.login-panel {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: clamp(24px, 4vw, 64px);
}

.login-card {
  width: min(440px, 100%);
  padding: clamp(28px, 3.6vw, 44px);
  border: 1px solid var(--color-line);
  border-radius: var(--radius-xl);
  background: rgba(255, 253, 248, 0.92);
  box-shadow: 0 28px 70px rgba(23, 34, 31, 0.1);
  backdrop-filter: blur(14px);
  transition:
    transform 0.45s var(--ease-out),
    opacity 0.35s var(--ease-out);
}

.login-eyebrow {
  color: var(--color-accent);
  font-size: var(--text-xs);
  font-weight: 700;
  letter-spacing: 0.16em;
}

.login-card h2 {
  margin-top: 10px;
  font-family: var(--font-display);
  font-size: 30px;
  line-height: 1.25;
  letter-spacing: -0.02em;
}

.login-desc {
  margin-top: 10px;
  color: var(--color-muted);
  font-size: var(--text-base);
}

.login-form {
  display: flex;
  flex-direction: column;
  gap: 16px;
  margin-top: 24px;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.field > span {
  color: var(--color-ink-2);
  font-size: 14px;
  font-weight: 600;
}

.field :deep(.n-input) {
  --n-border-radius: 12px;
  font-size: 15px;
}

.login-error {
  padding: 10px 12px;
  border: 1px solid #e5c4bd;
  border-radius: 10px;
  background: var(--color-danger-soft);
  color: #7f3a31;
  font-size: 14px;
  line-height: 1.5;
}

.login-foot {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  margin-top: 24px;
  padding-top: 16px;
  border-top: 1px solid var(--color-line-soft);
  color: var(--color-muted-2);
  font-size: 12.5px;
}

.login-page.is-entering .login-card {
  transform: translateY(-6px) scale(0.97);
  opacity: 0;
}

.enter-transition {
  position: fixed;
  inset: 0;
  z-index: 100;
  display: grid;
  place-items: center;
  background: radial-gradient(circle at 72% 54%, #235e53 0%, #14332d 48%, #0c211d 100%);
  clip-path: circle(0% at 72% 54%);
  animation: enter-circle 0.72s cubic-bezier(0.76, 0, 0.24, 1) both;
}

.enter-transition span {
  width: 64px;
  height: 64px;
  border: 2px solid rgba(231, 201, 142, 0.75);
  border-top-color: transparent;
  border-radius: 50%;
  animation: enter-spin 0.8s linear infinite;
}

@keyframes enter-circle {
  to {
    clip-path: circle(150% at 72% 54%);
  }
}

@keyframes enter-spin {
  to {
    transform: rotate(360deg);
  }
}

@media (max-width: 980px) {
  .login-page {
    grid-template-columns: 1fr;
  }
  .login-visual,
  .visual-content {
    min-height: 320px;
  }
  .visual-content {
    padding: 32px 28px;
  }
  .visual-content h1 {
    font-size: 38px;
  }
  .visual-points {
    display: none;
  }
  .visual-orbit {
    top: -30px;
    width: 180px;
    height: 180px;
  }
}

@media (max-width: 560px) {
  .login-visual,
  .visual-content {
    min-height: 240px;
  }
  .visual-content h1 {
    font-size: 30px;
  }
  .visual-sub {
    margin-top: 10px;
    font-size: 14px;
  }
  .login-panel {
    padding: 20px 16px 32px;
  }
  .login-card {
    padding: 24px 20px;
  }
  .login-foot {
    flex-direction: column;
    gap: 4px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .ambient-video,
  .visual-orbit {
    display: none;
  }
  .enter-transition,
  .enter-transition span {
    animation: none;
  }
}
</style>
