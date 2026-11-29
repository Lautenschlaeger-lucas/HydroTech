/**
 * Ações que exigem conta (reportar bloqueio, favoritar, receber alertas).
 * Visitantes só visualizam; ao tentar interagir, vão para o login e voltam
 * para a mesma página depois de entrar ou criar a conta.
 */

/** Só aceita caminhos internos (evita redirecionar para outro site). */
export function destinoSeguro(valor, padrao = '/') {
  const v = Array.isArray(valor) ? valor[0] : valor
  return typeof v === 'string' && v.startsWith('/') && !v.startsWith('//') ? v : padrao
}

/** Link para login/cadastro que traz a pessoa de volta para `voltar`. */
export const linkConta = (caminho, voltar) => ({ path: caminho, query: voltar ? { voltar } : {} })

export const estaLogado = () => !!localStorage.getItem('user_token')
