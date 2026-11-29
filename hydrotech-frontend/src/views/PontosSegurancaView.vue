<template>
  <div class="ps">
    <header class="ps-header">
      <p class="ps-label">Rota de fuga</p>
      <h1 class="ps-title">Pontos de Segurança</h1>
      <p class="ps-sub">Locais seguros definidos pela Defesa Civil. A rota de fuga leva sempre ao ponto ativo mais próximo de quem está na área de risco.</p>
    </header>

    <div class="ps-grid">
      <!-- Mapa: clique para posicionar -->
      <section class="ps-card ps-map-card">
        <div class="ps-map-head">
          <strong>{{ form.id ? 'Mova o marcador para ajustar' : 'Clique no mapa para marcar o local' }}</strong>
          <span class="ps-legend">
            <i class="lg lg--ativo"></i> Ativo <i class="lg lg--inativo"></i> Desativado <i class="lg lg--risco"></i> Área de risco
          </span>
        </div>
        <div ref="mapaEl" class="ps-map" aria-label="Mapa para posicionar o ponto de segurança"></div>
      </section>

      <!-- Formulário -->
      <form class="ps-card ps-form" @submit.prevent="salvar">
        <h2>{{ form.id ? 'Editar ponto de segurança' : 'Novo ponto de segurança' }}</h2>

        <label>Nome
          <input v-model="form.nome" maxlength="120" placeholder="Ex.: Escola Estadual Jardim Alto" required />
        </label>

        <label>Tipo
          <select v-model="form.tipo">
            <option v-for="t in TIPOS" :key="t.valor" :value="t.valor">{{ t.rotulo }}</option>
          </select>
        </label>

        <label>Endereço (opcional)
          <input v-model="form.endereco" maxlength="200" placeholder="Rua, número, bairro" />
        </label>

        <div class="ps-row">
          <label>Capacidade (opcional)
            <input v-model="form.capacidade" type="number" min="0" step="1" placeholder="Pessoas" />
          </label>
          <label class="ps-check">
            <input v-model="form.ativo" type="checkbox" />
            Ativo (usado pela rota)
          </label>
        </div>

        <label>Instruções para quem chega (opcional)
          <input v-model="form.instrucoes" maxlength="300" placeholder="Ex.: entrada pelo portão lateral" />
        </label>

        <p class="ps-coord" :class="{ 'ps-coord--vazio': !temLocal }">
          <template v-if="temLocal">Local: {{ form.latitude.toFixed(5) }}, {{ form.longitude.toFixed(5) }}</template>
          <template v-else>Nenhum local marcado ainda. Clique no mapa.</template>
        </p>
        <p v-if="dentroDoRisco" class="ps-alerta" role="alert">
          Este local fica dentro de uma área de risco ({{ dentroDoRisco }}). A rota de fuga não vai usá-lo como destino.
        </p>

        <div class="ps-actions">
          <button class="btn btn--primary" type="submit" :disabled="salvando">{{ salvando ? 'Salvando…' : form.id ? 'Salvar alterações' : 'Cadastrar ponto' }}</button>
          <button v-if="form.id || temLocal" class="btn btn--ghost" type="button" @click="limpar">Cancelar</button>
        </div>
      </form>
    </div>

    <!-- Lista -->
    <section class="ps-card">
      <div class="ps-list-head">
        <h2>Pontos cadastrados</h2>
        <span class="ps-count">{{ ativos }} ativo{{ ativos === 1 ? '' : 's' }} de {{ pontos.length }}</span>
      </div>
      <p v-if="carregando" class="ps-empty">Carregando…</p>
      <p v-else-if="!pontos.length" class="ps-empty">Nenhum ponto de segurança cadastrado. Sem eles, a rota de fuga leva a um local mais alto estimado.</p>
      <ul v-else class="ps-list">
        <li v-for="p in pontos" :key="p.id" class="ps-item" :class="{ 'ps-item--off': !p.ativo, 'ps-item--on': p.id === form.id }">
          <span class="ps-item-icon"><SegurancaIcone :size="20" /></span>
          <div class="ps-item-info">
            <strong>{{ p.nome }}</strong>
            <small>{{ p.tipo_rotulo }}<template v-if="p.capacidade"> · {{ p.capacidade }} pessoas</template><template v-if="p.endereco"> · {{ p.endereco }}</template></small>
          </div>
          <span class="ps-status" :class="p.ativo ? 'ps-status--on' : 'ps-status--off'">{{ p.ativo ? 'Ativo' : 'Desativado' }}</span>
          <div class="ps-item-actions">
            <button class="btn btn--ghost btn--sm" type="button" @click="editar(p)">Editar</button>
            <button class="btn btn--ghost btn--sm" type="button" @click="alternarAtivo(p)">{{ p.ativo ? 'Desativar' : 'Ativar' }}</button>
            <button class="btn btn--ghost btn--sm ps-del" type="button" @click="excluir(p)">Excluir</button>
          </div>
        </li>
      </ul>
    </section>

    <ConfirmModal ref="confirmRef" />
  </div>
