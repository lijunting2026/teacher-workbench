import { apiRequest } from './client'

export interface AuthUser {
  id: string
  username: string
  display_name: string
  role: string
  created_at: string
}

export function loginRequest(username: string, password: string): Promise<AuthUser> {
  return apiRequest<AuthUser>('/auth/login', {
    method: 'POST',
    body: JSON.stringify({ username, password }),
  })
}

export function fetchMe(): Promise<AuthUser> {
  return apiRequest<AuthUser>('/auth/me')
}

export function logoutRequest(): Promise<void> {
  return apiRequest<void>('/auth/logout', { method: 'POST' })
}

export function changePasswordRequest(
  currentPassword: string,
  newPassword: string,
): Promise<{ message: string }> {
  return apiRequest<{ message: string }>('/auth/change-password', {
    method: 'POST',
    body: JSON.stringify({
      current_password: currentPassword,
      new_password: newPassword,
    }),
  })
}
