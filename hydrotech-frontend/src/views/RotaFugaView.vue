<template>
  <div class="escape" :class="{ 'escape--nav': navegando }">
    <h1 class="sr-only">Rota de fuga</h1>
    <div ref="mapElement" class="escape-map" :class="{ 'escape-map--picking': escolhendo }" aria-label="Mapa com áreas de risco e rota de fuga"></div>

    <router-link v-if="!navegando" to="/monitoramento" class="escape-back" aria-label="Voltar para os rios">
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m15 18-6-6 6-6" /></svg>
      Rios
    </router-link>

    <div v-if="escolhendo" class="escape-hint" role="status">Toque no mapa onde você está</div>
    <div v-if="reportando" class="escape-hint escape-hint--bloqueio" role="status">Toque na rua bloqueada</div>

    <button v-if="!navegando" class="report-btn" :class="{ 'report-btn--on': reportando || novoBloqueio || pedirConta }" type="button" @click="alternarReporte">
      <BloqueioIcone :size="18" />
      <span>{{ reportando || novoBloqueio || pedirConta ? 'Cancelar' : 'Reportar bloqueio' }}</span>
    </button>

    <!-- ═══ Modo navegação ("Ir agora") ═══ -->
    <template v-if="navegando">
      <section ref="navTopEl" class="nav-top" :class="{ 'nav-top--ok': chegou }" aria-live="assertive">
        <template v-if="chegou">
          <span class="nav-step">Você chegou</span>
          <strong class="nav-instr">{{ destinoSeguranca ? destinoSeguranca.nome : 'Você está em um local mais alto' }}</strong>
          <p class="nav-next">{{ destinoSeguranca?.instrucoes || 'Fique aqui e aguarde as orientações da Defesa Civil (199).' }}</p>
        </template>
        <template v-else>
          <div class="nav-row">
            <span class="nav-step">Passo {{ passoAtual + 1 }} de {{ passos.length }}</span>
            <span v-if="passo.distancia_m" class="nav-dist">{{ formatarDistancia(passo.distancia_m) }}</span>
          </div>
          <strong class="nav-instr">{{ passo.instrucao }}</strong>
          <p v-if="proximoPasso" class="nav-next">Depois: {{ proximoPasso.instrucao }}</p>
        </template>
      </section>

      <section ref="navBottomEl" class="nav-bottom">
        <div class="nav-info">
          <p v-if="!chegou" class="nav-remain">
            Faltam <b>{{ formatarDistancia(restanteM) }}</b> · <b>{{ formatarDuracao(restanteS) }}</b>
          </p>
          <p v-else class="nav-remain">Chegada ao destino</p>
          <small v-if="!chegou" class="nav-hint">{{ seguindoGps ? 'Seguindo seu GPS' : 'Simulação automática' }}</small>
        </div>
        <button v-if="simulando && !chegou" class="nav-icon" type="button" :aria-label="pausado ? 'Continuar' : 'Pausar'" :title="pausado ? 'Continuar' : 'Pausar'" @click="pausado = !pausado">
          <svg v-if="pausado" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M7 4v16l13-8z" /></svg>
          <svg v-else width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><rect x="6" y="4" width="4" height="16" rx="1" /><rect x="14" y="4" width="4" height="16" rx="1" /></svg>
        </button>
        <button class="btn btn--ghost btn--sm nav-end" type="button" @click="encerrarNavegacao">{{ chegou ? 'Fechar' : 'Encerrar' }}</button>
      </section>
    </template>

    <!-- Cartão único (vira “gaveta” no celular) -->
    <section v-show="!navegando" ref="sheetEl" class="sheet" :class="{ 'sheet--danger': !pontoAberto && resultado?.rota?.zonas_cruzadas?.length, 'sheet--ponto': pontoAberto || bloqueioAberto || novoBloqueio || pedirConta || segurancaAberta }" aria-live="polite">
      <!-- Reportar bloqueio de rua -->
      <BloqueioReporte v-if="novoBloqueio" :local="novoBloqueio" @cancelar="cancelarReporte" @enviado="aoEnviarReporte" />

      <!-- Visitante tentou reportar: precisa de conta -->
      <ContaNecessaria v-else-if="pedirConta" fechavel titulo="Entre na sua conta para reportar bloqueios" @fechar="pedirConta = false" />

      <!-- Ponto de segurança tocado no mapa -->
      <template v-else-if="segurancaAberta">
        <div class="ponto-head">
          <span class="ponto-flag seg-flag" aria-hidden="true"><SegurancaIcone :size="20" /></span>
          <div class="ponto-title">
            <small>Ponto de segurança</small>
            <strong>{{ segurancaAberta.nome }}</strong>
            <span>{{ segurancaAberta.tipo_rotulo }}<template v-if="segurancaAberta.capacidade"> · cabem {{ segurancaAberta.capacidade }} pessoas</template></span>
          </div>
          <button class="ponto-close" type="button" aria-label="Fechar" @click="segurancaAbertaId = null">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><path d="M18 6 6 18M6 6l12 12" /></svg>
          </button>
        </div>
        <p v-if="segurancaAberta.endereco" class="seg-info">{{ segurancaAberta.endereco }}</p>
        <p v-if="segurancaAberta.instrucoes" class="seg-info"><b>Ao chegar:</b> {{ segurancaAberta.instrucoes }}</p>
        <span class="dc-badge"><SegurancaIcone :size="13" /> Definido pela Defesa Civil</span>
        <p class="seg-info">Em caso de perigo, a rota de fuga leva ao ponto de segurança ativo mais próximo de você.</p>
      </template>

      <!-- Bloqueio escolhido no mapa -->
      <BloqueioDetalhe v-else-if="bloqueioAberto" :key="bloqueioAberto.id" :bloqueio="bloqueioAberto" @fechar="bloqueioAbertoId = null" @votou="aoVotarBloqueio" />

      <!-- Ponto de risco escolhido pela bandeira -->
      <template v-else-if="pontoAberto">
        <div class="ponto-head">
          <span class="ponto-flag" :class="'flag--' + riscoAberto.nivel" aria-hidden="true">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="M5 22V4" fill="none" stroke-linecap="round" /><path d="M5 4h12l-2.5 4L17 12H5z" /></svg>
          </span>
          <div class="ponto-title">
            <small>Ponto de risco</small>
            <strong>{{ pontoAberto.descricao }}</strong>
            <span>{{ pontoAberto.rioNome }}<template v-if="pontoAberto.cidade"> · {{ pontoAberto.cidade }}/{{ pontoAberto.estado }}</template></span>
          </div>
          <button class="ponto-close" type="button" aria-label="Fechar" @click="fecharPonto">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><path d="M18 6 6 18M6 6l12 12" /></svg>
          </button>
        </div>
        <RiskPill :risco="riscoAberto" class="ponto-pill" />
        <RiverChart :key="pontoAberto.id" :ponto="pontoAberto" :altura="150" compacto sem-risco />
        <button class="btn btn--block" :class="riscoAberto.nivel === 'baixo' ? 'btn--primary' : 'btn--danger'" type="button" @click="rotaDoPontoAberto">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="6" cy="19" r="2.5" /><circle cx="18" cy="5" r="2.5" /><path d="M8.5 19H15a3.5 3.5 0 0 0 0-7H9a3.5 3.5 0 0 1 0-7h6.5" /></svg>
          Ver rota de fuga saindo daqui
        </button>
        <router-link :to="{ path: '/monitoramento', query: { ponto: pontoAberto.id } }" class="ponto-more">Ver todos os detalhes do rio →</router-link>
      </template>

      <!-- Calculando -->
      <div v-else-if="ocupado || carregandoZonas" class="sheet-state">
        <span class="spinner" aria-hidden="true"></span>
        <div>
          <strong>{{ carregandoZonas ? (zonasDemorando ? 'Conectando ao servidor…' : 'Carregando áreas de risco…') : origem ? 'Calculando a rota mais segura…' : 'Buscando sua localização…' }}</strong>
          <small>{{ zonasDemorando && carregandoZonas ? 'Na primeira visita isso pode levar até 1 minuto. Não precisa recarregar.' : 'Isso leva só alguns segundos.' }}</small>
        </div>
      </div>

      <!-- Erro do serviço -->
      <div v-else-if="erroServico || erro" class="sheet-state sheet-state--col">
        <strong class="tone--alto">{{ erroServico || erro }}</strong>
        <button class="btn btn--primary btn--block" type="button" @click="tentarDeNovo">Tentar de novo</button>
      </div>

      <!-- Rota pronta -->
      <template v-else-if="resultado">
        <div class="sheet-head">
          <span class="sheet-dest-icon" aria-hidden="true">
            <SegurancaIcone v-if="destinoSeguranca" :size="22" />
            <svg v-else width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="m8 3 4 8 5-5 5 15H2L8 3z" /></svg>
          </span>
          <div v-if="destinoSeguranca" class="sheet-dest">
            <small>Vá para o ponto de segurança</small>
            <strong>{{ destinoSeguranca.nome }}</strong>
            <span class="sheet-dest-sub">{{ destinoSeguranca.tipo }}<template v-if="destinoSeguranca.endereco"> · {{ destinoSeguranca.endereco }}</template></span>
            <span class="dc-badge"><SegurancaIcone :size="13" /> Definido pela Defesa Civil</span>
          </div>
          <div v-else class="sheet-dest">
            <small>Vá para um local mais alto</small>
            <strong>{{ resultado.destino.endereco || 'Ponto mais alto próximo' }}</strong>
            <span class="sheet-dest-sub">Estimativa: não há ponto de segurança da Defesa Civil por perto</span>
          </div>
        </div>

        <div v-if="resultado.rota" class="sheet-metrics">
          <span><b>{{ formatarDuracao(resultado.rota.duracao_s) }}</b> {{ modo === 'pe' ? 'a pé' : 'de carro' }}</span>
          <span class="dot" aria-hidden="true">·</span>
          <span><b>{{ formatarDistancia(resultado.rota.distancia_m) }}</b></span>
        </div>
        <p v-else class="sheet-warn">Sem caminho pelas ruas até este ponto. Use o mapa como referência.</p>

        <button v-if="resultado.rota" class="btn btn--danger btn--lg btn--block" type="button" @click="iniciarNavegacao">
          <svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M3 11 22 2l-9 19-2-8-8-2z" /></svg>
          Ir agora
        </button>

        <p v-if="resultado.rota?.bloqueios_cruzados?.length" class="sheet-warn sheet-warn--danger">
          <BloqueioIcone :size="16" /> Não deu para evitar um bloqueio de rua informado. Atenção nesse trecho.
        </p>
        <p v-else-if="bloqueiosNoCaminho" class="sheet-info">
          <BloqueioIcone :size="16" /> A rota desvia de {{ bloqueiosNoCaminho }} {{ bloqueiosNoCaminho === 1 ? 'bloqueio informado' : 'bloqueios informados' }} pela população.
        </p>

        <p v-if="resultado.rota?.zonas_cruzadas?.length" class="sheet-warn sheet-warn--danger">
          <RiskIcon nivel="alto" :size="16" /> O caminho passa por uma área de risco. Siga com cuidado.
        </p>

        <div class="seg" role="radiogroup" aria-label="Como você vai se deslocar">
          <button type="button" role="radio" :aria-checked="modo === 'pe'" :class="{ on: modo === 'pe' }" @click="trocarModo('pe')">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="13" cy="4" r="2" /><path d="m10 22 2-7-3-3 1-5 4 3 3 1" /><path d="M7 13l2-5" /></svg>
            A pé
          </button>
          <button type="button" role="radio" :aria-checked="modo === 'carro'" :class="{ on: modo === 'carro' }" @click="trocarModo('carro')">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 17h14v-5l-2-5H7l-2 5v5z" /><circle cx="7.5" cy="17.5" r="1.5" /><circle cx="16.5" cy="17.5" r="1.5" /></svg>
            De carro
          </button>
        </div>

        <details v-if="resultado.rota?.passos?.length" class="more">
          <summary>Passo a passo ({{ resultado.rota.passos.length }})</summary>
          <ol class="steps">
            <li v-for="(passo, i) in resultado.rota.passos" :key="i">{{ passo.instrucao }} <span v-if="passo.distancia_m">· {{ formatarDistancia(passo.distancia_m) }}</span></li>
          </ol>
        </details>

        <details class="more">
          <summary>Mais detalhes</summary>
          <div class="more-body">
            <p v-if="resultado.destino.acima_do_risco_m != null">O destino fica cerca de <b>{{ formatarNumero(resultado.destino.acima_do_risco_m) }} m acima</b> do ponto de risco.</p>
            <p v-if="resultado.rota && !resultado.rota.desvia_zonas && !resultado.rota.zonas_cruzadas?.length">O desvio automático das áreas de risco não está ativo neste servidor.</p>
            <p>Os círculos vermelhos são as áreas de risco (raio de {{ raioZona }} m). Partida: {{ textoOrigem }}.</p>
            <ul v-if="resultado.avisos?.length"><li v-for="(aviso, i) in resultado.avisos" :key="i">{{ aviso }}</li></ul>
            <p v-if="resultado.links?.google_maps" class="more-links">
              <a :href="resultado.links.google_maps" target="_blank" rel="noopener noreferrer">Abrir no Google Maps</a>
              <a v-if="modo === 'carro' && resultado.links.waze" :href="resultado.links.waze" target="_blank" rel="noopener noreferrer">Abrir no Waze</a>
              <small>Google Maps e Waze não conhecem as áreas de risco do HydroTech.</small>
            </p>
            <button class="btn btn--ghost btn--sm" type="button" @click="escolherNoMapa">Mudar ponto de partida</button>
          </div>
        </details>
      </template>

      <!-- Fora da área de risco -->
      <div v-else-if="origem && !origemEmRisco" class="sheet-state sheet-state--col">
        <div class="sheet-ok">
          <RiskIcon nivel="baixo" :size="28" />
          <div>
            <strong>Você está fora das áreas de risco</strong>
            <small>Não é preciso sair agora. Acompanhe os alertas.</small>
          </div>
        </div>
        <button v-if="pontoFoco" class="btn btn--primary btn--block" type="button" @click="partirDoPonto">Ver rota saindo de {{ pontoFoco.descricao }}</button>
        <button class="btn btn--ghost btn--block" type="button" @click="escolherNoMapa">Escolher outro ponto no mapa</button>
      </div>

      <!-- Sem localização -->
      <div v-else class="sheet-state sheet-state--col">
        <div v-if="modoPerigo && pontosEmAlerta.length" class="perigo">
          <strong class="perigo-titulo">
            <RiskIcon nivel="alto" :size="18" />
            {{ riosEmPerigo === 1 ? '1 rio em risco de alagamento' : `${riosEmPerigo} rios em risco de alagamento` }}
          </strong>
          <small>Toque para ver o nível do rio. As bandeiras vermelhas no mapa são esses pontos.</small>
          <ul class="perigo-lista">
            <li v-for="p in pontosEmAlerta" :key="p.id">
              <button type="button" class="perigo-item" @click="abrirPonto(p.id)">
                <span><b>{{ p.descricao }}</b><small>{{ p.rioNome }} · {{ p.cidade }}</small></span>
                <span aria-hidden="true">›</span>
              </button>
            </li>
          </ul>
        </div>
        <p v-else-if="modoPerigo" class="sheet-info">Nenhum rio está em risco de alagamento agora.</p>
        <strong>Onde você está?</strong>
        <small>Precisamos da sua localização para traçar a rota.</small>
        <button class="btn btn--primary btn--lg btn--block" type="button" @click="usarGps">Usar minha localização</button>
        <button class="btn btn--ghost btn--block" type="button" @click="escolherNoMapa">Marcar no mapa</button>
        <small v-if="gpsNegado" class="tone--medio">Não conseguimos sua localização. Marque no mapa ou escolha o ponto mais perto de você:</small>
        <select v-if="zonas.length" class="pick" aria-label="Escolher ponto de partida" @change="partirDe($event.target.value)">
          <option value="">Estou perto de…</option>
          <option v-for="z in zonas" :key="z.id" :value="z.id">{{ z.descricao }} · {{ z.rio }}</option>
        </select>
      </div>

      <p class="sheet-note">Protótipo acadêmico · em emergência real, siga a Defesa Civil (199)</p>
    </section>
  </div>
