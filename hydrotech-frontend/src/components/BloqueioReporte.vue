<template>
  <form class="bq" @submit.prevent="enviar">
    <div class="bq-head">
      <span class="bq-icon" aria-hidden="true"><BloqueioIcone :size="22" /></span>
      <div class="bq-title">
        <small>Reportar bloqueio</small>
        <strong>O que está bloqueando a rua?</strong>
      </div>
      <button class="bq-close" type="button" aria-label="Cancelar" @click="$emit('cancelar')">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><path d="M18 6 6 18M6 6l12 12" /></svg>
      </button>
    </div>

    <div class="bq-tipos" role="radiogroup" aria-label="Tipo de bloqueio">
      <button v-for="t in TIPOS_BLOQUEIO" :key="t.valor" type="button" role="radio"
        :aria-checked="tipo === t.valor" :class="{ on: tipo === t.valor }" @click="tipo = t.valor">
        {{ t.rotulo }}
      </button>
    </div>

    <label class="bq-label">
      Detalhe (opcional)
      <input v-model="descricao" type="text" maxlength="200" placeholder="Ex.: água na altura do joelho" />
    </label>

    <p v-if="erro" class="bq-erro" role="alert">{{ erro }}</p>

    <button class="btn btn--primary btn--block" type="submit" :disabled="enviando">
      {{ enviando ? 'Enviando…' : 'Enviar reporte' }}
    </button>
    <p class="bq-note">Toque em outro lugar do mapa para ajustar o local. O bloqueio fica no mapa por 3 horas, ou até avisarem que liberou.</p>
  </form>
</template>

<script setup>
import { ref } from 'vue'
import BloqueioIcone from './BloqueioIcone.vue'
import { TIPOS_BLOQUEIO, useBloqueios } from '@/composables/useBloqueios'

const props = defineProps({ local: { type: Object, required: true } })
const emit = defineEmits(['cancelar', 'enviado'])
const { reportar } = useBloqueios()

const tipo = ref('alagamento')
const descricao = ref('')
const enviando = ref(false)
const erro = ref('')

async function enviar() {
  enviando.value = true
  erro.value = ''
  const r = await reportar({ latitude: props.local.lat, longitude: props.local.lng, tipo: tipo.value, descricao: descricao.value })
  enviando.value = false
  if (r.ok) emit('enviado', r)
  else erro.value = r.erro
}
</script>

<style scoped>
.bq { display: flex; flex-direction: column; gap: 12px; }
.bq-head { display: flex; align-items: flex-start; gap: 12px; }
.bq-icon { width: 40px; height: 40px; flex-shrink: 0; border-radius: 10px; display: grid; place-items: center; background: var(--risk-medium-solid); color: #111; }
.bq-title { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.bq-title small { font-size: var(--fs-xs); color: var(--text-muted); font-weight: 700; text-transform: uppercase; letter-spacing: .05em; }
.bq-title strong { font-size: var(--fs-lg); line-height: 1.25; }
.bq-close { width: 40px; height: 40px; flex-shrink: 0; border-radius: 50%; padding: 0; display: grid; place-items: center; background: var(--bg-elevated); color: var(--text-secondary); border: 1px solid var(--border); }
.bq-tipos { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.bq-tipos button {
  min-height: 44px; padding: 8px 10px; border-radius: var(--radius-lg);
  background: var(--bg-elevated); color: var(--text-secondary); border: 1px solid var(--border);
  font-size: var(--fs-sm); font-weight: 600;
}
.bq-tipos button.on { background: var(--accent-soft); color: var(--accent); border-color: var(--border-accent); }
.bq-label { display: flex; flex-direction: column; gap: 6px; font-size: var(--fs-sm); color: var(--text-secondary); font-weight: 600; }
.bq-label input { min-height: 44px; }
.bq-erro { font-size: var(--fs-sm); color: var(--risk-high-text); font-weight: 600; }
.bq-note { font-size: var(--fs-xs); color: var(--text-muted); line-height: 1.45; }
</style>
