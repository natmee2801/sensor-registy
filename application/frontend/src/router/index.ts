import { createRouter, createWebHistory } from 'vue-router'
import DevicesView from '@/views/DevicesView.vue'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/',
      name: 'devices',
      component: DevicesView,
    },
    {
      path: '/devices/:id',
      name: 'device-detail',
      component: () => import('@/views/DeviceDetailView.vue'),
      props: true,
    },
    // dev-only scene mockup with fake devices; not part of production builds
    ...(import.meta.env.DEV
      ? [{ path: '/__lab', name: 'scene-lab', component: () => import('@/views/SceneLab.vue') }]
      : []),
    {
      path: '/:pathMatch(.*)*',
      redirect: { name: 'devices' },
    },
  ],
})

export default router