</template>

<script setup>
import { computed, inject, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import RiskIcon from '@/components/RiskIcon.vue'
import RiskPill from '@/components/RiskPill.vue'
import RiverChart from '@/components/RiverChart.vue'
import BloqueioIcone from '@/components/BloqueioIcone.vue'
import SegurancaIcone from '@/components/SegurancaIcone.vue'
import api from '@/services/api'
import { destruirMapa } from '@/composables/mapa'
import BloqueioReporte from '@/components/BloqueioReporte.vue'
import BloqueioDetalhe from '@/components/BloqueioDetalhe.vue'
import ContaNecessaria from '@/components/ContaNecessaria.vue'
import { estaLogado } from '@/composables/exigirConta'
import { useBloqueios } from '@/composables/useBloqueios'
import { useNiveis } from '@/composables/useNiveis'
import { useSimulacao } from '@/composables/useSimulacao'

const route = useRoute()
const sim = useSimulacao()
const { carregar: carregarPontos, pontos, statusDe, ultimaAtualizacao, pontosEmAlerta } = useNiveis()
/** Veio do aviso "X rios em risco · Ver no mapa": mostra quais são e não pede o GPS sozinho. */
const modoPerigo = route.query.perigo === '1'
const riosEmPerigo = computed(() => new Set(pontosEmAlerta.value.map(p => p.rioId)).size)
const serviceUrl = (import.meta.env.VITE_ROTA_API_URL || import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000').replace(/\/$/, '')

const alertaId = computed(() => {
  const v = String(route.query.alerta || '')
  return /^\d+(,\d+)*$/.test(v) ? v : ''
})
const pontoFocoId = computed(() => Number(route.query.ponto || route.query.alerta?.split?.(',')[0]) || null)

const mapElement = ref(null)
const sheetEl = ref(null)
const zonas = ref([])
const carregandoZonas = ref(true)
const zonasDemorando = ref(false)
const erroServico = ref('')
const erro = ref('')
const ocupado = ref(false)
const modo = ref(route.query.modo === 'carro' ? 'carro' : 'pe')
const origem = ref(null)
const fonteOrigem = ref('')
const escolhendo = ref(false)
const resultado = ref(null)
const gpsNegado = ref(false)
const raioZona = ref(300)

/* ── Modo navegação ── */
const navegando = ref(false)
const passoAtual = ref(0)
const restanteM = ref(0)
const chegou = ref(false)
const seguindoGps = ref(false)
const simulando = ref(false)          // sem GPS: o marcador percorre a rota sozinho
const pausado = ref(false)
let relogioSimulacao = null
let idSeguir = null
let travaTela = null
let pontosRotaAtual = []
let camadaPasso = null              // destaque do trecho do passo atual
const navTopEl = ref(null)
const navBottomEl = ref(null)

const passos = computed(() => {
  const lista = resultado.value?.rota?.passos || []
  return lista.length ? lista : [{ instrucao: 'Siga a linha verde até o destino', distancia_m: resultado.value?.rota?.distancia_m || 0 }]
})
const passo = computed(() => passos.value[Math.min(passoAtual.value, passos.value.length - 1)])
const proximoPasso = computed(() => passos.value[passoAtual.value + 1] || null)
const restanteS = computed(() => {
  const r = resultado.value?.rota
  if (!r?.distancia_m) return 0
  return r.duracao_s * (restanteM.value / r.distancia_m)
})

/* ── Bandeiras dos pontos de risco ── */
const pontoAbertoId = ref(null)
const pontoAberto = computed(() => pontos.value.find(p => p.id === pontoAbertoId.value) || null)
const riscoAberto = computed(() => { void ultimaAtualizacao.value; return pontoAberto.value ? statusDe(pontoAberto.value) : null })
const bandeiras = new Map()            // id → { marcador, nivel }

/* ── Bloqueios de rua (reporte público) ── */
const toast = inject('toast', null)
const { bloqueios, carregarBloqueios } = useBloqueios()
const reportando = ref(false)              // esperando a pessoa tocar na rua
const pedirConta = ref(false)              // visitante tentou reportar: mostra "entre na sua conta"
const novoBloqueio = ref(null)             // { lat, lng } escolhido, formulário aberto
const bloqueioAbertoId = ref(null)
const bloqueioAberto = computed(() => bloqueios.value.find(b => b.id === bloqueioAbertoId.value) || null)
const marcadoresBloqueio = new Map()       // id → marcador
let marcadorNovoBloqueio = null
/** Quantos bloqueios ativos o serviço considerou no cálculo desta rota. */
const bloqueiosNoCaminho = computed(() => resultado.value?.bloqueios?.length || 0)

/* ── Pontos de segurança (Defesa Civil) ── */
const pontosSeguranca = ref([])
const segurancaAbertaId = ref(null)
const segurancaAberta = computed(() => pontosSeguranca.value.find(p => p.id === segurancaAbertaId.value) || null)
/** Destino da rota quando é um ponto de segurança (e não uma estimativa de local alto). */
const destinoSeguranca = computed(() => resultado.value?.tipo_destino === 'ponto_seguranca' ? resultado.value.destino : null)

let map, camadaBase, camadaZonas, camadaBandeiras, camadaBloqueios, camadaSeguranca, camadaRota, marcadorOrigem, marcadorDestino
let controlador, poller, pollerBloqueios, descartado = false, idGps = 0, idZonas = 0

const valido = (lat, lng) => Number.isFinite(lat) && Number.isFinite(lng) && Math.abs(lat) <= 90 && Math.abs(lng) <= 180
const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim()

const pontoFoco = computed(() => {
  const id = pontoFocoId.value
  if (!id) return null
  const z = zonas.value.find(x => x.id === id)
  if (z) return { id, descricao: z.descricao, lat: Number(z.lat), lng: Number(z.lng) }
  const p = pontos.value.find(x => x.id === id)
  return p ? { id, descricao: p.descricao, lat: p.latitude, lng: p.longitude } : null
})

const origemEmRisco = computed(() => origem.value && zonas.value.some(z => {
  const lat = Number(z.lat), lng = Number(z.lng)
  return valido(lat, lng) && L.latLng(origem.value.lat, origem.value.lng).distanceTo([lat, lng]) <= (Number(z.raio_m) || 300)
}))

const textoOrigem = computed(() => ({ gps: 'sua localização (GPS)', simulada: 'localização simulada', mapa: 'ponto marcado no mapa', ponto: 'ponto de monitoramento escolhido', url: 'link recebido' }[fonteOrigem.value] || 'não definida'))

const formatarNumero = v => Number(v).toLocaleString('pt-BR', { maximumFractionDigits: 1 })
const formatarDistancia = m => m >= 1000 ? `${formatarNumero(m / 1000)} km` : `${Math.round(m)} m`
const formatarDuracao = s => s >= 3600 ? `${formatarNumero(s / 3600)} h` : `${Math.max(1, Math.round(s / 60))} min`

/* ── Mapa ── */
function tiles() {
  // OpenStreetMap padrão (sem chave). No tema escuro o CSS escurece os blocos do mapa.
  if (camadaBase) return
  camadaBase = L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
  }).addTo(map)
}

