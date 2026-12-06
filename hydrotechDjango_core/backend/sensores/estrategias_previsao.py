"""Strategy: algoritmos de previsão intercambiáveis e fallback explícito."""
from abc import ABC, abstractmethod
import json
import logging
import os
import requests
from .previsao import prever_sensor

logger = logging.getLogger(__name__)

class PrevisaoIndisponivel(Exception):
    """Falha esperada que permite executar a estratégia de reserva."""

class EstrategiaPrevisao(ABC):
    @abstractmethod
    def prever(self, *, sensor, ponto, simulado, classificacao_local, distancia):
        """Produz a resposta de previsão a partir dos dados preparados pela view."""
        raise NotImplementedError

class PrevisaoLocal(EstrategiaPrevisao):
    def prever(self, *, sensor, ponto, simulado, classificacao_local, distancia):
        calculo_base = prever_sensor(sensor.id, ponto.limite_emergencia)
        if simulado:
            calculo_base.update(classificacao_local)
            calculo_base['confianca'] = 'demonstrativa'
            calculo_base['mensagem'] = classificacao_local['mensagem']

        resultado_base = {
            **calculo_base,
            **classificacao_local,
            'simulado': simulado,
            'fonte_previsao': 'reserva_local',
            'ponto_id': ponto.id,
            'ponto_descricao': ponto.descricao,
            'rio_nome': ponto.rio.nome,
            'limite_critico': ponto.limite_emergencia,
            'distancia_sensor_km': round(distancia, 2),
            'sensor_nome': sensor.nome,
        }

        resultado_base['mensagem_reserva'] = 'Estimativa local.'
        return resultado_base

class PrevisaoGemini(EstrategiaPrevisao):
    def __init__(self, api_key):
        self.api_key = api_key

    def prever(self, *, sensor, ponto, simulado, classificacao_local, distancia):
        api_key = self.api_key
        if not api_key:
            raise PrevisaoIndisponivel('Chave não configurada')
        resultado_base = PrevisaoLocal().prever(
            sensor=sensor, ponto=ponto, simulado=simulado,
            classificacao_local=classificacao_local, distancia=distancia)
        resultado_base.pop('mensagem_reserva', None)
        leituras = list(sensor.leituras.order_by('-criado_em')[:24])
        leituras.reverse()
        if not leituras:
            raise PrevisaoIndisponivel('Sem leituras')
        ultima = leituras[-1]
        historico = [
            {
                'minutos_antes_da_ultima': round((ultima.criado_em - item.criado_em).total_seconds() / 60, 2),
                'nivel_m': item.valor,
            }
            for item in leituras
        ]
        contexto_leitura = 'série demonstrativa' if simulado else 'medições do sensor'
        prompt = f'''Você é um modelo de previsão hidrológica de apoio à Defesa Civil. Analise a série abaixo ({contexto_leitura}) e responda exclusivamente JSON com: status ("sem_risco", "risco" ou "critico"), estimativa_minutos (inteiro ou null), confianca ("baixa", "moderada" ou "alta"), tendencia (texto curto em português), justificativa (até 2 frases). Considere os limites de atenção e crítico. Se o nível atual já atingiu o limite crítico, use critico e 0. Se a série está abaixo da atenção e não projeta subida ao limite, use sem_risco e null. Se há tendência de subida em direção ao limite, use risco e estime o tempo. Redija a justificativa em tom formal e conciso, sem mencionar demonstrações, simulações ou alertas oficiais.
Rio: {ponto.rio.nome}; região: {ponto.descricao}; sensor: {sensor.nome}; nível atual: {leituras[-1].valor} m; limite de atenção: {ponto.limite_atencao} m; limite crítico: {ponto.limite_emergencia} m; histórico do mais antigo ao mais novo: {historico}'''
        try:
            modelo = os.getenv('GEMINI_FORECAST_MODEL', 'gemini-3-flash-preview')
            sessao = requests.Session()
            sessao.trust_env = False
            esquema = {
                'type': 'OBJECT',
                'properties': {
                    'status': {'type': 'STRING', 'enum': ['sem_risco', 'risco', 'critico']},
                    'estimativa_minutos': {'type': 'INTEGER', 'nullable': True},
                    'confianca': {'type': 'STRING', 'enum': ['baixa', 'moderada', 'alta']},
                    'tendencia': {'type': 'STRING'},
                    'justificativa': {'type': 'STRING'},
                },
                'required': ['status', 'estimativa_minutos', 'confianca', 'tendencia', 'justificativa'],
            }
            resposta = sessao.post(
                f'https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent',
                headers={'x-goog-api-key': api_key, 'Connection': 'close'},
                json={
                    'contents': [{'parts': [{'text': prompt}]}],
                    'generationConfig': {
                        'responseMimeType': 'application/json',
                        'responseSchema': esquema,
                        'maxOutputTokens': 2048,
                    },
                },
                timeout=(3, 8),
            )
            if not resposta.ok:
                logger.warning('Gemini retornou HTTP %s; usando previsão local.', resposta.status_code)
                raise PrevisaoIndisponivel('Provedor indisponível')

            geracao = json.loads(resposta.json()['candidates'][0]['content']['parts'][0]['text'])
            status_modelo = geracao.get('status')
            estimativa = geracao.get('estimativa_minutos')
            confianca = geracao.get('confianca')
            tendencias_validas = {'sem_risco', 'risco', 'critico'}
            confiancas_validas = {'baixa', 'moderada', 'alta'}
            if status_modelo != classificacao_local['status']:
                raise ValueError('Gemini classificou diferente do cenário simulado configurado')
            if estimativa is not None and (isinstance(estimativa, bool) or not isinstance(estimativa, int) or not 0 <= estimativa <= 10080):
                raise ValueError('Estimativa Gemini fora dos limites')
            if status_modelo == 'risco' and (estimativa is None or estimativa <= 0):
                raise ValueError('Gemini não estimou prazo para cenário de risco')
            if status_modelo == 'critico' and estimativa != 0:
                raise ValueError('Cenário crítico precisa retornar zero minutos')
            if status_modelo == 'sem_risco' and estimativa is not None:
                raise ValueError('Cenário sem risco não deve retornar prazo')
            if status_modelo not in tendencias_validas or confianca not in confiancas_validas:
                raise ValueError('Resposta Gemini fora do esquema esperado')

            resultado_base.update({
                'estimativa_minutos': estimativa,
                'confianca': 'demonstrativa' if simulado else confianca,
                'tendencia': geracao.get('tendencia', ''),
                'analise_ia': geracao.get('justificativa', ''),
                'fonte_previsao': 'Gemini',
                'modelo_ia': modelo,
            })
        except (requests.RequestException, KeyError, IndexError, TypeError, ValueError) as erro:
            logger.warning('Falha na previsão Gemini: %s; usando estimativa local.', erro)
            raise PrevisaoIndisponivel('Resposta inválida') from erro

        return resultado_base


class ContextoPrevisao:
    """Executa qualquer Strategy compatível, sem conhecer seu algoritmo."""
    def __init__(self, estrategia, reserva=None):
        self.estrategia = estrategia
        self.reserva = reserva

    def prever(self, **dados):
        try:
            return self.estrategia.prever(**dados)
        except PrevisaoIndisponivel:
            if self.reserva is None:
                raise
            return self.reserva.prever(**dados)

def criar_contexto_previsao():
    local = PrevisaoLocal()
    chave = os.getenv('GEMINI_API_KEY')
    return ContextoPrevisao(PrevisaoGemini(chave), local) if chave else ContextoPrevisao(local)

