import { createApp } from 'vue'
import { createRouter, createWebHashHistory, createWebHistory } from 'vue-router'
import '@fontsource-variable/manrope'
import App from './App.vue'
import CalendarPage from './features/calendar/CalendarPage.vue'
import './styles.css'

const router = createRouter({
  history: __MOBILE__ ? createWebHashHistory() : createWebHistory(),
  routes: [
    { path: '/', name: 'calendar', component: CalendarPage },
    { path: '/admin', name: 'admin', component: CalendarPage },
    { path: '/journal/:id?', name: 'journal', component: () => import('./features/journal/JournalPage.vue') },
    { path: '/users', name: 'users', component: () => import('./features/users/UsersPage.vue') },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
})

createApp(App).use(router).mount('#app')
