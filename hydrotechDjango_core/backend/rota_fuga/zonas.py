"""Pontos de risco diretamente do banco usado pelo Django."""
import time

from asgiref.sync import sync_to_async

from rios.models import PontoRisco

from . import config

_cache = {"quando": 0.0, "zonas": None}


def _buscar_zonas(forcar=False):
    agora = time.monotonic()
    if (not forcar and _cache["zonas"] is not None
            and agora - _cache["quando"] < config.CACHE_ZONAS_S):
        return _cache["zonas"]

    zonas = [
        {
            "id": ponto.id,
            "descricao": ponto.descricao,
            "rio": ponto.rio.nome,
            "cidade": ponto.rio.cidade,
            "lat": ponto.latitude,
            "lng": ponto.longitude,
            "raio_m": config.RAIO_ZONA_RISCO_M,
        }
        for ponto in PontoRisco.objects.select_related("rio").all()
    ]
    _cache.update(quando=agora, zonas=zonas)
    return zonas


async def carregar_zonas(forcar=False):
    """Mantém a interface assíncrona esperada pelo cálculo de rotas."""
    return await sync_to_async(_buscar_zonas, thread_sensitive=True)(forcar)


def _buscar_bloqueios():
    # Sem cache: um bloqueio recém-reportado precisa valer já na próxima rota
    from .models import BloqueioRua
    return [
        {"id": b.id, "lat": b.latitude, "lng": b.longitude, "raio_m": config.RAIO_BLOQUEIO_M, "tipo": b.tipo}
        for b in BloqueioRua.objects.ativos()
    ]


async def carregar_bloqueios():
    """Bloqueios de rua ativos, no mesmo formato das zonas (lat, lng, raio_m)."""
    return await sync_to_async(_buscar_bloqueios, thread_sensitive=True)()


def _buscar_pontos_seguranca():
    from .models import PontoSeguranca
    return [
        {"id": p.id, "nome": p.nome, "tipo": p.get_tipo_display(), "endereco": p.endereco,
         "lat": p.latitude, "lng": p.longitude, "capacidade": p.capacidade, "instrucoes": p.instrucoes}
        for p in PontoSeguranca.objects.ativos()
    ]


async def carregar_pontos_seguranca():
    """Pontos de segurança ativos cadastrados pela Defesa Civil (sem cache: mudanças valem na hora)."""
    return await sync_to_async(_buscar_pontos_seguranca, thread_sensitive=True)()
