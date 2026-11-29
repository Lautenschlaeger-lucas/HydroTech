<template>
  <div class="mon">
    <!-- Alerta ativo: sempre no topo, com atalho direto para a rota -->
    <router-link v-if="alerta" :to="alerta.link" class="mon-alert" role="alert">
      <RiskIcon nivel="alto" :size="22" />
      <span class="mon-alert-txt">
        <strong>{{ alerta.titulo }}</strong>
        <span v-if="alerta.texto">{{ alerta.texto }}</span>
      </span>
      <span class="mon-alert-cta">{{ alerta.cta }} →</span>
    </router-link>

    <div class="mon-wrap">
      <div class="mon-head">
        <h1>Rios monitorados</h1>
        <div v-if="!isDefesaCivil" class="tabs" role="tablist" aria-label="Como mostrar os rios">
          <button type="button" role="tab" :aria-selected="modo === 'todos'" :class="{ on: modo === 'todos' }" @click="mudarModo('todos')">Todos os rios</button>
          <button type="button" role="tab" :aria-selected="modo === 'favoritos'" :class="{ on: modo === 'favoritos' }" @click="mudarModo('favoritos')">
            <svg width="16" height="16" viewBox="0 0 24 24" :fill="modo === 'favoritos' ? 'currentColor' : 'none'" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2" /></svg>
            Favoritos<span v-if="isLoggedIn && favoritos.length" class="tab-count">{{ favoritos.length }}</span>
          </button>
        </div>
      </div>

      <div v-if="carregando" class="mine-card mine-card--loading" aria-busy="true" aria-live="polite">
        <span class="spinner" aria-hidden="true"></span>
        <template v-if="demorando">
          <p class="mine-empty-title">Conectando ao servidor…</p>
          <p>Na primeira visita isso pode levar até 1 minuto. Já estamos tentando de novo, não precisa recarregar.</p>
        </template>
        <p v-else>Carregando rios…</p>
      </div>

      <div v-else-if="erro" class="mine-card mine-card--empty">
        <p>{{ erro }}</p>
        <button class="btn btn--primary" type="button" @click="recarregar">Tentar de novo</button>
      </div>

      <!-- ═══ FAVORITOS ═══ -->
      <template v-else-if="modo === 'favoritos'">
        <div v-if="!isLoggedIn" class="mine-card">
          <ContaNecessaria titulo="Entre na sua conta para ver seus rios favoritos" />
        </div>

        <div v-else-if="!favoritos.length" class="mine-card mine-card--empty">
          <svg width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2" /></svg>
          <p class="mine-empty-title">Você ainda não tem favoritos</p>
          <p>Em "Todos os rios", abra um ponto e toque em <b>Favoritar</b>. Ele vai aparecer aqui.</p>
          <button class="btn btn--primary" type="button" @click="mudarModo('todos')">Ver todos os rios</button>
        </div>

        <section v-else class="mine" aria-label="Seus rios favoritos">
          <article v-for="p in favoritos" :key="p.id" class="mine-card" :class="'mine-card--' + statusDe(p).nivel" :id="'ponto-' + p.id">
            <div class="mine-status">
              <span class="mine-status-icon"><RiskIcon :nivel="statusDe(p).nivel" :size="30" /></span>
              <div>
                <p class="mine-status-title">{{ statusDe(p).titulo }}</p>
                <p class="mine-status-text">{{ statusDe(p).frase }}</p>
              </div>
            </div>

            <div class="mine-place">
              <h3>{{ p.descricao }}</h3>
              <p>{{ p.rioNome }} · {{ p.cidade }}/{{ p.estado }}</p>
            </div>

            <RiverChart :ponto="p" :altura="180" sem-risco />

            <router-link :to="rotaPara(p)" class="btn btn--lg btn--block" :class="statusDe(p).nivel === 'baixo' ? 'btn--primary' : 'btn--danger'">
              <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="6" cy="19" r="2.5" /><circle cx="18" cy="5" r="2.5" /><path d="M8.5 19H15a3.5 3.5 0 0 0 0-7H9a3.5 3.5 0 0 1 0-7h6.5" /></svg>
              Ver rota de fuga
            </router-link>

            <div class="mine-actions">
              <PontoAcoes :ponto="p" />
              <button class="btn btn--ghost btn--sm" type="button" :aria-expanded="geminiAberto === p.id" @click="alternarGemini(p.id)">Sobre o rio</button>
            </div>
            <GeminiPainel v-if="geminiAberto === p.id" :rio-id="p.rioId" />
          </article>
        </section>
      </template>

      <!-- ═══ TODOS OS RIOS ═══ -->
      <section v-else class="all" aria-labelledby="all-title">
        <div class="all-head">
          <h2 id="all-title">Todos os rios <span class="all-count">{{ grupos.length }}</span></h2>
          <select v-if="cidades.length > 1" v-model="filtroCidade" class="all-filter" aria-label="Filtrar por cidade">
            <option value="">Todas as cidades</option>
            <option v-for="c in cidades" :key="c" :value="c">{{ c }}</option>
          </select>
        </div>

        <p v-if="!grupos.length" class="mine-card mine-card--empty">Nenhum rio cadastrado ainda.</p>

        <ul class="rivers">
          <li v-for="g in grupos" :key="g.rio.id" class="river" :class="'river--' + g.pior.nivel">
            <div class="river-head">
              <span class="river-icon" :class="'tone--' + g.pior.nivel">
                <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><path d="M2 12c.6.5 1.2 1 2.5 1 2.5 0 2.5-2 5-2 2.6 0 2.4 2 5 2 2.5 0 2.5-2 5-2 1.3 0 1.9.5 2.5 1" /><path d="M2 18c.6.5 1.2 1 2.5 1 2.5 0 2.5-2 5-2 2.6 0 2.4 2 5 2 2.5 0 2.5-2 5-2 1.3 0 1.9.5 2.5 1" /></svg>
              </span>
              <div class="river-info">
                <h3>{{ g.rio.nome }}</h3>
                <small>{{ g.rio.cidade }}/{{ g.rio.estado }}</small>
              </div>
              <RiskPill v-if="g.pontos.length" :risco="g.pior" />
            </div>

            <p v-if="!g.pontos.length" class="river-empty">Nenhum ponto de monitoramento cadastrado neste rio.</p>
            <ul v-else class="all-list">
              <li v-for="p in g.pontos" :key="p.id" class="row" :class="{ 'row--open': aberto === p.id }" :id="'ponto-' + p.id">
                <button class="row-btn" type="button" :aria-expanded="aberto === p.id" @click="aberto = aberto === p.id ? null : p.id">
                  <span class="row-icon" :class="'tone--' + statusDe(p).nivel"><RiskIcon :nivel="statusDe(p).nivel" :size="22" /></span>
                  <span class="row-info">
                    <strong>{{ p.descricao }}</strong>
                    <small v-if="isLoggedIn && !isDefesaCivil && favs.has(p.id)" class="row-fav">★ Favorito</small>
                  </span>
                  <span class="row-level">
                    <b :class="'tone--' + statusDe(p).nivel">{{ statusDe(p).rotulo }}</b>
                    <small>{{ formatarNivel(nivelAtual(p)) }}</small>
                  </span>
                  <svg class="row-chev" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><path d="m6 9 6 6 6-6" /></svg>
                </button>
                <div v-if="aberto === p.id" class="row-body">
                  <RiverChart :ponto="p" :altura="170" compacto />
                  <div class="row-actions">
                    <router-link :to="rotaPara(p)" class="btn btn--primary btn--sm">Rota de fuga</router-link>
                    <PontoAcoes :ponto="p" />
                    <button class="btn btn--ghost btn--sm" type="button" :aria-expanded="geminiAberto === p.id" @click="alternarGemini(p.id)">Sobre o rio</button>
                  </div>
                  <GeminiPainel v-if="geminiAberto === p.id" :rio-id="p.rioId" />
                </div>
              </li>
            </ul>
          </li>
        </ul>
      </section>

      <p class="mon-note">Protótipo acadêmico · níveis e alertas desta página são simulados · atualiza a cada 5 s{{ horaAtualizacao ? ` · ${horaAtualizacao}` : '' }}</p>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import RiverChart from '@/components/RiverChart.vue'
