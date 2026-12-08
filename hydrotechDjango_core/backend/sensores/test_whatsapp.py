from types import SimpleNamespace
from unittest.mock import patch, Mock
from django.test import SimpleTestCase
from django.core.cache import cache
from rest_framework.test import APIRequestFactory
from .whatsapp import WhatsAppSimulacaoView


class WhatsAppTests(SimpleTestCase):
    def setUp(self):
        cache.clear()
        self.request = SimpleNamespace(data={'confirmar': True}, user=SimpleNamespace(pk=1))

    def test_anonimo_nao_envia(self):
        with patch('sensores.whatsapp.requests.post') as enviar:
            resposta = WhatsAppSimulacaoView.as_view()(APIRequestFactory().post('/'), ponto_id=1)
        self.assertIn(resposta.status_code, (401, 403))
        enviar.assert_not_called()

    @patch('sensores.whatsapp.get_object_or_404')
    @patch('sensores.whatsapp.PontoRisco')
    def test_configuracao_ausente_nao_envia(self, modelo, ponto):
        with patch.dict('os.environ', {'WHAPI_TOKEN': '', 'WHAPI_CONTATOS': ''}), patch('sensores.whatsapp.requests.post') as enviar:
            resposta = WhatsAppSimulacaoView().post(self.request, 1)
        self.assertEqual(resposta.status_code, 503)
        enviar.assert_not_called()

    @patch('sensores.whatsapp.get_object_or_404')
    @patch('sensores.whatsapp.PontoRisco')
    def test_token_rejeitado_nao_anuncia_sucesso(self, modelo, ponto):
        ponto.return_value = SimpleNamespace(rio=SimpleNamespace(nome='Teste'), descricao='Ponte')
        with patch.dict('os.environ', {'WHAPI_TOKEN': 'teste', 'WHAPI_CONTATOS': '5511999999999'}), patch('sensores.whatsapp.requests.post') as enviar:
            enviar.return_value = Mock(ok=False, status_code=401)
            resposta = WhatsAppSimulacaoView().post(self.request, 1)
        self.assertFalse(resposta.data['resultados'][0]['aceito'])
        self.assertEqual(resposta.data['resultados'][0]['erro'], 'Token/canal não autorizado.')

    @patch('sensores.whatsapp.get_object_or_404')
    @patch('sensores.whatsapp.PontoRisco')
    def test_envio_identificado_e_limitado(self, modelo, ponto):
        ponto.return_value = SimpleNamespace(rio=SimpleNamespace(nome='Rio teste'), descricao='Ponte')
        with patch.dict('os.environ', {'WHAPI_TOKEN': 'teste', 'WHAPI_CONTATOS': '5511999999999'}), patch('sensores.whatsapp.requests.post') as enviar:
            enviar.return_value = Mock(ok=True, status_code=200)
            enviar.return_value.json.return_value = {'sent': True, 'message': {'id': 'teste'}}
            resposta = WhatsAppSimulacaoView().post(self.request, 1)
            self.assertTrue(resposta.data['resultados'][0]['aceito'])
            self.assertIn('SIMULAÇÃO ACADÊMICA', enviar.call_args.kwargs['json']['body'])
            self.assertEqual(WhatsAppSimulacaoView().post(self.request, 1).status_code, 429)
            enviar.assert_called_once()
