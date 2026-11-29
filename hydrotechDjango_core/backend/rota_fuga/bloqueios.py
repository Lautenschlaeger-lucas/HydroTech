"""
API de bloqueios de rua: qualquer pessoa vê; só quem tem conta reporta, confirma ou avisa que liberou.
"""
import logging

from django.db.models import Count
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from usuarios.authentication import JWTOrAPITokenAuthentication

from . import config, geo
from .models import BloqueioRua

logger = logging.getLogger(__name__)


class BloqueioRuaSerializer(serializers.ModelSerializer):
    tipo_rotulo = serializers.CharField(source='get_tipo_display', read_only=True)
    latitude = serializers.FloatField(min_value=-90, max_value=90)
    longitude = serializers.FloatField(min_value=-180, max_value=180)
    confirmacoes = serializers.SerializerMethodField()
    meu_voto = serializers.SerializerMethodField()

    class Meta:
        model = BloqueioRua
        fields = ['id', 'latitude', 'longitude', 'tipo', 'tipo_rotulo', 'descricao',
                  'criado_em', 'expira_em', 'confirmacoes', 'meu_voto']
        read_only_fields = ['id', 'tipo_rotulo', 'criado_em', 'expira_em', 'confirmacoes', 'meu_voto']

    def validate_descricao(self, valor):
        return ' '.join((valor or '').split())[:200]

    def get_confirmacoes(self, obj):
        anotado = getattr(obj, 'total_confirmacoes', None)
        return anotado if anotado is not None else obj.confirmado_por.count()

    def get_meu_voto(self, obj):
        return obj.voto_de(self.context.get('usuario'))


# Limite por conta, para o reporte não virar spam
class ReporteThrottle(UserRateThrottle):
    scope = 'bloqueio_reporte'
    rate = '20/hour'


class VotoThrottle(UserRateThrottle):
    scope = 'bloqueio_voto'
    rate = '120/hour'


def _usuario(request):
    return request.user if getattr(request.user, 'is_authenticated', False) else None


def _dados(bloqueio, request):
    return BloqueioRuaSerializer(bloqueio, context={'usuario': _usuario(request)}).data


class BloqueioListCreateView(APIView):
    authentication_classes = [JWTOrAPITokenAuthentication]

    def get_permissions(self):
        # Ver os bloqueios é público; reportar exige conta
        return [AllowAny()] if self.request.method == 'GET' else [IsAuthenticated()]

    def get_throttles(self):
        return [ReporteThrottle()] if self.request.method == 'POST' else []

    def get(self, request):
        ativos = BloqueioRua.objects.ativos().annotate(total_confirmacoes=Count('confirmado_por'))
        contexto = {'usuario': _usuario(request)}
        return Response(BloqueioRuaSerializer(ativos, many=True, context=contexto).data)

    def post(self, request):
        serializer = BloqueioRuaSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        lat, lng = serializer.validated_data['latitude'], serializer.validated_data['longitude']

        # Já existe um bloqueio ativo ali: o novo reporte vira uma confirmação dele
        for existente in BloqueioRua.objects.ativos():
            if geo.distancia_m(lat, lng, existente.latitude, existente.longitude) <= config.DISTANCIA_AGRUPAR_BLOQUEIO_M:
                existente.confirmar(request.user)
                return Response(_dados(existente, request), status=status.HTTP_200_OK)

        bloqueio = serializer.save(criado_por=request.user, expira_em=BloqueioRua.nova_validade())
        logger.info('Bloqueio de rua reportado: id=%s tipo=%s usuario=%s', bloqueio.id, bloqueio.tipo, request.user.id)
        return Response(_dados(bloqueio, request), status=status.HTTP_201_CREATED)


class BloqueioConfirmarView(APIView):
    """'Ainda está bloqueado': registra o voto da conta e renova a validade."""
    authentication_classes = [JWTOrAPITokenAuthentication]
    permission_classes = [IsAuthenticated]
    throttle_classes = [VotoThrottle]

    def post(self, request, pk):
        bloqueio = get_object_or_404(BloqueioRua.objects.ativos(), pk=pk)
        bloqueio.confirmar(request.user)
        return Response(_dados(bloqueio, request))


class BloqueioLiberarView(APIView):
    """'A rua já liberou': Defesa Civil remove na hora; do público são precisas contas diferentes."""
    authentication_classes = [JWTOrAPITokenAuthentication]
    permission_classes = [IsAuthenticated]
    throttle_classes = [VotoThrottle]

    def post(self, request, pk):
        bloqueio = get_object_or_404(BloqueioRua.objects.ativos(), pk=pk)
        bloqueio.registrar_liberacao(request.user)
        removido = bloqueio.removido_em is not None
        if removido:
            logger.info('Bloqueio de rua removido: id=%s usuario=%s', bloqueio.id, request.user.id)
        return Response({'id': bloqueio.id, 'removido': removido})