import RiskIcon from '@/components/RiskIcon.vue'
import RiskPill from '@/components/RiskPill.vue'
import PontoAcoes from '@/components/PontoAcoes.vue'
import GeminiPainel from '@/components/GeminiPainel.vue'
import ContaNecessaria from '@/components/ContaNecessaria.vue'
import { useNiveis, formatarNivel, RISCO } from '@/composables/useNiveis'
import { useFavoritos } from '@/composables/useFavoritos'
import { useAlertaEnchente } from '@/composables/useAlertaEnchente'

const route = useRoute()
const router = useRouter()
const {
  rios, pontos, carregando, erro, demorando, carregar, statusDe, nivelAtual, ultimaAtualizacao,
} = useNiveis()
const { favs, isLoggedIn, isDefesaCivil, sincronizar } = useFavoritos()

const aberto = ref(null)
const filtroCidade = ref('')
const geminiAberto = ref(null)
// Favoritos é só para usuários comuns; a Defesa Civil vê sempre todos os rios
const modo = ref(route.query.favoritos === '1' && !isDefesaCivil.value ? 'favoritos' : 'todos')

function mudarModo(novo) {
  modo.value = novo
  geminiAberto.value = null
  router.replace({ query: { ...route.query, favoritos: novo === 'favoritos' ? '1' : undefined } })
}