</template>

<script setup>
import { computed, inject, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import api from '@/services/api'
import { destruirMapa } from '@/composables/mapa'
import ConfirmModal from '@/components/ConfirmModal.vue'
import SegurancaIcone from '@/components/SegurancaIcone.vue'

const TIPOS = [
  { valor: 'abrigo', rotulo: 'Abrigo' },
  { valor: 'ponto_encontro', rotulo: 'Ponto de encontro' },
  { valor: 'area_elevada', rotulo: 'Área elevada' },
  { valor: 'outro', rotulo: 'Outro local seguro' },
]
const vazio = () => ({ id: null, nome: '', tipo: 'ponto_encontro', endereco: '', capacidade: '', instrucoes: '', ativo: true, latitude: null, longitude: null })

const toast = inject('toast', null)
const confirmRef = ref(null)
const mapaEl = ref(null)
const pontos = ref([])
const zonas = ref([])
const form = ref(vazio())
const carregando = ref(true)
const salvando = ref(false)

const serviceUrl = (import.meta.env.VITE_ROTA_API_URL || import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000').replace(/\/$/, '')
const temLocal = computed(() => Number.isFinite(form.value.latitude) && Number.isFinite(form.value.longitude))
const ativos = computed(() => pontos.value.filter(p => p.ativo).length)
const dentroDoRisco = computed(() => {
  if (!temLocal.value || !map) return ''
  const z = zonas.value.find(z => map.distance([form.value.latitude, form.value.longitude], [Number(z.lat), Number(z.lng)]) <= (Number(z.raio_m) || 300))
  return z ? z.descricao : ''
})

let map, camadaPontos, marcador

const icone = (ativo, aberto) => L.divIcon({
  className: 'seg-pin',
  html: `<span class="seg${ativo ? '' : ' seg--off'}${aberto ? ' seg--on' : ''}"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/></svg></span>`,
  iconSize: [34, 34], iconAnchor: [17, 17],
})

function desenhar() {
  if (!map) return
  camadaPontos.clearLayers()
  for (const z of zonas.value) {
    L.circle([Number(z.lat), Number(z.lng)], { radius: Number(z.raio_m) || 300, color: '#DC2626', weight: 1, fillOpacity: 0.12, interactive: false }).addTo(camadaPontos)
  }
  for (const p of pontos.value) {
    if (p.id === form.value.id) continue // o que está sendo editado aparece como marcador arrastável
    L.marker([p.latitude, p.longitude], { icon: icone(p.ativo), title: p.nome })
      .bindTooltip(p.nome).on('click', () => editar(p)).addTo(camadaPontos)
  }
}

function marcar(lat, lng) {
  form.value.latitude = lat
  form.value.longitude = lng
  if (marcador) marcador.setLatLng([lat, lng])
  else {
    marcador = L.marker([lat, lng], { icon: icone(true, true), draggable: true, zIndexOffset: 1000 }).addTo(map)
    marcador.on('dragend', () => { const p = marcador.getLatLng(); form.value.latitude = p.lat; form.value.longitude = p.lng })
  }
}

function limpar() {
  form.value = vazio()
  marcador?.remove()
  marcador = null
  desenhar()
}

function editar(p) {
  form.value = { ...vazio(), ...p, capacidade: p.capacidade ?? '' }
  marcar(p.latitude, p.longitude)
  map?.setView([p.latitude, p.longitude], Math.max(map.getZoom(), 15))
  desenhar()
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

async function carregar() {
  try {
    const res = await api.getPontosSeguranca()
    pontos.value = Array.isArray(res.data) ? res.data : res.data.results || []
  } catch {
    toast?.error('Erro', 'Não foi possível carregar os pontos de segurança.')
  } finally {
    carregando.value = false
  }
}

async function carregarZonas() {
  try {
    const r = await fetch(`${serviceUrl}/zonas-risco`)
    if (r.ok) zonas.value = await r.json()
  } catch { /* sem zonas o cadastro continua funcionando */ }
}

function mensagemErro(e) {
  const d = e?.response?.data
  if (d && typeof d === 'object') {
    const v = d.detail || Object.values(d).flat()[0]
    if (typeof v === 'string') return v
  }
  return 'Não foi possível salvar. Tente de novo.'
}

async function salvar() {
  if (!form.value.nome.trim()) return toast?.warning('Falta o nome', 'Informe o nome do ponto de segurança.')
  if (!temLocal.value) return toast?.warning('Falta o local', 'Clique no mapa para marcar onde fica o ponto.')
  const dados = {
    nome: form.value.nome, tipo: form.value.tipo, endereco: form.value.endereco, instrucoes: form.value.instrucoes,
    ativo: form.value.ativo, latitude: form.value.latitude, longitude: form.value.longitude,
    capacidade: form.value.capacidade === '' || form.value.capacidade == null ? null : Number(form.value.capacidade),
  }
  salvando.value = true
  try {
    if (form.value.id) await api.updatePontoSeguranca(form.value.id, dados)
    else await api.createPontoSeguranca(dados)
    toast?.success(form.value.id ? 'Ponto atualizado' : 'Ponto cadastrado', 'A rota de fuga já considera esta mudança.')
    limpar()
    await carregar()
    desenhar()
  } catch (e) {
    toast?.error('Erro ao salvar', mensagemErro(e))
  } finally {
    salvando.value = false
  }
}

async function alternarAtivo(p) {
  try {
    await api.updatePontoSeguranca(p.id, { ativo: !p.ativo })
    await carregar()
    desenhar()
  } catch (e) {
    toast?.error('Erro', mensagemErro(e))
  }
}

async function excluir(p) {
  const ok = await confirmRef.value?.show({ title: 'Excluir ponto de segurança', message: `Excluir "${p.nome}"? A rota de fuga deixa de levar até ele. Para tirar só por um tempo, use "Desativar".` })
  if (!ok) return
  try {
    await api.deletePontoSeguranca(p.id)
    if (form.value.id === p.id) limpar()
    await carregar()
    desenhar()
    toast?.success('Ponto excluído', p.nome)
  } catch (e) {
    toast?.error('Erro', mensagemErro(e))
  }
}

watch([pontos, zonas], desenhar)

onMounted(async () => {
  await nextTick()
  map = L.map(mapaEl.value).setView([-22.357, -47.384], 13)
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
  }).addTo(map)
  camadaPontos = L.layerGroup().addTo(map)
  map.on('click', e => marcar(e.latlng.lat, e.latlng.lng))
  await Promise.all([carregar(), carregarZonas()])
  const todos = [...pontos.value.map(p => [p.latitude, p.longitude]), ...zonas.value.map(z => [Number(z.lat), Number(z.lng)])]
  if (todos.length) map.fitBounds(todos, { padding: [40, 40], maxZoom: 15 })
})

onUnmounted(() => { destruirMapa(map); map = null; marcador = null })
</script>

<style scoped>
.ps { display: flex; flex-direction: column; gap: 20px; }
.ps-label { font-size: var(--fs-xs); font-weight: 700; text-transform: uppercase; letter-spacing: .06em; color: var(--accent); }
.ps-title { font-size: var(--fs-xl); font-weight: 800; margin: 4px 0; }
.ps-sub { color: var(--text-secondary); font-size: var(--fs-sm); max-width: 720px; }

.ps-grid { display: grid; grid-template-columns: minmax(0, 1.6fr) minmax(300px, 1fr); gap: 20px; }
.ps-card { background: var(--bg-card); border: 1px solid var(--border); border-radius: var(--radius-xl); padding: 18px; }
.ps-map-card { display: flex; flex-direction: column; gap: 10px; }
.ps-map-head { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 8px; font-size: var(--fs-sm); }
.ps-legend { display: inline-flex; align-items: center; gap: 6px; color: var(--text-secondary); font-size: var(--fs-xs); }
.lg { display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-left: 6px; }
.lg--ativo { background: var(--risk-low); }
.lg--inativo { background: var(--text-muted); }
.lg--risco { background: rgba(220, 38, 38, .5); border-radius: 50%; }
.ps-map { height: 460px; border-radius: var(--radius-lg); overflow: hidden; cursor: crosshair; }
:global([data-theme='dark'] .ps-map .leaflet-tile-pane) { filter: invert(1) hue-rotate(180deg) brightness(.9) contrast(.9) saturate(.6); }

.ps-form { display: flex; flex-direction: column; gap: 12px; }
.ps-form h2 { font-size: var(--fs-lg); }
.ps-form label { display: flex; flex-direction: column; gap: 6px; font-size: var(--fs-sm); color: var(--text-secondary); font-weight: 600; }
.ps-row { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; align-items: end; }
.ps-form .ps-check { flex-direction: row; align-items: center; gap: 8px; min-height: 44px; color: var(--text-primary); }
.ps-check input { width: 18px; height: 18px; }
.ps-coord { font-size: var(--fs-sm); color: var(--risk-low-text); font-weight: 600; }
.ps-coord--vazio { color: var(--text-muted); font-weight: 500; }
.ps-alerta { padding: 10px 12px; border-radius: var(--radius-lg); background: var(--risk-high-bg); color: var(--risk-high-text); font-size: var(--fs-sm); font-weight: 600; }
.ps-actions { display: flex; gap: 8px; flex-wrap: wrap; }

.ps-list-head { display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 10px; }
.ps-list-head h2 { font-size: var(--fs-lg); }
.ps-count { font-size: var(--fs-sm); color: var(--text-muted); }
.ps-empty { color: var(--text-secondary); font-size: var(--fs-sm); padding: 8px 0; }
.ps-list { list-style: none; display: flex; flex-direction: column; gap: 8px; padding: 0; }
.ps-item { display: flex; align-items: center; gap: 12px; padding: 12px; border-radius: var(--radius-lg); border: 1px solid var(--border-light); background: var(--bg-secondary); }
.ps-item--on { border-color: var(--border-accent); }
.ps-item--off { opacity: .7; }
.ps-item-icon { width: 38px; height: 38px; flex-shrink: 0; border-radius: 50%; display: grid; place-items: center; background: var(--risk-low-bg); color: var(--risk-low-text); }
.ps-item--off .ps-item-icon { background: var(--bg-elevated); color: var(--text-muted); }
.ps-item-info { flex: 1; min-width: 0; display: flex; flex-direction: column; }
.ps-item-info small { color: var(--text-secondary); font-size: var(--fs-xs); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ps-status { font-size: var(--fs-xs); font-weight: 700; padding: 4px 10px; border-radius: var(--radius-full); }
.ps-status--on { background: var(--risk-low-bg); color: var(--risk-low-text); }
.ps-status--off { background: var(--bg-elevated); color: var(--text-muted); }
.ps-item-actions { display: flex; gap: 6px; }
.ps-del { color: var(--risk-high-text); }

:deep(.seg-pin) { background: none; border: 0; }
:deep(.seg) {
  display: grid; place-items: center; width: 34px; height: 34px; border-radius: 50%;
  background: var(--risk-low); color: #fff; border: 3px solid #fff; box-shadow: 0 3px 10px rgba(0,0,0,.45);
}
:deep(.seg--off) { background: #64748B; }
:deep(.seg--on) { outline: 3px solid var(--accent); outline-offset: 2px; cursor: grab; }

@media (max-width: 960px) {
  .ps-grid { grid-template-columns: 1fr; }
  .ps-map { height: 340px; }
  .ps-item { flex-wrap: wrap; }
  .ps-item-actions { width: 100%; }
}
</style>