function desenharZonas() {
  if (!map) return
  camadaZonas.clearLayers()
  const vermelho = css('--risk-high') || '#DC2626'
  const limites = []
  for (const z of zonas.value) {
    const lat = Number(z.lat), lng = Number(z.lng)
    if (!valido(lat, lng)) continue
    const foco = z.id === pontoFocoId.value
    L.circle([lat, lng], {
      radius: Number(z.raio_m) || 300, color: vermelho, weight: foco ? 3 : 1.5,
      fillColor: vermelho, fillOpacity: foco ? 0.28 : 0.16, bubblingMouseEvents: false,
    }).bindTooltip(`${z.descricao || 'Área de risco'} · ${z.rio || ''}`, { sticky: true })
      .on('click', e => cliqueNoMapa(e.latlng, true))
      .addTo(camadaZonas)
    limites.push([lat, lng])
  }
  if (!origem.value) {
    if (modoPerigo && pontosEmAlerta.value.length) enquadrarPerigo()
    else if (pontoFoco.value) map.setView([pontoFoco.value.lat, pontoFoco.value.lng], 15)
    else if (limites.length) map.fitBounds(limites, { padding: [40, 40], maxZoom: 14 })
  }
}

const ICONE_BANDEIRA = '<svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor" stroke="currentColor" stroke-width="2" stroke-linejoin="round" aria-hidden="true"><path d="M5 22V4" fill="none" stroke-linecap="round"/><path d="M5 4h12l-2.5 4L17 12H5z"/></svg>'

function iconeBandeira(nivel, aberta) {
  return L.divIcon({
    className: 'flag-pin',
    html: `<span class="flag flag--${nivel}${aberta ? ' flag--on' : ''}">${ICONE_BANDEIRA}</span>`,
    iconSize: [36, 44],
    iconAnchor: [18, 44],
    tooltipAnchor: [0, -40],
  })
}

/** Uma bandeira por ponto de risco, com a cor do status atual (Normal / Atenção / Perigo). */
function desenharBandeiras() {
  if (!map) return
  const ids = new Set()
  for (const p of pontos.value) {
    const lat = Number(p.latitude), lng = Number(p.longitude)
    if (!valido(lat, lng)) continue
    ids.add(p.id)
    const nivel = statusDe(p).nivel
    const aberta = p.id === pontoAbertoId.value
    const atual = bandeiras.get(p.id)
    if (atual) {
      atual.marcador.setLatLng([lat, lng])
      if (atual.nivel !== nivel || atual.aberta !== aberta) atual.marcador.setIcon(iconeBandeira(nivel, aberta))
      atual.marcador.setTooltipContent(`${p.descricao} · ${statusDe(p).rotulo}`)
      Object.assign(atual, { nivel, aberta })
      continue
    }
    const marcador = L.marker([lat, lng], {
      icon: iconeBandeira(nivel, aberta),
      keyboard: true,
      title: p.descricao,
      riseOnHover: true,
      zIndexOffset: 500,
    }).bindTooltip(`${p.descricao} · ${statusDe(p).rotulo}`, { direction: 'top' })
      .on('click', () => abrirPonto(p.id))
      .addTo(camadaBandeiras)
    bandeiras.set(p.id, { marcador, nivel, aberta })
  }
  for (const [id, b] of bandeiras) if (!ids.has(id)) { b.marcador.remove(); bandeiras.delete(id) }
}

function abrirPonto(id) {
  if (navegando.value) return
  pontoAbertoId.value = id
  escolhendo.value = false
  const p = pontoAberto.value
  if (!p || !map) return
  nextTick(() => {
    const celular = window.innerWidth < 760
    const gaveta = sheetEl.value?.offsetHeight || 0
    map?.panInside([Number(p.latitude), Number(p.longitude)], {
      paddingTopLeft: [celular ? 30 : 420, 80],
      paddingBottomRight: [60, celular ? gaveta + 40 : 40],
    })
  })
}

function fecharPonto() { pontoAbertoId.value = null }

/** "Ver rota saindo daqui": parte de dentro da área de risco desse ponto. */
function rotaDoPontoAberto() {
  const p = pontoAberto.value
  if (!p) return
  fecharPonto()
  definirOrigem(Number(p.latitude) + 0.0008, Number(p.longitude) + 0.0008, 'ponto')
}

/* ── Pontos de segurança no mapa ── */
const iconeSeguranca = (extra = '') => L.divIcon({
  className: 'sp-pin',
  html: `<span class="sp${extra}"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/></svg></span>`,
  iconSize: [34, 34],
  iconAnchor: [17, 17],
})

