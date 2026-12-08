"""Envio explícito de demonstração, somente a contatos autorizados no servidor."""
import os
import re
import requests
from django.core.cache import cache
from django.shortcuts import get_object_or_404
from rest_framework.views import APIView
from rest_framework.response import Response
from usuarios.authentication import JWTOrAPITokenAuthentication
from usuarios.permissions import IsDefesaCivilOrAdmin
from rios.models import PontoRisco


class WhatsAppSimulacaoView(APIView):
    authentication_classes = [JWTOrAPITokenAuthentication]
    permission_classes = [IsDefesaCivilOrAdmin]

    def post(self, request, ponto_id):
        ponto = get_object_or_404(PontoRisco.objects.select_related('rio'), pk=ponto_id)
        if request.data.get('confirmar') is not True:
            return Response({'detail': 'Confirme o envio de demonstração.'}, status=400)
        token = os.getenv('WHAPI_TOKEN', '').strip()
        contatos = list(dict.fromkeys(n.strip() for n in os.getenv('WHAPI_CONTATOS', '').split(',') if n.strip()))
        if not token or not contatos:
            return Response({'detail': 'Configure WHAPI_TOKEN e WHAPI_CONTATOS nas variáveis do backend no Render.'}, status=503)
        if len(contatos) > 3 or any(not re.fullmatch(r'[1-9][0-9]{9,14}', n) for n in contatos):
            return Response({'detail': 'WHAPI_CONTATOS: use até 3 contatos autorizados com DDI e DDD, só números, separados por vírgula.'}, status=503)
        if not cache.add(f'whapi-demo:{request.user.pk}:{ponto_id}', True, timeout=60):
            return Response({'detail': 'Aguarde 60 segundos antes de outro envio para este ponto.'}, status=429)
        mensagem = (f'[SIMULAÇÃO ACADÊMICA — HYDROTECH]\n'
                    f'Teste de alerta no {ponto.rio.nome}, ponto {ponto.descricao}. '
                    'O cenário de enchente é fictício. Não é um alerta real e nenhuma evacuação é solicitada.')
        resultados = []
        for numero in contatos:
            item = {'destinatario': '***' + numero[-4:], 'aceito': False}
            try:
                resposta = requests.post('https://gate.whapi.cloud/messages/text',
                    headers={'Authorization': f'Bearer {token}'},
                    json={'to': numero, 'body': mensagem}, timeout=(2, 5))
                item['status_http'] = resposta.status_code
                if resposta.ok:
                    dados = resposta.json()
                    item['aceito'] = dados.get('sent') is True
                    item['mensagem_id'] = (dados.get('message') or {}).get('id')
                else:
                    item['erro'] = {401: 'Token/canal não autorizado.', 402: 'Limite do plano de teste.',
                        403: 'Destinatário não permitido.', 429: 'Limite de requisições.'}.get(resposta.status_code, 'Provedor recusou o envio.')
            except (requests.RequestException, ValueError, TypeError, AttributeError):
                item['erro'] = 'Não foi possível confirmar a resposta. Confira o painel Whapi antes de repetir.'
            resultados.append(item)
        return Response({'resultados': resultados, 'detail': 'Aceite pela API não confirma entrega no aparelho.'})
