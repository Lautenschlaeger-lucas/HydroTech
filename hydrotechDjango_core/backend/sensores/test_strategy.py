from unittest.mock import Mock, patch
from django.test import SimpleTestCase

from .estrategias_previsao import (
    ContextoPrevisao, EstrategiaPrevisao, PrevisaoGemini,
    PrevisaoIndisponivel, PrevisaoLocal, criar_contexto_previsao,
)


class StrategyTests(SimpleTestCase):
    def test_contrato_nao_pode_ser_instanciado(self):
        with self.assertRaises(TypeError):
            EstrategiaPrevisao()

    def test_contexto_aceita_estrategia_alternativa(self):
        class Constante(EstrategiaPrevisao):
            def prever(self, **dados):
                return {'estimativa_minutos': dados['minutos']}
        self.assertEqual(ContextoPrevisao(Constante()).prever(minutos=12),
                         {'estimativa_minutos': 12})

    def test_sucesso_nao_executa_reserva(self):
        principal, reserva = Mock(), Mock()
        principal.prever.return_value = {'fonte_previsao': 'Gemini'}
        self.assertEqual(ContextoPrevisao(principal, reserva).prever(sensor=1),
                         principal.prever.return_value)
        principal.prever.assert_called_once_with(sensor=1)
        reserva.prever.assert_not_called()

    def test_falha_esperada_executa_reserva_com_mesmos_dados(self):
        principal, reserva = Mock(), Mock()
        principal.prever.side_effect = PrevisaoIndisponivel()
        self.assertEqual(ContextoPrevisao(principal, reserva).prever(sensor=1),
                         reserva.prever.return_value)
        reserva.prever.assert_called_once_with(sensor=1)

    def test_falha_sem_reserva_e_propagada(self):
        principal = Mock()
        principal.prever.side_effect = PrevisaoIndisponivel()
        with self.assertRaises(PrevisaoIndisponivel):
            ContextoPrevisao(principal).prever()

    def test_erro_de_programacao_nao_e_ocultado(self):
        principal, reserva = Mock(), Mock()
        principal.prever.side_effect = RuntimeError('bug')
        with self.assertRaises(RuntimeError):
            ContextoPrevisao(principal, reserva).prever()
        reserva.prever.assert_not_called()

    def test_selecao_sem_chave(self):
        with patch.dict('os.environ', {'GEMINI_API_KEY': ''}):
            self.assertIsInstance(criar_contexto_previsao().estrategia, PrevisaoLocal)

    def test_selecao_com_chave(self):
        with patch.dict('os.environ', {'GEMINI_API_KEY': 'teste'}):
            contexto = criar_contexto_previsao()
        self.assertIsInstance(contexto.estrategia, PrevisaoGemini)
        self.assertIsInstance(contexto.reserva, PrevisaoLocal)
