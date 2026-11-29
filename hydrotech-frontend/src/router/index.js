import { createRouter, createWebHistory } from 'vue-router'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
    routes: [
    {
    path: '/registro',
    name: 'registro',
      meta: { titulo: 'Criar conta' },
    component: () => import('@/views/RegistroView.vue')
    },
    {
      path: '/',
      name: 'home',
      meta: { titulo: '' },
      component: () => import('@/views/LandingPage.vue')
    },
    {
      path: '/minha-conta',
      name: 'minha-conta',
      meta: { titulo: 'Minha conta' },
      component: () => import('@/views/MinhaContaView.vue')
    },
    {
      path: '/dashboard',
      name: 'dashboard',
      meta: { titulo: 'Centro de Controle' },
      component: () => import('@/views/DashboardView.vue')
    },
    {
      path: '/rios',
      name: 'rios',
      meta: { titulo: 'Gestão de Rios' },
      component: () => import('@/views/RiosView.vue')
    },
    {
      path: '/pontos-seguranca',
      name: 'pontos-seguranca',
      meta: { titulo: 'Pontos de Segurança' },
      component: () => import('@/views/PontosSegurancaView.vue')
    },
    {
      path: '/usuarios',
      name: 'usuarios',
      meta: { titulo: 'Usuários' },
      component: () => import('@/views/UsuariosView.vue')
    },
    {
      path: '/login',
      name: 'login',
      meta: { titulo: 'Entrar' },
      component: () => import('@/views/LoginView.vue')
    },
    {
      path: '/monitoramento',
      name: 'monitoramento',
      meta: { titulo: 'Rios monitorados' },
      component: () => import('@/views/MonitoramentoView.vue')
    },
    {
      // Fora de qualquer menu: controle da simulação para a apresentação
      path: '/simulador',
      name: 'simulador',
      meta: { titulo: 'Simulador' },
      component: () => import('@/views/SimuladorView.vue')
    },
    {
      path: '/rota-de-fuga',
      name: 'rota-de-fuga',
      meta: { titulo: 'Rota de fuga' },
      component: () => import('@/views/RotaFugaView.vue')
    },
    {
      // Qualquer endereço que não existe
      path: '/:pathMatch(.*)*',
      name: 'nao-encontrado',
      meta: { titulo: 'Página não encontrada' },
      component: () => import('@/views/NaoEncontradoView.vue')
    }
  ]
})

router.beforeEach((to, from, next) => {
  const isAuthenticated = localStorage.getItem('user_token')

  // Pages that require authentication
  const privatePages = ['/dashboard', '/rios', '/pontos-seguranca', '/usuarios', '/minha-conta']
  const authRequired = privatePages.includes(to.path)

  // Admin pages — only for defesa civil
  const adminPages = ['/dashboard', '/rios', '/pontos-seguranca', '/usuarios']
  const isAdminPage = adminPages.includes(to.path)

  if (authRequired && !isAuthenticated) {
    next('/login')
  } 
  else if (to.path === '/login' && isAuthenticated) {
    next('/')
  }
  else if (isAdminPage && isAuthenticated) {
    // Check if user is defesa civil
    try {
      const userData = JSON.parse(localStorage.getItem('user_data') || '{}')
      if (!userData.is_defesa_civil) {
        next('/minha-conta')
        return
      }
    } catch (e) {
      next('/minha-conta')
      return
    }
    next()
  }
  else {
    next()
  }
})


// Título da aba do navegador por página (ajuda quem usa leitor de tela ou várias abas)
router.afterEach(to => {
  const titulo = to.meta?.titulo
  document.title = titulo ? `${titulo} · HydroTech` : 'HydroTech — Monitoramento de Riscos de Enchentes'
})

export default router