const ORDEM = { alto: 0, medio: 1, baixo: 2 }

/** Pontos favoritados pela conta, do mais grave para o mais tranquilo. */
const favoritos = computed(() => {
  void ultimaAtualizacao.value
  if (!isLoggedIn.value) return []
  return pontos.value
    .filter(p => favs.value.has(p.id))
    .sort((a, b) => ORDEM[statusDe(a).nivel] - ORDEM[statusDe(b).nivel] || a.descricao.localeCompare(b.descricao, 'pt-BR'))
})

/** Faixa vermelha no topo: favoritos em perigo (usuário logado) ou quantidade de rios em risco (visitante). */
const { alerta } = useAlertaEnchente()

const cidades = computed(() => [...new Set(rios.value.map(r => r.cidade))].filter(Boolean).sort())

/** Todos os rios cadastrados (mesmo sem pontos), cada um com seus pontos e o pior status. */
const grupos = computed(() => {
  void ultimaAtualizacao.value
  return rios.value
    .filter(r => !filtroCidade.value || r.cidade === filtroCidade.value)
    .map(rio => {
      const lista = pontos.value.filter(p => p.rioId === rio.id)
        .sort((a, b) => ORDEM[statusDe(a).nivel] - ORDEM[statusDe(b).nivel])
      const pior = lista.reduce((acc, p) => ORDEM[statusDe(p).nivel] < ORDEM[acc.nivel] ? statusDe(p) : acc, RISCO.baixo)
      return { rio, pontos: lista, pior }
    })
    .sort((a, b) => (ORDEM[a.pior.nivel] - ORDEM[b.pior.nivel]) || (b.pontos.length > 0) - (a.pontos.length > 0) || a.rio.nome.localeCompare(b.rio.nome, 'pt-BR'))
})

const horaAtualizacao = computed(() => ultimaAtualizacao.value
  ? new Date(ultimaAtualizacao.value).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit', second: '2-digit' })
  : '')

const rotaPara = p => ({ path: '/rota-de-fuga', query: { ponto: p.id } })

function alternarGemini(id) {
  geminiAberto.value = geminiAberto.value === id ? null : id
}

function recarregar() { carregar() }

