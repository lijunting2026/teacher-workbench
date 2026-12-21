import { createRouter, createWebHistory } from 'vue-router'

import WorkbenchLayout from '../layouts/WorkbenchLayout.vue'
import ApplicationView from '../views/ApplicationView.vue'
import ClassView from '../views/ClassView.vue'
import GrowthView from '../views/GrowthView.vue'
import KnowledgeView from '../views/KnowledgeView.vue'
import LoginView from '../views/LoginView.vue'
import SettingsView from '../views/SettingsView.vue'
import TeachingView from '../views/TeachingView.vue'
import TodayView from '../views/TodayView.vue'
import { useAuthStore } from '../stores/auth'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/login',
      name: 'login',
      component: LoginView,
      meta: { public: true, title: '登录' },
    },
    {
      path: '/',
      component: WorkbenchLayout,
      redirect: '/today',
      children: [
        {
          path: 'today',
          name: 'today',
          component: TodayView,
          meta: {
            title: '今日',
            eyebrow: 'TODAY',
            description: '今天先做什么、还有什么没做完，都在这里。',
          },
        },
        {
          path: 'teaching',
          name: 'teaching',
          component: TeachingView,
          meta: {
            title: '教学',
            eyebrow: 'TEACHING',
            description: '课表、备课、作业、考试与教学资源。',
          },
        },
        {
          path: 'class',
          name: 'class',
          component: ClassView,
          meta: {
            title: '班级',
            eyebrow: 'CLASS',
            description: '名册、座位表、学生时间轴、班级周报与家校沟通。',
          },
        },
        {
          path: 'growth',
          name: 'growth',
          component: GrowthView,
          meta: {
            title: '成长',
            eyebrow: 'GROWTH',
            description: '成长档案、教育活动、总结与课后复盘。',
          },
        },
        {
          path: 'application',
          name: 'application',
          component: ApplicationView,
          meta: {
            title: '申报',
            eyebrow: 'APPLICATION',
            description: '职称、评优与推荐材料的通用整理骨架。',
          },
        },
        {
          path: 'knowledge',
          name: 'knowledge',
          component: KnowledgeView,
          meta: {
            title: '知识库',
            eyebrow: 'KNOWLEDGE',
            description: '本地资料、模板、收藏与检索。',
          },
        },
        {
          path: 'settings',
          name: 'settings',
          component: SettingsView,
          meta: {
            title: '设置',
            eyebrow: 'SETTINGS',
            description: '账号安全、导入备份、提醒偏好与隐私设置。',
          },
        },
      ],
    },
    {
      path: '/:pathMatch(.*)*',
      redirect: '/today',
    },
  ],
  scrollBehavior: () => ({ top: 0 }),
})

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  await auth.ensureSession()
  if (!to.meta.public && !auth.isAuthenticated) {
    return { name: 'login' }
  }
  if (to.name === 'login' && auth.isAuthenticated) {
    return { name: 'today' }
  }
  return true
})

export default router