async function carregarPontosSeguranca() {
  try {
    const res = await api.getPontosSeguranca()
    // A conta da Defesa Civil recebe também os desativados; no mapa só valem os ativos
    pontosSeguranca.value = (Array.isArray(res.data) ? res.data : res.data.results || []).filter(p => p.ativo)
  } catch (e) {
    console.error('Erro ao carregar pontos de segurança:', e)
  }
}

function desenharSeguranca() {
  if (!map || !camadaSeguranca) return
  camadaSeguranca.clearLayers()
  const destinoId = destinoSeguranca.value?.ponto_seguranca_id
  for (const p of pontosSeguranca.value) {
    if (p.id === destinoId || !valido(p.latitude, p.longitude)) continue // o destino já tem marcador próprio
    L.marker([p.latitude, p.longitude], {
      icon: iconeSeguranca(p.id === segurancaAbertaId.value ? ' sp--on' : ''), title: p.nome, keyboard: true, zIndexOffset: 300,
    }).bindTooltip(p.nome, { direction: 'top', offset: [0, -14] })
      .on('click', () => abrirSeguranca(p.id)).addTo(camadaSeguranca)
  }
}

function abrirSeguranca(id) {
  if (navegando.value) return
  cancelarReporte()
  pontoAbertoId.value = null
  bloqueioAbertoId.value = null
  segurancaAbertaId.value = id
}

watch([pontosSeguranca, segurancaAbertaId, destinoSeguranca], desenharSeguranca)

/* ── Bloqueios no mapa ── */
const ICONE_BLOQUEIO = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="2" y="7" width="20" height="7" rx="1.5"/><path d="m6 7 4 7M12 7l4 7M18 7l3 5"/><path d="M5 14v6M19 14v6"/></svg>'

const iconeBloqueio = extra => L.divIcon({
  className: 'bloqueio-pin',
  html: `<span class="bloqueio${extra ? ' ' + extra : ''}">${ICONE_BLOQUEIO}</span>`,
  iconSize: [34, 34],
  iconAnchor: [17, 17],
})

function desenharBloqueios() {
  if (!map || !camadaBloqueios) return
  const ids = new Set()
  for (const b of bloqueios.value) {
    if (!valido(b.latitude, b.longitude)) continue
    ids.add(b.id)
    const aberto = b.id === bloqueioAbertoId.value
    const atual = marcadoresBloqueio.get(b.id)
    if (atual) {
      if (atual.aberto !== aberto) { atual.marcador.setIcon(iconeBloqueio(aberto ? 'bloqueio--on' : '')); atual.aberto = aberto }
      continue
    }
    const marcador = L.marker([b.latitude, b.longitude], {
      icon: iconeBloqueio(aberto ? 'bloqueio--on' : ''), title: b.tipo_rotulo, keyboard: true, zIndexOffset: 400,
    }).on('click', () => abrirBloqueio(b.id)).addTo(camadaBloqueios)
    marcadoresBloqueio.set(b.id, { marcador, aberto })
  }
  for (const [id, m] of marcadoresBloqueio) if (!ids.has(id)) { m.marcador.remove(); marcadoresBloqueio.delete(id) }
}

function abrirBloqueio(id) {
  if (navegando.value) return
  cancelarReporte()
  pontoAbertoId.value = null
  segurancaAbertaId.value = null
  bloqueioAbertoId.value = id
}

function alternarReporte() {
  if (reportando.value || novoBloqueio.value || pedirConta.value) return cancelarReporte()
  escolhendo.value = false
  pontoAbertoId.value = null
  bloqueioAbertoId.value = null
  // Visitantes só visualizam o mapa: reportar exige conta
  if (!estaLogado()) { pedirConta.value = true; return }
  reportando.value = true
}

function marcarNovoBloqueio(latlng) {
  reportando.value = false
  pontoAbertoId.value = null
  bloqueioAbertoId.value = null
  novoBloqueio.value = { lat: latlng.lat, lng: latlng.lng }
  if (marcadorNovoBloqueio) marcadorNovoBloqueio.setLatLng(latlng)
  else marcadorNovoBloqueio = L.marker(latlng, { icon: iconeBloqueio('bloqueio--novo'), interactive: false, zIndexOffset: 900 }).addTo(map)
}

function cancelarReporte() {
  reportando.value = false
  pedirConta.value = false
  novoBloqueio.value = null
  marcadorNovoBloqueio?.remove()
  marcadorNovoBloqueio = null
}

function aoEnviarReporte(r) {
  cancelarReporte()
  chaveBloqueios = chaveDe(bloqueios.value)
  if (r.juntou) toast?.info('Bloqueio confirmado', 'Já havia um bloqueio aqui. Contamos a sua confirmação.')
  else toast?.success('Bloqueio reportado', 'Obrigado! A rota de fuga passa a evitar essa rua.')
  bloqueioAbertoId.value = r.bloqueio.id
  if (resultado.value) calcular()
}

function aoVotarBloqueio(voto) {
  chaveBloqueios = chaveDe(bloqueios.value)
  if (voto === 'liberar' && resultado.value) calcular()
}

/* ── Bloqueios "ao vivo" ──
 * O mapa pergunta ao servidor a cada 10 s (e na hora em que a pessoa volta para a aba).
 * Se algum bloqueio entrou ou saiu, a rota é recalculada; durante a navegação, só avisa
 * quando um bloqueio novo cai em cima do caminho (recalcular no meio do trajeto confundiria).
 */
const INTERVALO_BLOQUEIOS_MS = 10000
let chaveBloqueios = null
const chaveDe = lista => lista.map(b => b.id).sort((a, b) => a - b).join(',')

function bloqueioNoCaminho(b) {
  const coords = resultado.value?.rota?.geometria?.coordinates || []
  return coords.some(c => L.latLng(+c[1], +c[0]).distanceTo([b.latitude, b.longitude]) <= 50)
}

async function atualizarBloqueios() {
  if (descartado || document.hidden) return
  const antes = new Set(bloqueios.value.map(b => b.id))
  await carregarBloqueios()
  if (descartado) return
  const chave = chaveDe(bloqueios.value)
  if (chaveBloqueios === null) { chaveBloqueios = chave; return }
  if (chave === chaveBloqueios) return
  chaveBloqueios = chave
  if (navegando.value) {
    const novoNoCaminho = bloqueios.value.find(b => !antes.has(b.id) && bloqueioNoCaminho(b))
    if (novoNoCaminho) toast?.warning('Bloqueio no seu caminho', `${novoNoCaminho.tipo_rotulo} informado à frente. Ao encerrar, a rota será recalculada.`)
    return
  }
  if (resultado.value && !ocupado.value) calcular()
}

function aoVoltarParaAba() {
  if (!document.hidden) atualizarBloqueios()
}

// Ao sair da navegação, a rota passa a considerar os bloqueios que mudaram nesse meio-tempo
let chaveRotaCalculada = ''
watch(resultado, r => { if (r) chaveRotaCalculada = chaveDe(bloqueios.value) })
watch(navegando, ativo => {
  if (!ativo && resultado.value && chaveDe(bloqueios.value) !== chaveRotaCalculada) calcular()
})

/** Todo clique no mapa (ou num círculo de risco) passa por aqui. */
function cliqueNoMapa(latlng, noCirculo = false) {
  if (navegando.value) return
  if (reportando.value || novoBloqueio.value) return marcarNovoBloqueio(latlng)
  if (pedirConta.value) { pedirConta.value = false; return }
  // Com um cartão aberto, tocar no mapa só fecha o cartão
  if (!escolhendo.value && bloqueioAbertoId.value) { bloqueioAbertoId.value = null; return }
  if (!escolhendo.value && segurancaAbertaId.value) { segurancaAbertaId.value = null; return }
  if (!escolhendo.value && pontoAbertoId.value) return fecharPonto()
  if (noCirculo || escolhendo.value || !resultado.value) definirOrigem(latlng.lat, latlng.lng, 'mapa')
}

watch([bloqueios, bloqueioAbertoId], desenharBloqueios)

watch([pontos, ultimaAtualizacao, pontoAbertoId], desenharBandeiras)
// Durante a navegação as bandeiras saem do mapa (os círculos vermelhos continuam)
watch(navegando, ativo => {
  if (!map || !camadaBandeiras) return
  if (ativo) camadaBandeiras.remove()
  else camadaBandeiras.addTo(map)
})

function limparRota() {
  resultado.value = null
  camadaRota?.clearLayers()
  marcadorDestino?.remove(); marcadorDestino = null
}

function definirOrigem(lat, lng, fonte) {
  if (descartado || !valido(lat, lng)) return
  idGps++
  controlador?.abort(); controlador = null
  ocupado.value = false
  erro.value = ''
  origem.value = { lat, lng }
  fonteOrigem.value = fonte
  escolhendo.value = false
  pontoAbertoId.value = null
  bloqueioAbertoId.value = null
  segurancaAbertaId.value = null
  limparRota()
  // Marcador HTML (e não um círculo SVG): acompanha a câmera sem "pular" durante animações do mapa
  if (marcadorOrigem) marcadorOrigem.setLatLng([lat, lng])
  else marcadorOrigem = L.marker([lat, lng], {
    pane: 'origem', interactive: false, keyboard: false,
    icon: L.divIcon({ className: 'origem-pin', html: '<span></span>', iconSize: [22, 22], iconAnchor: [11, 11] }),
  }).addTo(map)
  map.setView([lat, lng], Math.max(map.getZoom(), 15))
  if (!carregandoZonas.value) calcular()
}

