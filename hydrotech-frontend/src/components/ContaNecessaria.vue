<template>
  <div class="cn" :class="{ 'cn--compacto': compacto }">
    <div v-if="!compacto" class="cn-head">
      <span class="cn-icon" aria-hidden="true">
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="11" width="16" height="10" rx="2" /><path d="M8 11V7a4 4 0 0 1 8 0v4" /></svg>
      </span>
      <div class="cn-title">
        <strong>{{ titulo }}</strong>
        <span>Visitantes podem ver os rios e o mapa. Para interagir, entre na sua conta.</span>
      </div>
      <button v-if="fechavel" class="cn-close" type="button" aria-label="Fechar" @click="$emit('fechar')">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><path d="M18 6 6 18M6 6l12 12" /></svg>
      </button>
    </div>
    <p v-else class="cn-text">{{ titulo }}</p>
    <div class="cn-actions">
      <router-link :to="linkConta('/login', voltar)" class="btn btn--primary">Entrar</router-link>
      <router-link :to="linkConta('/registro', voltar)" class="btn btn--ghost">Criar conta</router-link>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { linkConta } from '@/composables/exigirConta'

defineProps({
  titulo: { type: String, default: 'Crie uma conta para participar' },
  compacto: { type: Boolean, default: false },
  fechavel: { type: Boolean, default: false },
})
defineEmits(['fechar'])

const route = useRoute()
const voltar = computed(() => route.fullPath)
</script>

<style scoped>
.cn { display: flex; flex-direction: column; gap: 12px; }
.cn-head { display: flex; align-items: flex-start; gap: 12px; }
.cn-icon { width: 40px; height: 40px; flex-shrink: 0; border-radius: 50%; display: grid; place-items: center; background: var(--accent-soft); color: var(--accent); }
.cn-title { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 4px; }
.cn-title strong { font-size: var(--fs-lg); line-height: 1.25; }
.cn-title span { font-size: var(--fs-sm); color: var(--text-secondary); line-height: 1.45; }
.cn-close { width: 40px; height: 40px; flex-shrink: 0; border-radius: 50%; padding: 0; display: grid; place-items: center; background: var(--bg-elevated); color: var(--text-secondary); border: 1px solid var(--border); }
.cn-text { font-size: var(--fs-sm); color: var(--text-secondary); }
.cn-actions { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.cn-actions .btn {
  min-height: 44px; padding: 0 12px; text-decoration: none;
  display: inline-flex; align-items: center; justify-content: center; text-align: center; white-space: nowrap;
}
</style>