onMounted(async () => {
  await carregar()
  sincronizar()
  if (route.query.ponto) {
    aberto.value = Number(route.query.ponto)
    await nextTick()
    document.getElementById(`ponto-${route.query.ponto}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  }
})
</script>

<style scoped>
.mon { min-height: 100%; background: var(--bg-primary); }
.mon-wrap { max-width: 760px; margin: 0 auto; padding: 20px 16px 40px; display: flex; flex-direction: column; gap: 28px; }

/* Alerta */
.mon-alert {
  position: sticky; top: var(--landing-header-h); z-index: 20;
  display: flex; align-items: center; gap: 12px;
  padding: 12px 16px; background: var(--emergency); color: #fff; text-decoration: none;
  animation: alertIn .3s ease-out;
}
.mon-alert-txt { display: flex; flex-direction: column; flex: 1; min-width: 0; line-height: 1.3; }
.mon-alert-txt strong { font-size: var(--fs-md); }
.mon-alert-txt span { font-size: var(--fs-sm); opacity: .92; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.mon-alert-cta { font-weight: 800; white-space: nowrap; padding: 8px 12px; border-radius: var(--radius-md); background: rgba(255,255,255,.18); }
@keyframes alertIn { from { transform: translateY(-100%); } to { transform: none; } }

/* Cabeçalho + abas */
.mon-head { display: flex; align-items: center; justify-content: space-between; gap: 12px 16px; flex-wrap: wrap; }
.mon-head h1 { font-size: var(--fs-xl); }
.tabs { display: inline-flex; padding: 4px; gap: 4px; border-radius: var(--radius-lg); background: var(--bg-card); border: 1px solid var(--border); }
.tabs button { min-height: 42px; padding: 0 16px; border-radius: var(--radius-md); background: transparent; color: var(--text-secondary); font-size: var(--fs-sm); }
.tabs button:hover:not(:disabled) { transform: none; color: var(--text-primary); }
.tabs button.on { background: var(--accent-solid); color: var(--on-accent); }
.tabs button { display: inline-flex; align-items: center; justify-content: center; gap: 6px; }
.tab-count { min-width: 20px; height: 20px; padding: 0 6px; border-radius: var(--radius-full); background: rgba(255,255,255,.22); font-size: var(--fs-xs); font-weight: 800; display: inline-grid; place-items: center; }
.tabs button:not(.on) .tab-count { background: var(--accent-soft); color: var(--accent); }
.row-fav { color: var(--risk-medium-text); font-weight: 700; }
@media (max-width: 520px) { .tabs { width: 100%; } .tabs button { flex: 1; } }

/* Rios */
.all-count { font-size: var(--fs-sm); font-weight: 700; color: var(--text-muted); margin-left: 4px; }
.rivers { list-style: none; display: flex; flex-direction: column; gap: 14px; }
.river { border: 1px solid var(--border); border-radius: var(--radius-xl); background: var(--bg-secondary); padding: 14px; display: flex; flex-direction: column; gap: 10px; }
.river--alto { border-color: var(--risk-high); }
.river--medio { border-color: var(--risk-medium-solid); }
.river-head { display: flex; align-items: center; gap: 12px; }
.river-icon { width: 44px; height: 44px; flex-shrink: 0; border-radius: var(--radius-lg); display: grid; place-items: center; background: var(--bg-card); }
.river-info { flex: 1; min-width: 0; }
.river-info h3 { font-size: var(--fs-lg); line-height: 1.25; }
.river-info small { font-size: var(--fs-sm); color: var(--text-muted); }
.river-empty { font-size: var(--fs-sm); color: var(--text-muted); padding: 4px 2px; }

/* Seu rio */
.mine { display: flex; flex-direction: column; gap: 12px; }
.mine-head { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.mine-head h2 { font-size: var(--fs-lg); }
.mine-where { display: inline-flex; align-items: center; gap: 6px; font-size: var(--fs-sm); color: var(--text-secondary); }
.mine-card {
  display: flex; flex-direction: column; gap: 18px;
  padding: 20px; border-radius: var(--radius-2xl);
  background: var(--bg-card); border: 1px solid var(--border);
}
.mine-card--alto  { border-color: var(--risk-high); box-shadow: 0 0 0 3px var(--risk-high-bg); }
.mine-card--medio { border-color: var(--risk-medium-solid); }
.mine-card--loading, .mine-card--empty { align-items: center; text-align: center; color: var(--text-secondary); padding: 32px 20px; gap: 12px; }
.mine-empty-title { font-size: var(--fs-lg); font-weight: 800; color: var(--text-primary); }
.mine-hint { font-size: var(--fs-sm); color: var(--risk-medium-text); }

.mine-status { display: flex; align-items: center; gap: 14px; padding: 14px; border-radius: var(--radius-xl); }
.mine-card--baixo .mine-status { background: var(--risk-low-bg); color: var(--risk-low-text); }
.mine-card--medio .mine-status { background: var(--risk-medium-bg); color: var(--risk-medium-text); }
.mine-card--alto  .mine-status { background: var(--risk-high-bg); color: var(--risk-high-text); }
.mine-status-icon { width: 54px; height: 54px; flex-shrink: 0; border-radius: 50%; display: grid; place-items: center; background: var(--bg-card); }
.mine-card--alto .mine-status-icon { animation: pulseRing 1.6s ease-out infinite; }
.mine-status-title { font-size: var(--fs-lg); font-weight: 800; line-height: 1.2; }
.mine-status-tag { font-size: var(--fs-xs); font-weight: 700; text-transform: uppercase; letter-spacing: .05em; opacity: .8; white-space: nowrap; }
.mine-status-text { font-size: var(--fs-md); color: var(--text-primary); opacity: .9; line-height: 1.4; }
@keyframes pulseRing { 0% { box-shadow: 0 0 0 0 var(--risk-high-bg); } 100% { box-shadow: 0 0 0 14px transparent; } }

.mine-place h3 { font-size: var(--fs-lg); }
.mine-place p { font-size: var(--fs-sm); color: var(--text-secondary); }
.mine-actions { display: flex; flex-wrap: wrap; gap: 8px; }

/* Lista */
.all { display: flex; flex-direction: column; gap: 12px; }
.all-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.all-head h2 { font-size: var(--fs-lg); }
.all-filter { width: auto; min-height: 40px; font-size: var(--fs-sm); }
.all-list { list-style: none; display: flex; flex-direction: column; gap: 8px; }
.row { border: 1px solid var(--border); border-radius: var(--radius-xl); background: var(--bg-card); overflow: hidden; }
.row--open { border-color: var(--border-accent); }
.row-btn {
  width: 100%; min-height: 68px; padding: 12px 14px; border-radius: 0;
  display: flex; align-items: center; gap: 12px; text-align: left;
  background: transparent; color: var(--text-primary); font-weight: 400;
}
.row-btn:hover:not(:disabled) { transform: none; background: var(--bg-card-hover); }
.row-icon { flex-shrink: 0; }
.row-info { display: flex; flex-direction: column; flex: 1; min-width: 0; gap: 2px; }
.row-info strong { font-size: var(--fs-md); font-weight: 700; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.row-info small { font-size: var(--fs-xs); color: var(--text-muted); }
.row-level { display: flex; flex-direction: column; align-items: flex-end; gap: 2px; font-variant-numeric: tabular-nums; }
.row-level b { font-size: var(--fs-md); }
.row-level small { font-size: var(--fs-xs); color: var(--text-muted); }
.row-chev { color: var(--text-muted); transition: transform var(--transition-fast); flex-shrink: 0; }
.row--open .row-chev { transform: rotate(180deg); }
.row-body { padding: 4px 14px 16px; display: flex; flex-direction: column; gap: 14px; border-top: 1px solid var(--border-light); padding-top: 14px; }
.row-actions { display: flex; flex-wrap: wrap; gap: 8px; }

.tone--baixo { color: var(--risk-low-text); }
.tone--medio { color: var(--risk-medium-text); }
.tone--alto  { color: var(--risk-high-text); }

.mon-note { font-size: var(--fs-xs); color: var(--text-muted); text-align: center; }

.spinner { width: 28px; height: 28px; border: 3px solid var(--border-accent); border-top-color: var(--accent); border-radius: 50%; animation: spin .8s linear infinite; }

@media (min-width: 900px) {
  .mon-wrap { padding-top: 32px; }
}
@media (prefers-reduced-motion: reduce) {
  .mon-alert, .mine-card--alto .mine-status-icon, .spinner { animation: none; }
}
</style>