function mostrarRota(dados) {
  limparRota()
  resultado.value = dados
  const pontosRota = [[origem.value.lat, origem.value.lng]]
  const d = dados.destino
  if (d && valido(Number(d.lat), Number(d.lng))) {
    const p = [Number(d.lat), Number(d.lng)]
    marcadorDestino = L.marker(p, {
      interactive: false,
      zIndexOffset: 800,
      icon: dados.tipo_destino === 'ponto_seguranca'
        ? iconeSeguranca(' sp--destino')
        : L.divIcon({ className: 'dest-pin', html: '<span></span>', iconSize: [28, 28], iconAnchor: [14, 14] }),
    }).addTo(map)
    pontosRota.push(p)
  }
  const g = dados.rota?.geometria
  if (g?.type === 'LineString' && g.coordinates?.length > 1) {
    const cor = dados.rota.zonas_cruzadas?.length ? (css('--risk-medium-solid') || '#F59E0B') : (css('--risk-low') || '#10B981')
    L.geoJSON(g, { interactive: false, style: { color: '#000', weight: 10, opacity: 0.25 } }).addTo(camadaRota)
    L.geoJSON(g, { interactive: false, style: { color: cor, weight: 6, opacity: 1 } }).addTo(camadaRota)
    g.coordinates.forEach(c => valido(+c[1], +c[0]) && pontosRota.push([+c[1], +c[0]]))
  }
  pontosRotaAtual = pontosRota
  if (pontosRota.length > 1) {
    nextTick(() => {
      const celular = window.innerWidth < 760
      const gaveta = sheetEl.value?.offsetHeight || 0
      map?.fitBounds(pontosRota, {
        paddingTopLeft: [celular ? 30 : 420, 80],
        paddingBottomRight: [40, celular ? gaveta + 24 : 40],
        maxZoom: 17,
        animate: false,
      })
    })
  }
}

const trecho = (a, b) => L.latLng(a[1], a[0]).distanceTo([b[1], b[0]])

/**
 * Quanto falta, em metros da rota, a partir da posição atual.
 * Usa a PROPORÇÃO do desenho que falta percorrer, porque o comprimento da linha
 * no mapa e a distância informada pelo serviço de rotas nunca batem exatamente.
 */
function distanciaRestante(lat, lng) {
  const coords = resultado.value?.rota?.geometria?.coordinates
  const total = resultado.value?.rota?.distancia_m || 0
  if (!coords?.length || coords.length < 2) return restanteM.value
  let melhor = 0, menor = Infinity
  coords.forEach((c, i) => { const d = L.latLng(lat, lng).distanceTo([c[1], c[0]]); if (d < menor) { menor = d; melhor = i } })
  let comprimento = 0, falta = 0
  for (let i = 0; i < coords.length - 1; i++) {
    const t = trecho(coords[i], coords[i + 1])
    comprimento += t
    if (i >= melhor) falta += t
  }
  if (!comprimento) return restanteM.value
  return Math.min(total, total * (falta / comprimento) + (melhor === coords.length - 1 ? menor : 0))
}

/** Converte "quanto já andei" no passo atual, usando a distância de cada passo. */
function atualizarPassoPorDistancia() {
  const totalRota = resultado.value?.rota?.distancia_m || 0
  const andado = Math.max(0, totalRota - restanteM.value)
  let acumulado = 0
  let indice = passos.value.length - 1
  for (let i = 0; i < passos.value.length; i++) {
    acumulado += passos.value[i].distancia_m || 0
    if (andado < acumulado) { indice = i; break }
  }
  // O GPS só avança; nunca desfaz um passo que a pessoa já marcou como feito
  passoAtual.value = Math.max(passoAtual.value, indice)
}

/* ── Câmera que acompanha o passo ──
 * Os passos só trazem "instrução + distância". Somando as distâncias, sabemos
 * em que fração da rota cada passo começa e termina; com essa fração achamos o
 * trecho correspondente na linha desenhada no mapa.
 */
function linhaDaRota() {
  const coords = resultado.value?.rota?.geometria?.coordinates || []
  const pts = coords.filter(c => valido(+c[1], +c[0])).map(c => L.latLng(+c[1], +c[0]))
  const acumulado = [0]
  for (let i = 1; i < pts.length; i++) acumulado.push(acumulado[i - 1] + pts[i - 1].distanceTo(pts[i]))
  return { pts, acumulado, total: acumulado.at(-1) || 0 }
}

function pontoNaFracao(linha, f) {
  const alvo = Math.max(0, Math.min(1, f)) * linha.total
  for (let i = 1; i < linha.pts.length; i++) {
    if (linha.acumulado[i] >= alvo) {
      const t = (alvo - linha.acumulado[i - 1]) / ((linha.acumulado[i] - linha.acumulado[i - 1]) || 1)
      const a = linha.pts[i - 1], b = linha.pts[i]
      return { latlng: L.latLng(a.lat + (b.lat - a.lat) * t, a.lng + (b.lng - a.lng) * t), indice: i }
    }
  }
  return { latlng: linha.pts.at(-1), indice: linha.pts.length - 1 }
}

/** Trecho da linha (lista de pontos) que corresponde ao passo i. */
function trechoDoPasso(i) {
  const linha = linhaDaRota()
  if (linha.pts.length < 2) return []
  const dist = passos.value.map(p => p.distancia_m || 0)
  const soma = dist.reduce((x, y) => x + y, 0) || 1
  const inicio = dist.slice(0, i).reduce((x, y) => x + y, 0) / soma
  const fim = inicio + dist[i] / soma
  const a = pontoNaFracao(linha, inicio), b = pontoNaFracao(linha, fim)
  return [a.latlng, ...linha.pts.slice(a.indice, b.indice), b.latlng]
}

/** Move a câmera e o marcador para o passo atual, entre o cartão do topo e o painel de baixo. */
function focarPasso(animar = true) {
  if (!map || !navegando.value) return
  const trecho = chegou.value ? [] : trechoDoPasso(passoAtual.value)
  camadaPasso?.remove()
  camadaPasso = null
  const topo = (navTopEl.value?.offsetHeight || 0) + 28
  const baixo = (navBottomEl.value?.offsetHeight || 0) + 28
  const opcoes = { paddingTopLeft: [40, topo], paddingBottomRight: [40, baixo], maxZoom: 18, animate: animar, duration: 0.8 }
  if (trecho.length >= 2) {
    // Trecho do passo atual: contorno branco + azul, por cima da linha verde da rota
    camadaPasso = L.layerGroup([
      L.polyline(trecho, { color: '#ffffff', weight: 11, opacity: 0.95, interactive: false }),
      L.polyline(trecho, { color: css('--accent') || '#3B82F6', weight: 6, opacity: 1, interactive: false }),
    ]).addTo(map)
    // Na simulação a câmera já acompanha a bolinha quadro a quadro
    if (simulando.value) return
    if (!seguindoGps.value) marcadorOrigem?.setLatLng(trecho[0])
    map.flyToBounds(L.latLngBounds(trecho), opcoes)
  } else if (chegou.value && resultado.value?.destino) {
    const d = [Number(resultado.value.destino.lat), Number(resultado.value.destino.lng)]
    // Sem teletransportar a bolinha: mostra onde ela parou e o destino juntos
    const aqui = marcadorOrigem?.getLatLng()
    if (aqui) map.flyToBounds(L.latLngBounds([aqui, d]), { ...opcoes, maxZoom: 17 })
    else map.flyTo(d, 17, { animate: animar, duration: 0.8 })
  }
}

watch([passoAtual, chegou], () => { if (navegando.value) nextTick(() => focarPasso()) })

async function iniciarNavegacao() {
  if (!resultado.value?.rota) return
  navegando.value = true
  chegou.value = false
  passoAtual.value = 0
  restanteM.value = resultado.value.rota.distancia_m
  await nextTick()
  focarPasso(false)
  try { travaTela = await navigator.wakeLock?.request('screen') } catch { /* sem suporte */ }
  // Partida pelo GPS real: os passos avançam conforme a pessoa anda.
  // Qualquer outra partida (simulada, marcada no mapa, ponto escolhido): o percurso avança sozinho.
  if (fonteOrigem.value === 'gps' && navigator.geolocation) {
    seguindoGps.value = true
    idSeguir = navigator.geolocation.watchPosition(pos => {
      if (!navegando.value) return
      const { latitude: lat, longitude: lng } = pos.coords
      marcadorOrigem?.setLatLng([lat, lng])
      if (map && !map.getBounds().pad(-0.2).contains([lat, lng])) map.panTo([lat, lng])
      restanteM.value = Math.min(restanteM.value, distanciaRestante(lat, lng))
      if (restanteM.value < 30) chegou.value = true
      else atualizarPassoPorDistancia()
    }, () => {
      // GPS parou de responder no meio do caminho: continua sozinho a partir de onde estava
      if (!navegando.value || !seguindoGps.value) return
      seguindoGps.value = false
      if (idSeguir != null) navigator.geolocation.clearWatch(idSeguir)
      idSeguir = null
      iniciarSimulacao()
    }, { enableHighAccuracy: true, maximumAge: 5000 })
  } else {
    iniciarSimulacao()
  }
}

/**
 * Percorre a linha da rota em ritmo acelerado (20 s a 75 s no total) para a
 * demonstração: move o marcador, desconta a distância e troca os passos sozinho.
 */
