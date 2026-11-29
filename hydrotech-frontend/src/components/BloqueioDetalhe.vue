<template>
  <div class="bd">
    <div class="bd-head">
      <span class="bd-icon" aria-hidden="true"><BloqueioIcone :size="22" /></span>
      <div class="bd-title">
        <small>Bloqueio informado {{ tempoDesde(bloqueio.criado_em) }}</small>
        <strong>{{ bloqueio.tipo_rotulo }}</strong>
        <span v-if="bloqueio.confirmacoes">Confirmado por mais {{ bloqueio.confirmacoes }} {{ bloqueio.confirmacoes === 1 ? 'pessoa' : 'pessoas' }}</span>
      </div>
      <button class="bd-close" type="button" aria-label="Fechar" @click="$emit('fechar')">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><path d="M18 6 6 18M6 6l12 12" /></svg>
      </button>
    </div>

    <p v-if="bloqueio.descricao" class="bd-desc">“{{ bloqueio.descricao }}”</p>
    <p class="bd-info">A rota de fuga evita esta rua enquanto o bloqueio estiver ativo.</p>

    <!-- Visitante: só visualiza -->
    <ContaNecessaria v-if="!isLoggedIn" compacto titulo="Entre na sua conta para confirmar ou avisar que a rua liberou." />

    <template v-else>
      <p v-if="votoAqui === 'confirmar' || votoAqui === 'liberar'" class="bd-ok" role="status">
        {{ votoAqui === 'confirmar' ? 'Obrigado! Você confirmou este bloqueio.' : 'Obrigado! Seu aviso de que liberou foi registrado.' }}
      </p>
      <p v-else-if="votoAqui === 'reportou'" class="bd-ok" role="status">Você reportou este bloqueio. Avise quando a rua liberar.</p>

      <div v-if="!votoAqui" class="bd-actions">
        <button class="btn btn--ghost" type="button" :disabled="ocupado" @click="enviar('confirmar')">Ainda está bloqueado</button>
        <button class="btn btn--primary" type="button" :disabled="ocupado" @click="enviar('liberar')">
          {{ isDefesaCivil ? 'Remover bloqueio' : 'Já liberou' }}
        </button>
      </div>
      <button v-else-if="votoAqui === 'reportou' || isDefesaCivil" class="btn btn--primary btn--block" type="button" :disabled="ocupado" @click="enviar('liberar')">
        {{ isDefesaCivil ? 'Remover bloqueio' : 'A rua já liberou' }}
      </button>
    </template>
    <p v-if="erro" class="bd-erro" role="alert">{{ erro }}</p>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import BloqueioIcone from './BloqueioIcone.vue'
import ContaNecessaria from './ContaNecessaria.vue'
import { tempoDesde, useBloqueios } from '@/composables/useBloqueios'
import { useFavoritos } from '@/composables/useFavoritos'

const props = defineProps({ bloqueio: { type: Object, required: true } })
const emit = defineEmits(['fechar', 'removido', 'votou'])
const { votar } = useBloqueios()
const { isDefesaCivil, isLoggedIn } = useFavoritos()

const ocupado = ref(false)
const erro = ref('')
const votoAqui = computed(() => props.bloqueio.meu_voto)

async function enviar(voto) {
  ocupado.value = true
  erro.value = ''
  const r = await votar(props.bloqueio.id, voto)
  ocupado.value = false
  if (!r.ok) { erro.value = r.erro; return }
  emit('votou', voto)
  if (r.removido) emit('removido')
}
</script>

<style scoped>
.bd { display: flex; flex-direction: column; gap: 12px; }
.bd-head { display: flex; align-items: flex-start; gap: 12px; }
.bd-icon { width: 40px; height: 40px; flex-shrink: 0; border-radius: 10px; display: grid; place-items: center; background: var(--risk-medium-solid); color: #111; }
.bd-title { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.bd-title small { font-size: var(--fs-xs); color: var(--text-muted); font-weight: 700; text-transform: uppercase; letter-spacing: .05em; }
.bd-title strong { font-size: var(--fs-lg); line-height: 1.25; }
.bd-title span { font-size: var(--fs-sm); color: var(--text-secondary); }
.bd-close { width: 40px; height: 40px; flex-shrink: 0; border-radius: 50%; padding: 0; display: grid; place-items: center; background: var(--bg-elevated); color: var(--text-secondary); border: 1px solid var(--border); }
.bd-desc { font-size: var(--fs-md); color: var(--text-primary); }
.bd-info { font-size: var(--fs-sm); color: var(--text-secondary); }
.bd-actions { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.bd-actions .btn { min-height: 48px; }
.bd-ok { padding: 10px 12px; border-radius: var(--radius-lg); background: var(--risk-low-bg); color: var(--risk-low-text); font-size: var(--fs-sm); font-weight: 600; }
.bd-erro { font-size: var(--fs-sm); color: var(--risk-high-text); font-weight: 600; }
</style>
