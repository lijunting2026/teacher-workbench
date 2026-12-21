const API_BASE = (import.meta.env.VITE_API_BASE as string | undefined)?.replace(/\/$/, '') ?? '/api/v1'

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

export async function apiRequest<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers)
  const isRawBody =
    typeof FormData !== 'undefined' &&
    (options.body instanceof FormData ||
      options.body instanceof Blob ||
      options.body instanceof ArrayBuffer ||
      options.body instanceof URLSearchParams)
  if (options.body !== undefined && !isRawBody && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }

  let response: Response
  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers,
      credentials: 'include',
    })
  } catch {
    throw new ApiError(0, '无法连接后端服务，请确认后端已启动')
  }

  if (!response.ok) {
    let message = `请求失败（${response.status}）`
    try {
      const data = (await response.json()) as { detail?: unknown }
      if (typeof data.detail === 'string') {
        message = data.detail
      } else if (Array.isArray(data.detail) && data.detail.length > 0) {
        const first = data.detail[0] as { msg?: string }
        if (first?.msg) {
          message = first.msg
        }
      }
    } catch {
      // 响应不是 JSON 时保留默认提示
    }
    throw new ApiError(response.status, message)
  }

  if (response.status === 204) {
    return undefined as T
  }
  return (await response.json()) as T
}

export async function apiDownload(path: string): Promise<{ blob: Blob; filename: string }> {
  let response: Response
  try {
    response = await fetch(`${API_BASE}${path}`, { credentials: 'include' })
  } catch {
    throw new ApiError(0, '无法连接后端服务，请确认后端已启动')
  }
  if (!response.ok) {
    let message = `请求失败（${response.status}）`
    try {
      const data = (await response.json()) as { detail?: unknown }
      if (typeof data.detail === 'string') {
        message = data.detail
      }
    } catch {
      // 保留默认提示
    }
    throw new ApiError(response.status, message)
  }
  const disposition = response.headers.get('Content-Disposition') ?? ''
  let filename = 'download'
  const utf8Match = disposition.match(/filename\*=UTF-8''([^;]+)/i)
  if (utf8Match?.[1]) {
    try {
      filename = decodeURIComponent(utf8Match[1])
    } catch {
      filename = utf8Match[1]
    }
  } else {
    const plain = disposition.match(/filename="?([^";]+)"?/i)
    if (plain?.[1]) {
      filename = plain[1]
    }
  }
  return { blob: await response.blob(), filename }
}

export async function downloadFromApi(path: string, fallbackName: string): Promise<string> {
  const { blob, filename } = await apiDownload(path)
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename || fallbackName
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
  return link.download
}