function iniciarSimulacao() {
  pararSimulacao()
  const linha = linhaDaRota()
  const total = resultado.value?.rota?.distancia_m || 0
  if (linha.pts.length < 2 || !total) return
  const duracaoS = Math.min(75, Math.max(20, (resultado.value.rota.duracao_s || 0) / 20))
  let fracao = Math.max(0, 1 - restanteM.value / total)
  let anterior = performance.now()
  let ultimoTexto = 0
  simulando.value = true
  pausado.value = false
  marcadorOrigem?.setLatLng(pontoNaFracao(linha, fracao).latlng)
  map?.setZoom(17, { animate: false })
  centralizarNoMarcador()

  const quadro = agora => {
    if (!navegando.value || chegou.value) return pararSimulacao()
    // Limite de 1 s: se o navegador desacelerar os quadros, o tempo da simulação continua certo
    const dt = Math.min(1, (agora - anterior) / 1000)
    anterior = agora
    if (!pausado.value) {
      fracao = Math.min(1, fracao + dt / duracaoS)
      marcadorOrigem?.setLatLng(pontoNaFracao(linha, fracao).latlng)
      centralizarNoMarcador()
      // Textos (distância e passo) atualizam 4x por segundo; a bolinha anda em todo quadro
      if (agora - ultimoTexto > 250 || fracao >= 1) {
        ultimoTexto = agora
        restanteM.value = total * (1 - fracao)
        passoAtual.value = Math.max(passoAtual.value, passoNaFracao(fracao))
      }
      if (fracao >= 1) { restanteM.value = 0; chegou.value = true; return pararSimulacao() }
    }
    relogioSimulacao = requestAnimationFrame(quadro)
  }
  relogioSimulacao = requestAnimationFrame(quadro)
}

/** Passo em que a bolinha está, pela mesma divisão da linha usada no destaque azul do passo. */
function passoNaFracao(f) {
  const dist = passos.value.map(p => p.distancia_m || 0)
  const soma = dist.reduce((a, b) => a + b, 0)
  if (!soma) return 0
  let acumulado = 0
  for (let i = 0; i < dist.length; i++) {
    acumulado += dist[i]
    if (f * soma < acumulado) return i
  }
  return dist.length - 1
}

/** Mantém a bolinha no meio da área livre do mapa (entre o cartão do passo e o rodapé). */
function centralizarNoMarcador() {
  if (!map || !marcadorOrigem) return
  const tam = map.getSize()
  const topo = navTopEl.value?.offsetHeight || 0
  const baixo = navBottomEl.value?.offsetHeight || 0
  const alvo = L.point(tam.x / 2, (topo + tam.y - baixo) / 2)
  const d = map.latLngToContainerPoint(marcadorOrigem.getLatLng()).subtract(alvo)
  if (Math.abs(d.x) + Math.abs(d.y) > 0.5) map.panBy(d, { animate: false })
}

function pararSimulacao() {
  if (relogioSimulacao) cancelAnimationFrame(relogioSimulacao)
  relogioSimulacao = null
  simulando.value = false
  pausado.value = false
}

function encerrarNavegacao() {
  camadaPasso?.remove()
  camadaPasso = null
  pararSimulacao()
  navegando.value = false
  seguindoGps.value = false
  if (idSeguir != null) navigator.geolocation.clearWatch(idSeguir)
  idSeguir = null
  travaTela?.release?.().catch(() => {})
  travaTela = null
  if (origem.value) marcadorOrigem?.setLatLng([origem.value.lat, origem.value.lng])
  nextTick(() => {
    const celular = window.innerWidth < 760
    const gaveta = sheetEl.value?.offsetHeight || 0
    if (pontosRotaAtual.length > 1) map?.fitBounds(pontosRotaAtual, { paddingTopLeft: [celular ? 30 : 420, 80], paddingBottomRight: [40, celular ? gaveta + 24 : 40], maxZoom: 17, animate: false })
  })
}

async function calcular() {
  if (!origem.value || !zonas.value.length) return
  if (!origemEmRisco.value) { limparRota(); return }
  controlador?.abort()
  const c = new AbortController()
  controlador = c
  ocupado.value = true
  erro.value = ''
  limparRota()
  const params = new URLSearchParams({ lat: origem.value.lat, lng: origem.value.lng, modo: modo.value })
  if (alertaId.value) params.set('alerta', alertaId.value)
  try {
    const r = await fetch(`${serviceUrl}/rota-fuga?${params}`, { signal: c.signal })
    let dados
    try { dados = await r.json() } catch { throw new Error('O serviço de rotas respondeu de forma inesperada.') }
    if (c.signal.aborted || descartado) return
    if (!r.ok) throw new Error(typeof dados.detail === 'string' ? dados.detail : 'Não foi possível calcular a rota.')
    if (!dados.destino) throw new Error('Não encontramos um destino seguro por perto.')
    mostrarRota(dados)
  } catch (e) {
    if (!descartado && e.name !== 'AbortError') erro.value = e instanceof TypeError ? 'Sem conexão com o servidor de rotas.' : e.message
  } finally {
    if (controlador === c) { controlador = null; ocupado.value = false }
  }
}

const espera = ms => new Promise(r => setTimeout(r, ms))

/** insistir = continua tentando por ~90 s (servidor gratuito pode estar “acordando”). */
async function carregarZonas(forcar = false, insistir = false, tentativa = 0) {
  const id = ++idZonas
  const avisoLento = setTimeout(() => { if (carregandoZonas.value) zonasDemorando.value = true }, 4000)
  try {
    const r = await fetch(`${serviceUrl}/zonas-risco${forcar ? '?atualizar=1' : ''}`)
    if (!r.ok) throw new Error(`Não foi possível carregar as áreas de risco (erro ${r.status}).`)
    const dados = await r.json()
    if (!Array.isArray(dados)) throw new Error('Resposta inválida do serviço de rotas.')
    if (descartado || id !== idZonas) return
    if (JSON.stringify(dados) !== JSON.stringify(zonas.value)) {
      const tinhaRota = !!resultado.value
      zonas.value = dados
      raioZona.value = Number(dados[0]?.raio_m) || 300
      desenharZonas()
      if (tinhaRota) calcular()
    }
    erroServico.value = ''
  } catch (e) {
    if (descartado || id !== idZonas) return
    if (insistir && !zonas.value.length && tentativa < 17) {
      zonasDemorando.value = true
      clearTimeout(avisoLento)
      await espera(5000)
      if (!descartado) return carregarZonas(forcar, true, tentativa + 1)
      return
    }
    erroServico.value = e instanceof TypeError ? 'Não foi possível conectar ao servidor. Verifique sua internet e tente de novo.' : e.message
  } finally {
    clearTimeout(avisoLento)
  }
  if (!descartado && id === idZonas) { carregandoZonas.value = false; zonasDemorando.value = false }
}

/* ── Ações ── */
function usarGps() {
  if (!navigator.geolocation) { gpsNegado.value = true; return Promise.resolve(false) }
  const id = ++idGps
  ocupado.value = true
  return new Promise(resolve => {
    setTimeout(() => {
      if (descartado || id !== idGps || !ocupado.value || origem.value) return
      idGps++
      ocupado.value = false
      gpsNegado.value = true
      resolve(false)
    }, 15000)
    navigator.geolocation.getCurrentPosition(
      pos => {
        if (descartado || id !== idGps) return resolve(false)
        ocupado.value = false
        definirOrigem(pos.coords.latitude, pos.coords.longitude, 'gps')
        resolve(true)
      },
      () => {
        if (descartado || id !== idGps) return resolve(false)
        ocupado.value = false
        gpsNegado.value = true
        resolve(false)
      },
      { enableHighAccuracy: true, timeout: 12000, maximumAge: 30000 },
    )
  })
}

function partirDe(id) {
  const z = zonas.value.find(x => String(x.id) === String(id))
  if (z) definirOrigem(Number(z.lat) + 0.0008, Number(z.lng) + 0.0008, 'ponto')
}

function partirDoPonto() {
  const p = pontoFoco.value
  if (p) definirOrigem(p.lat + 0.0008, p.lng + 0.0008, 'ponto')
}

function escolherNoMapa() {
  escolhendo.value = true
  limparRota()
}

function trocarModo(m) {
  if (modo.value === m) return
  modo.value = m
  calcular()
}

function tentarDeNovo() {
  erro.value = ''
  if (erroServico.value) { erroServico.value = ''; carregandoZonas.value = true; carregarZonas(true, true).then(() => calcular()) }
  else calcular()
}

function enquadrarPerigo() {
  const pts = pontosEmAlerta.value.map(p => [Number(p.latitude), Number(p.longitude)]).filter(([a, b]) => valido(a, b))
  if (!map || !pts.length) return
  const celular = window.innerWidth < 760
  map.fitBounds(pts, { paddingTopLeft: [celular ? 30 : 420, 80], paddingBottomRight: [40, celular ? (sheetEl.value?.offsetHeight || 0) + 30 : 40], maxZoom: 15 })
}

// Os níveis e a lista chegam depois do mapa: enquadra de novo quando os pontos em perigo
// mudam ou quando a gaveta termina de carregar (a altura dela muda o espaço livre do mapa)
watch([() => pontosEmAlerta.value.map(p => p.id).join(','), carregandoZonas], () => {
  if (modoPerigo && !origem.value && !carregandoZonas.value && map) nextTick(enquadrarPerigo)
})

