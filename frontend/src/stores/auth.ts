import { computed, ref } from 'vue'
import { defineStore } from 'pinia'

import {
  changePasswordRequest,
  fetchMe,
  loginRequest,
  logoutRequest,
  type AuthUser,
} from '../api/auth'

export const useAuthStore = defineStore('auth', () => {
  const user = ref<AuthUser | null>(null)
  const initialized = ref(false)
  const loading = ref(false)
  let pendingCheck: Promise<void> | null = null

  const isAuthenticated = computed(() => user.value !== null)

  async function ensureSession(): Promise<void> {
    if (initialized.value) {
      return
    }
    if (pendingCheck) {
      return pendingCheck
    }
    pendingCheck = (async () => {
      try {
        user.value = await fetchMe()
      } catch {
        user.value = null
      } finally {
        initialized.value = true
        pendingCheck = null
      }
    })()
    return pendingCheck
  }

  async function login(username: string, password: string): Promise<void> {
    loading.value = true
    try {
      user.value = await loginRequest(username, password)
      initialized.value = true
    } finally {
      loading.value = false
    }
  }

  async function logout(): Promise<void> {
    try {
      await logoutRequest()
    } finally {
      user.value = null
      initialized.value = true
    }
  }

  async function changePassword(currentPassword: string, newPassword: string): Promise<string> {
    const result = await changePasswordRequest(currentPassword, newPassword)
    return result.message
  }

  return {
    user,
    initialized,
    loading,
    isAuthenticated,
    ensureSession,
    login,
    logout,
    changePassword,
  }
})
