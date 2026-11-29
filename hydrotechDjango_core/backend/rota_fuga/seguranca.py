"""
API dos pontos de segurança: todos veem os ativos; só a Defesa Civil cadastra, edita e remove.
"""
import logging

from rest_framework import generics, permissions, serializers

from usuarios.authentication import JWTOrAPITokenAuthentication

from .models import PontoSeguranca

logger = logging.getLogger(__name__)


def _e_defesa_civil(usuario):
    return bool(getattr(usuario, 'is_authenticated', False)
                and (getattr(usuario, 'is_defesa_civil', False) or getattr(usuario, 'is_staff', False)))


class LeituraPublicaEscritaDefesaCivil(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.method in permissions.SAFE_METHODS or _e_defesa_civil(request.user)


class PontoSegurancaSerializer(serializers.ModelSerializer):
    tipo_rotulo = serializers.CharField(source='get_tipo_display', read_only=True)
    latitude = serializers.FloatField(min_value=-90, max_value=90)
    longitude = serializers.FloatField(min_value=-180, max_value=180)

    class Meta:
        model = PontoSeguranca
        fields = ['id', 'nome', 'tipo', 'tipo_rotulo', 'endereco', 'latitude', 'longitude',
                  'capacidade', 'instrucoes', 'ativo', 'atualizado_em']
        read_only_fields = ['id', 'tipo_rotulo', 'atualizado_em']

    def validate_nome(self, valor):
        valor = ' '.join((valor or '').split())
        if not valor:
            raise serializers.ValidationError('Informe o nome do ponto de segurança.')
        return valor

    def validate_endereco(self, valor):
        return ' '.join((valor or '').split())

    def validate_instrucoes(self, valor):
        return ' '.join((valor or '').split())


class _Base:
    serializer_class = PontoSegurancaSerializer
    authentication_classes = [JWTOrAPITokenAuthentication]
    permission_classes = [LeituraPublicaEscritaDefesaCivil]
    pagination_class = None

    def get_queryset(self):
        # A Defesa Civil vê também os desativados (para reativar); o público só os ativos
        if _e_defesa_civil(self.request.user):
            return PontoSeguranca.objects.all()
        return PontoSeguranca.objects.ativos()


class PontoSegurancaListCreateView(_Base, generics.ListCreateAPIView):
    def perform_create(self, serializer):
        ponto = serializer.save(criado_por=self.request.user)
        logger.info('Ponto de segurança criado: id=%s usuario=%s', ponto.id, self.request.user.id)


class PontoSegurancaDetailView(_Base, generics.RetrieveUpdateDestroyAPIView):
    def perform_destroy(self, instance):
        logger.info('Ponto de segurança removido: id=%s usuario=%s', instance.id, self.request.user.id)
        instance.delete()