/** Ordem: link com lat/lng → localização simulada → GPS → ponto escolhido. */
async function definirOrigemInicial() {
  const lat = Number(route.query.lat), lng = Number(route.query.lng)
  if (route.query.lat != null && valido(lat, lng)) return definirOrigem(lat, lng, 'url')
  const local = sim.estado.value.local
  if (local) return definirOrigem(local.lat, local.lng, 'simulada')
  const fLat = Number(route.query.foco_lat), fLng = Number(route.query.foco_lng)
  if (route.query.auto === '1' && valido(fLat, fLng)) return definirOrigem(fLat + 0.0008, fLng + 0.0008, 'ponto')
  if (modoPerigo) return // a pessoa veio ver quais rios estão em risco; o GPS fica no botão
  const ok = await usarGps()
  if (!ok && pontoFoco.value) partirDoPonto()
}

// O simulador pode mover o “visitante” ao vivo durante a apresentação
watch(() => sim.estado.value.local, local => {
  if (local && !navegando.value) definirOrigem(local.lat, local.lng, 'simulada')
})

onMounted(async () => {
  await nextTick()
  map = L.map(mapElement.value, { zoomControl: false }).setView([-22.357, -47.384], 13)
  L.control.zoom({ position: 'topright' }).addTo(map)
  tiles()
  camadaZonas = L.layerGroup().addTo(map)
  camadaRota = L.layerGroup().addTo(map)
  camadaBandeiras = L.layerGroup().addTo(map)
  camadaBloqueios = L.layerGroup().addTo(map)
  camadaSeguranca = L.layerGroup().addTo(map)
  // A bolinha azul de partida fica acima das bandeiras (markerPane = 600)
  map.createPane('origem').style.zIndex = 650
  map.getPane('origem').style.pointerEvents = 'none'
  map.on('click', e => cliqueNoMapa(e.latlng))
  desenharBandeiras()

  carregarPontos()
  const zonasProntas = carregarZonas(true, true)
  const origemPronta = definirOrigemInicial()
  await zonasProntas
  await origemPronta
  if (!descartado && origem.value && !resultado.value && !ocupado.value) calcular()
  atualizarBloqueios()
  carregarPontosSeguranca()
  poller = setInterval(() => { carregarZonas(); carregarPontosSeguranca() }, 60000)
  pollerBloqueios = setInterval(atualizarBloqueios, INTERVALO_BLOQUEIOS_MS)
  document.addEventListener('visibilitychange', aoVoltarParaAba)
})

onUnmounted(() => {
  if (navegando.value) encerrarNavegacao()
  descartado = true
  controlador?.abort()
  clearInterval(poller)
  clearInterval(pollerBloqueios)
  document.removeEventListener('visibilitychange', aoVoltarParaAba)
  bandeiras.clear()
  marcadoresBloqueio.clear()
  marcadorNovoBloqueio = null
  destruirMapa(map)
  map = null
})
</script>

<style scoped>
.escape {
  position: relative;
  height: calc(100dvh - var(--landing-header-h));
  min-height: 520px;
  overflow: hidden;
  background: var(--bg-primary);
}
.escape-map { position: absolute; inset: 0; background: var(--bg-tertiary); }
.escape-map--picking { cursor: crosshair; }

