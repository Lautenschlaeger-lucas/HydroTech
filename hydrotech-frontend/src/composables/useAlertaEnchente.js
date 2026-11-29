/**
 * Qual aviso de enchente mostrar no topo das páginas e no botão flutuante.
 *
 * - Usuário comum logado: só os pontos FAVORITOS dele que estão em perigo
 *   (se nenhum favorito está em perigo, não mostra nada).
 * - Visitante (e Defesa Civil): só a QUANTIDADE de rios em risco, com link
 *   para o mapa, onde aparecem quais são.
 */
import { computed } from 'vue'
import { useNiveis } from './useNiveis'
import { useFavoritos } from './useFavoritos'

export function useAlertaEnchente() {
  const { pontosEmAlerta } = useNiveis()
  const { favs, isLoggedIn, isDefesaCivil } = useFavoritos()

  const usuarioComum = computed(() => isLoggedIn.value && !isDefesaCivil.value)
  const favoritosEmPerigo = computed(() => usuarioComum.value ? pontosEmAlerta.value.filter(p => favs.value.has(p.id)) : [])
  const riosEmPerigo = computed(() => new Set(pontosEmAlerta.value.map(p => p.rioId)).size)

  const alerta = computed(() => {
    if (usuarioComum.value) {
      const lista = favoritosEmPerigo.value
      if (!lista.length) return null
      const p = lista[0]
      return {
        tipo: 'favorito',
        titulo: lista.length > 1 ? `Perigo de enchente em ${lista.length} favoritos` : 'Perigo de enchente',
        texto: `${p.descricao} · ${p.rioNome}`,
        cta: 'Rota de fuga',
        curto: 'Perigo · Rota de fuga',
        link: { path: '/rota-de-fuga', query: { ponto: p.id } },
      }
    }
    const n = riosEmPerigo.value
    if (!n) return null
    return {
      tipo: 'contagem',
      titulo: n === 1 ? '1 rio em risco de alagamento' : `${n} rios em risco de alagamento`,
      texto: '',
      cta: 'Ver no mapa',
      curto: n === 1 ? '1 rio em risco · Mapa' : `${n} rios em risco · Mapa`,
      link: { path: '/rota-de-fuga', query: { perigo: 1 } },
    }
  })

  return { alerta }
}
