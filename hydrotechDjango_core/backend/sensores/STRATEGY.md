# Strategy na previsão do HydroTech

O endpoint mantém o formato de resposta anterior. A mudança separa os algoritmos
da view por meio de um contrato comum, sem criar tabelas ou migrações.

## Participantes

- **Strategy:** `EstrategiaPrevisao`, classe abstrata com a operação `prever`.
- **Concrete Strategies:** `PrevisaoLocal` e `PrevisaoGemini`.
- **Context:** `ContextoPrevisao`, que recebe a estratégia por composição.
- **Cliente:** a view prepara sensor, ponto e classificação e delega ao contexto.

`criar_contexto_previsao()` seleciona Gemini quando `GEMINI_API_KEY` está
configurada. Sem chave, seleciona a previsão local. O Gemini reutiliza o cálculo
local para preservar os dados de referência e valida a resposta do provedor.
Falhas esperadas geram `PrevisaoIndisponivel`; o contexto executa a estratégia
local de reserva. Erros inesperados do contexto não são silenciosamente ocultados.

## Por que é Strategy?

O contexto depende de uma operação comum, não dos detalhes de cada algoritmo.
Pode receber outra implementação de `EstrategiaPrevisao` sem alterar sua execução.
O teste `test_contexto_aceita_estrategia_alternativa` demonstra essa substituição.
O fallback é uma política adicional do contexto, não a definição do padrão.

## Para explicar em aula

“Antes, a view concentrava a chamada ao Gemini e a resposta de reserva.
Agora, cada estratégia encapsula seu comportamento. O contexto recebe uma
estratégia e chama a mesma operação `prever`. Isso demonstra polimorfismo por
um contrato comum e composição entre o contexto e o algoritmo.”

Os testes de sensores cobrem o endpoint e os cenários anteriores. Os testes em
`test_strategy.py` verificam seleção, delegação, substituição e fallback.