.escape-back {
  position: absolute; z-index: 600; top: 14px; left: 14px;
  display: inline-flex; align-items: center; gap: 4px;
  min-height: 44px; padding: 0 14px 0 10px;
  border-radius: var(--radius-full);
  background: var(--bg-card); color: var(--text-primary);
  border: 1px solid var(--border); box-shadow: var(--shadow-md);
  font-weight: 700; font-size: var(--fs-sm); text-decoration: none;
}
.escape-hint {
  position: absolute; z-index: 600; top: 70px; left: 50%; transform: translateX(-50%);
  padding: 10px 16px; border-radius: var(--radius-full);
  background: var(--accent-solid); color: #fff; font-weight: 700; font-size: var(--fs-sm);
  box-shadow: var(--shadow-lg); pointer-events: none; white-space: nowrap;
}
.escape-hint--bloqueio { background: var(--risk-medium-solid); color: #111; }

/* Botão "Reportar bloqueio" (abaixo do zoom) */
.report-btn {
  position: absolute; z-index: 650; top: 92px; right: 10px;
  display: inline-flex; align-items: center; gap: 8px;
  min-height: 44px; padding: 0 14px; border-radius: var(--radius-full);
  background: var(--risk-medium-solid); color: #111; border: 2px solid rgba(0,0,0,.15);
  font-weight: 800; font-size: var(--fs-sm); box-shadow: var(--shadow-md);
}
.report-btn--on { background: var(--bg-card); color: var(--text-primary); border-color: var(--border); }

/* Bloqueios de rua no mapa */
:deep(.bloqueio-pin) { background: none; border: 0; }
:deep(.bloqueio) {
  display: grid; place-items: center; width: 34px; height: 34px; border-radius: 9px;
  background: var(--risk-medium-solid); color: #111; border: 3px solid #fff;
  box-shadow: 0 3px 10px rgba(0,0,0,.45); cursor: pointer; transition: transform var(--transition-fast);
}
:deep(.bloqueio-pin:hover .bloqueio), :deep(.bloqueio--on) { transform: scale(1.15); }
:deep(.bloqueio--on) { outline: 3px solid var(--accent); outline-offset: 2px; }
:deep(.bloqueio--novo) { border-style: dashed; animation: bloqueio-pulo .9s ease-in-out infinite alternate; }
@keyframes bloqueio-pulo { from { transform: translateY(0); } to { transform: translateY(-5px); } }
.sheet-info { font-size: var(--fs-sm); color: var(--text-secondary); display: flex; align-items: center; gap: 6px; }
.perigo { display: flex; flex-direction: column; gap: 6px; padding: 12px; margin-bottom: 6px; border-radius: var(--radius-lg); background: var(--risk-high-bg); border: 1px solid var(--risk-high); }
.perigo-titulo { display: flex; align-items: center; gap: 8px; color: var(--risk-high-text); font-size: var(--fs-md); }
.perigo-lista { list-style: none; padding: 0; margin: 4px 0 0; display: flex; flex-direction: column; gap: 6px; }
.perigo-item {
  width: 100%; min-height: 48px; padding: 8px 12px; border-radius: var(--radius-md);
  display: flex; align-items: center; justify-content: space-between; gap: 10px; text-align: left;
  background: var(--bg-card); color: var(--text-primary); border: 1px solid var(--border);
}
.perigo-item span { display: flex; flex-direction: column; }
.perigo-item small { color: var(--text-secondary); font-size: var(--fs-xs); }
.perigo-item:hover { border-color: var(--risk-high); transform: none; }

/* Cartão */
.sheet {
  position: absolute; z-index: 700;
  left: 14px; top: 72px; width: 380px; max-height: calc(100% - 86px); overflow-y: auto;
  display: flex; flex-direction: column; gap: 14px;
  padding: 18px; border-radius: var(--radius-2xl);
  background: var(--bg-card); border: 1px solid var(--border); box-shadow: var(--shadow-xl);
}
.sheet--danger { border-color: var(--risk-medium-solid); }
.sheet-state { display: flex; align-items: center; gap: 14px; }
.sheet-state--col { flex-direction: column; align-items: stretch; gap: 10px; text-align: left; }
.sheet-state strong { font-size: var(--fs-md); display: block; }
.sheet-state small { color: var(--text-secondary); font-size: var(--fs-sm); display: block; }
.sheet-ok { display: flex; align-items: center; gap: 12px; padding: 12px; border-radius: var(--radius-lg); background: var(--risk-low-bg); color: var(--risk-low-text); }
.sheet-ok small { color: var(--text-secondary); }

.sheet-head { display: flex; align-items: center; gap: 12px; }
.sheet-dest-icon { width: 44px; height: 44px; border-radius: 50%; flex-shrink: 0; display: grid; place-items: center; background: var(--risk-low-bg); color: var(--risk-low-text); }
.sheet-dest { display: flex; flex-direction: column; min-width: 0; }
.sheet-dest small { font-size: var(--fs-xs); color: var(--text-muted); font-weight: 700; text-transform: uppercase; letter-spacing: .05em; }
.sheet-dest strong { font-size: var(--fs-lg); line-height: 1.25; }
.sheet-metrics { display: flex; align-items: baseline; gap: 8px; font-size: var(--fs-md); color: var(--text-secondary); }
.sheet-metrics b { font-size: var(--fs-xl); color: var(--text-primary); font-weight: 800; margin-right: 2px; }
.sheet-metrics .dot { color: var(--text-dim); }
.sheet-warn { font-size: var(--fs-sm); color: var(--risk-medium-text); display: flex; align-items: center; gap: 6px; }
.sheet-warn--danger { color: var(--risk-high-text); font-weight: 700; }

.seg { display: grid; grid-template-columns: 1fr 1fr; border: 1px solid var(--border); border-radius: var(--radius-lg); overflow: hidden; }
.seg button { min-height: var(--tap); border-radius: 0; background: transparent; color: var(--text-secondary); font-size: var(--fs-sm); }
.seg button:hover:not(:disabled) { transform: none; background: var(--bg-elevated); }
.seg button + button { border-left: 1px solid var(--border); }
.seg button.on { background: var(--accent-soft); color: var(--accent); }

.more { border-top: 1px solid var(--border-light); padding-top: 10px; font-size: var(--fs-sm); }
.more summary { cursor: pointer; font-weight: 700; min-height: 32px; display: flex; align-items: center; color: var(--text-secondary); }
.more[open] summary { color: var(--text-primary); }
.more-body { display: flex; flex-direction: column; gap: 8px; padding-top: 6px; color: var(--text-secondary); line-height: 1.5; }
.more-body ul { padding-left: 18px; }
.more-links { display: flex; flex-wrap: wrap; gap: 6px 14px; }
.more-links a { color: var(--accent); font-weight: 600; }
.more-links small { width: 100%; color: var(--text-muted); }
.steps { padding: 6px 0 0 20px; display: flex; flex-direction: column; gap: 6px; color: var(--text-primary); }
.steps span { color: var(--text-muted); }

.sheet-note { font-size: var(--fs-xs); color: var(--text-muted); }

/* Navegação */
.nav-top, .nav-bottom {
  position: absolute; z-index: 800; left: 10px; right: 10px;
  display: flex; flex-direction: column; gap: 2px;
  padding: 10px 14px; border-radius: var(--radius-xl);
  box-shadow: var(--shadow-lg);
}
.nav-top { top: 10px; background: var(--accent-solid); color: #fff; }
/* No modo navegação o cartão do passo ocupa o topo: esconde o zoom e as dicas do mapa */
.escape--nav :deep(.leaflet-control-zoom), .escape--nav :deep(.leaflet-tooltip) { display: none; }
.nav-top--ok { background: var(--risk-low); }
.nav-row { display: flex; align-items: baseline; justify-content: space-between; gap: 8px; }
.nav-step { font-size: var(--fs-xs); font-weight: 700; opacity: .85; text-transform: uppercase; letter-spacing: .05em; }
.nav-instr { font-size: var(--fs-md); line-height: 1.25; font-weight: 800; }
.nav-dist { font-size: var(--fs-sm); font-weight: 800; }
.nav-next { font-size: var(--fs-xs); opacity: .85; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.nav-top--ok .nav-next { white-space: normal; }
.nav-bottom {
  bottom: calc(10px + env(safe-area-inset-bottom));
  flex-direction: row; align-items: center; gap: 10px;
  background: var(--bg-card); border: 1px solid var(--border);
}
.nav-info { flex: 1; min-width: 0; display: flex; flex-direction: column; }
.nav-remain { font-size: var(--fs-sm); color: var(--text-secondary); }
.nav-remain b { color: var(--text-primary); }
.nav-hint { font-size: var(--fs-xs); color: var(--text-muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.nav-icon {
  width: 40px; height: 40px; flex-shrink: 0; padding: 0; border-radius: 50%;
  display: grid; place-items: center;
  background: var(--accent-soft); color: var(--accent); border: 1px solid var(--border-accent);
}
.nav-end { flex-shrink: 0; min-height: 40px; }
@media (min-width: 760px) {
  .nav-top, .nav-bottom { left: 50%; right: auto; width: 380px; transform: translateX(-50%); }
}
.tone--alto { color: var(--risk-high-text); }
.tone--medio { color: var(--risk-medium-text); }
.spinner { width: 26px; height: 26px; flex-shrink: 0; border: 3px solid var(--border-accent); border-top-color: var(--accent); border-radius: 50%; animation: spin .8s linear infinite; }

:deep(.dest-pin span) {
  display: block; width: 28px; height: 28px; border-radius: 50%;
  background: var(--risk-low); border: 4px solid #fff; box-shadow: 0 2px 10px rgba(0,0,0,.4);
}
:deep(.leaflet-control-attribution) { font-size: 10px; }

/* Pontos de segurança da Defesa Civil */
:deep(.sp-pin) { background: none; border: 0; }
:deep(.sp) {
  display: grid; place-items: center; width: 34px; height: 34px; border-radius: 50%;
  background: var(--risk-low); color: #fff; border: 3px solid #fff; box-shadow: 0 3px 10px rgba(0,0,0,.45);
  cursor: pointer; transition: transform var(--transition-fast);
}
:deep(.sp-pin:hover .sp), :deep(.sp--on) { transform: scale(1.15); }
:deep(.sp--on) { outline: 3px solid var(--accent); outline-offset: 2px; }
:deep(.sp--destino) { width: 40px; height: 40px; box-shadow: 0 0 0 6px rgba(16, 185, 129, .3), 0 3px 10px rgba(0,0,0,.45); }
.seg-flag { background: var(--risk-low); }
.seg-info { font-size: var(--fs-sm); color: var(--text-secondary); line-height: 1.45; }
.seg-info b { color: var(--text-primary); }
.dc-badge {
  align-self: flex-start; display: inline-flex; align-items: center; gap: 5px; margin-top: 4px;
  padding: 3px 9px; border-radius: var(--radius-full);
  background: var(--risk-low-bg); color: var(--risk-low-text); font-size: var(--fs-xs); font-weight: 700;
}
.sheet-dest-sub { font-size: var(--fs-sm); color: var(--text-secondary); }
:deep(.origem-pin) { background: none; border: 0; }
:deep(.origem-pin span) {
  display: block; width: 22px; height: 22px; border-radius: 50%;
  background: var(--accent); border: 4px solid #fff; box-shadow: 0 0 0 6px rgba(59, 130, 246, .25), 0 2px 8px rgba(0,0,0,.45);
}

/* Bandeiras dos pontos de risco */
:deep(.flag-pin) { background: none; border: 0; }
:deep(.flag) {
  position: relative; display: grid; place-items: center;
  width: 36px; height: 36px; border-radius: 50% 50% 50% 0; transform: rotate(-45deg);
  background: var(--risk-low); color: #fff;
  border: 3px solid #fff; box-shadow: 0 3px 10px rgba(0,0,0,.45);
  cursor: pointer; transition: transform var(--transition-fast);
}
:deep(.flag svg) { transform: rotate(45deg); }
:deep(.flag--medio) { background: var(--risk-medium-solid); }
:deep(.flag--alto) { background: var(--risk-high); animation: flag-pulse 1.6s ease-out infinite; }
:deep(.flag--on) { transform: rotate(-45deg) scale(1.18); outline: 3px solid var(--accent); outline-offset: 2px; }
:deep(.flag-pin:hover .flag), :deep(.flag-pin:focus-visible .flag) { transform: rotate(-45deg) scale(1.12); }
@keyframes flag-pulse {
  0% { box-shadow: 0 0 0 0 rgba(220, 38, 38, .6), 0 3px 10px rgba(0,0,0,.45); }
  100% { box-shadow: 0 0 0 16px rgba(220, 38, 38, 0), 0 3px 10px rgba(0,0,0,.45); }
}

/* Cartão do ponto de risco */
.ponto-head { display: flex; align-items: flex-start; gap: 12px; }
.ponto-flag { width: 40px; height: 40px; flex-shrink: 0; border-radius: 50%; display: grid; place-items: center; color: #fff; background: var(--risk-low); }
.ponto-flag.flag--medio { background: var(--risk-medium-solid); }
.ponto-flag.flag--alto { background: var(--risk-high); }
.ponto-title { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.ponto-title small { font-size: var(--fs-xs); color: var(--text-muted); font-weight: 700; text-transform: uppercase; letter-spacing: .05em; }
.ponto-title strong { font-size: var(--fs-lg); line-height: 1.25; }
.ponto-title span { font-size: var(--fs-sm); color: var(--text-secondary); }
.ponto-close {
  width: 40px; height: 40px; flex-shrink: 0; border-radius: 50%; padding: 0;
  display: grid; place-items: center;
  background: var(--bg-elevated); color: var(--text-secondary); border: 1px solid var(--border);
}
.ponto-close:hover { color: var(--text-primary); }
.ponto-pill { align-self: flex-start; }
.ponto-more { align-self: center; font-size: var(--fs-sm); font-weight: 700; color: var(--accent); text-decoration: none; padding: 4px; }
.ponto-more:hover { text-decoration: underline; }
.pick { min-height: var(--tap); }
/* Mapa escuro sem chave de API: inverte as cores dos blocos do OpenStreetMap */
:global([data-theme='dark'] .escape .leaflet-tile-pane) { filter: invert(1) hue-rotate(180deg) brightness(.9) contrast(.9) saturate(.6); }

/* Celular: cartão vira gaveta inferior */
@media (max-width: 759px) {
  .escape { height: calc(100dvh - var(--landing-header-h)); }
  .sheet {
    left: 0; right: 0; top: auto; bottom: 0; width: auto;
    max-height: 55%;
    gap: 10px;
    border-radius: var(--radius-2xl) var(--radius-2xl) 0 0;
    border-bottom: 0;
    padding: 12px 16px calc(16px + env(safe-area-inset-bottom));
  }
  .sheet--ponto { max-height: 72%; }
  .escape-hint { top: 146px; }
  .sheet-dest-icon { width: 36px; height: 36px; }
  .sheet-dest strong { font-size: var(--fs-md); }
  .sheet-metrics b { font-size: var(--fs-lg); }
  .more { padding-top: 4px; }
  .sheet::before { content: ''; align-self: center; width: 40px; height: 4px; border-radius: 4px; background: var(--border); flex-shrink: 0; }
}
@media (prefers-reduced-motion: reduce) { .spinner, :deep(.flag--alto), :deep(.bloqueio--novo) { animation: none; } }
</style>
