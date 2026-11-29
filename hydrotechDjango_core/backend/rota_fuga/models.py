"""Bloqueios de rua informados pela população (estilo Waze) para a rota de fuga desviar."""
from datetime import timedelta

from django.db import models
from django.utils import timezone

from . import config


class BloqueioRuaQuerySet(models.QuerySet):
    def ativos(self, agora=None):
        agora = agora or timezone.now()
        return self.filter(removido_em__isnull=True, expira_em__gt=agora)


class BloqueioRua(models.Model):
    TIPOS = [
        ('alagamento', 'Rua alagada'),
        ('arvore', 'Árvore caída'),
        ('deslizamento', 'Deslizamento'),
        ('acidente', 'Acidente'),
        ('obra', 'Obra ou interdição'),
        ('outro', 'Outro bloqueio'),
    ]

    latitude = models.FloatField()
    longitude = models.FloatField()
    tipo = models.CharField(max_length=20, choices=TIPOS, default='outro')
    descricao = models.CharField(max_length=200, blank=True, default='')
    # Só quem tem conta reporta e vota. Não guardamos IP (LGPD).
    criado_por = models.ForeignKey(
        'usuarios.Usuario', null=True, blank=True, on_delete=models.SET_NULL, related_name='bloqueios_reportados',
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    expira_em = models.DateTimeField()
    # Um voto por conta: assim a mesma pessoa não remove nem infla um bloqueio sozinha
    confirmado_por = models.ManyToManyField('usuarios.Usuario', blank=True, related_name='bloqueios_confirmados')
    liberado_por = models.ManyToManyField('usuarios.Usuario', blank=True, related_name='bloqueios_liberados')
    removido_em = models.DateTimeField(null=True, blank=True)
    removido_por = models.ForeignKey(
        'usuarios.Usuario', null=True, blank=True, on_delete=models.SET_NULL, related_name='bloqueios_removidos',
    )

    objects = BloqueioRuaQuerySet.as_manager()

    class Meta:
        ordering = ['-criado_em']
        indexes = [models.Index(fields=['removido_em', 'expira_em'])]

    def __str__(self):
        return f'{self.get_tipo_display()} ({self.latitude:.5f}, {self.longitude:.5f})'

    @staticmethod
    def nova_validade(agora=None):
        return (agora or timezone.now()) + timedelta(hours=config.DURACAO_BLOQUEIO_H)

    def confirmar(self, usuario):
        """Alguém viu que continua bloqueado: registra o voto e renova a validade."""
        self.liberado_por.remove(usuario)
        if usuario.id != self.criado_por_id:
            self.confirmado_por.add(usuario)
        self.expira_em = max(self.expira_em, self.nova_validade())
        self.save(update_fields=['expira_em'])

    def registrar_liberacao(self, usuario):
        """
        Defesa Civil remove na hora. Do público são precisos avisos de LIBERACOES_PARA_REMOVER
        contas diferentes, para um único aviso errado não apagar o bloqueio.
        """
        if getattr(usuario, 'is_defesa_civil', False) or getattr(usuario, 'is_staff', False):
            self.removido_em = timezone.now()
            self.removido_por = usuario
            self.save(update_fields=['removido_em', 'removido_por'])
            return
        self.confirmado_por.remove(usuario)
        self.liberado_por.add(usuario)
        if self.liberado_por.count() >= config.LIBERACOES_PARA_REMOVER:
            self.removido_em = timezone.now()
            self.save(update_fields=['removido_em'])

    def voto_de(self, usuario):
        """'reportou' | 'confirmar' | 'liberar' | None, para a tela saber o que essa conta já fez."""
        if usuario is None:
            return None
        if self.criado_por_id == usuario.id:
            return 'reportou'
        if self.liberado_por.filter(pk=usuario.pk).exists():
            return 'liberar'
        if self.confirmado_por.filter(pk=usuario.pk).exists():
            return 'confirmar'
        return None


class PontoSegurancaQuerySet(models.QuerySet):
    def ativos(self):
        return self.filter(ativo=True)


class PontoSeguranca(models.Model):
    """Local seguro definido pela Defesa Civil: é para lá que a rota de fuga leva."""
    TIPOS = [
        ('abrigo', 'Abrigo'),
        ('ponto_encontro', 'Ponto de encontro'),
        ('area_elevada', 'Área elevada'),
        ('outro', 'Outro local seguro'),
    ]

    nome = models.CharField(max_length=120)
    tipo = models.CharField(max_length=20, choices=TIPOS, default='ponto_encontro')
    endereco = models.CharField(max_length=200, blank=True, default='')
    latitude = models.FloatField()
    longitude = models.FloatField()
    capacidade = models.PositiveIntegerField(null=True, blank=True, help_text='Quantas pessoas cabem (opcional)')
    instrucoes = models.CharField(max_length=300, blank=True, default='', help_text='Ex.: entrada pelo portão lateral')
    ativo = models.BooleanField(default=True)
    criado_por = models.ForeignKey(
        'usuarios.Usuario', null=True, blank=True, on_delete=models.SET_NULL, related_name='pontos_seguranca_criados',
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    objects = PontoSegurancaQuerySet.as_manager()

    class Meta:
        ordering = ['nome']
        verbose_name = 'ponto de segurança'
        verbose_name_plural = 'pontos de segurança'

    def __str__(self):
        return self.nome
