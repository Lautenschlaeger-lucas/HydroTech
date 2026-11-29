/**
 * Bloqueios de rua informados pela população (estilo Waze).
 * Todos veem; só quem tem conta reporta, confirma ou avisa que liberou.
 * O servidor devolve `meu_voto` ('reportou' | 'confirmar' | 'liberar' | null) para a conta logada.
 */
import { ref } from 'vue'
import api from '@/services/api'

export const TIPOS_BLOQUEIO = [
  { valor: 'alagamento', rotulo: 'Rua alagada' },
  { valor: 'arvore', rotulo: 'Árvore caída' },
  { valor: 'deslizamento', rotulo: 'Deslizamento' },
  { valor: 'acidente', rotulo: 'Acidente' },
  { valor: 'obra', rotulo: 'Obra ou interdição' },
  { valor: 'outro', rotulo: 'Outro' },
]

const bloqueios = ref([])
const erroBloqueios = ref('')

/** Mensagem do servidor ou uma genérica, sem quebrar a tela. */
function mensagemDeErro(e, padrao) {
  const s = e?.response?.status
  if (s === 401) return 'Sua sessão expirou. Entre de novo para continuar.'
  if (s === 429) return 'Muitos reportes seguidos. Aguarde um pouco e tente de novo.'
  const d = e?.response?.data
  if (d && typeof d === 'object') {
    const primeira = d.detail || Object.values(d).flat()[0]
    if (typeof primeira === 'string') return primeira
  }
  return padrao
}

async function carregarBloqueios() {
  try {
    const res = await api.getBloqueios()
    bloqueios.value = Array.isArray(res.data) ? res.data : res.data.results || []
    erroBloqueios.value = ''
  } catch (e) {
    // Sem bloqueios a tela continua funcionando; só avisa
    erroBloqueios.value = 'Não foi possível carregar os bloqueios de rua agora.'
    console.error('Erro ao carregar bloqueios:', e)
  }
}

async function reportar({ latitude, longitude, tipo, descricao }) {
  try {
    const res = await api.reportarBloqueio({ latitude, longitude, tipo, descricao })
    await carregarBloqueios()
    return { ok: true, juntou: res.status === 200, bloqueio: res.data }
  } catch (e) {
    return { ok: false, erro: mensagemDeErro(e, 'Não foi possível enviar o reporte. Tente de novo.') }
  }
}

async function votar(id, voto) {
  try {
    const res = voto === 'confirmar' ? await api.confirmarBloqueio(id) : await api.liberarBloqueio(id)
    await carregarBloqueios()
    return { ok: true, removido: !!res.data?.removido }
  } catch (e) {
    if (e?.response?.status === 404) { await carregarBloqueios(); return { ok: true, removido: true } }
    return { ok: false, erro: mensagemDeErro(e, 'Não foi possível registrar agora. Tente de novo.') }
  }
}

export function tempoDesde(iso) {
  const min = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 60000))
  if (min < 1) return 'agora mesmo'
  if (min < 60) return `há ${min} min`
  const h = Math.floor(min / 60)
  return `há ${h} h${min % 60 ? ` ${min % 60} min` : ''}`
}

export function useBloqueios() {
  return { bloqueios, erroBloqueios, carregarBloqueios, reportar, votar }
}
