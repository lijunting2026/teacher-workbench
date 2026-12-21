import 'vue-router'

declare module 'vue-router' {
  interface RouteMeta {
    title?: string
    eyebrow?: string
    description?: string
    public?: boolean
  }
}

export {}
