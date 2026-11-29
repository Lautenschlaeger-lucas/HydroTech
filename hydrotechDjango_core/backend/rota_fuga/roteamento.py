"""
Rota até o destino. O OpenRouteService desvia das zonas de verdade (avoid_polygons);
o OSRM público é a reserva, sem desvio: só escolhemos a alternativa que não cruza zona.
"""
import asyncio
import logging
import time

import httpx

from . import config, geo

logger = logging.getLogger(__name__)

# Quando a cota diária do ORS acaba ele responde 403 para tudo, e quando o OSRM público cai
# cada pedido fica esperando o timeout. Nos dois casos paramos de chamar por um tempo.
PAUSA_ORS_SEM_COTA_S = 600
PAUSA_OSRM_FORA_S = 60
_pausas = {"ors": 0.0, "osrm": 0.0}

MANOBRAS = {
    "left": "à esquerda", "right": "à direita",
    "slight left": "levemente à esquerda", "slight right": "levemente à direita",
    "sharp left": "fortemente à esquerda", "sharp right": "fortemente à direita",
    "straight": "em frente", "uturn": "fazendo retorno",
}


class RotaIndisponivel(Exception):
    pass


def _pausar(servico, segundos):
    _pausas[servico] = time.monotonic() + segundos


def _pausado(servico):
    return time.monotonic() < _pausas[servico]


def ors_disponivel():
    return bool(config.ORS_API_KEY) and not _pausado("ors")


def zonas_cruzadas(coords, zonas):
    return [z["id"] for z in zonas if geo.linha_cruza_circulo(coords, z["lat"], z["lng"], z["raio_m"])]


async def _rota_ors(origem, destino, modo, zonas, bloqueios=()):
    corpo = {
        "coordinates": [[origem[1], origem[0]], [destino[1], destino[0]]],
        "language": "pt",
        "instructions": True,
        "units": "m",
    }
    evitar = [*zonas, *bloqueios]
    if evitar:
        corpo["options"] = {"avoid_polygons": {
            "type": "MultiPolygon",
            "coordinates": [[geo.circulo_poligono(z["lat"], z["lng"], z["raio_m"])] for z in evitar],
        }}
    url = f"https://api.heigit.org/openrouteservice/v2/directions/{config.ORS_PERFIS[modo]}/geojson"

    async with httpx.AsyncClient(timeout=config.TIMEOUT_ROTA_S) as cliente:
        for espera in (1.2, 2.5, None):
            resp = await cliente.post(url, json=corpo, headers={"Authorization": config.ORS_API_KEY})
            # 429 é o limite por minuto: vale esperar um pouco antes de cair para o OSRM
            if resp.status_code != 429 or espera is None:
                break
            await asyncio.sleep(espera)

    if resp.status_code == 403 and "quota" in resp.text.lower():
        _pausar("ors", PAUSA_ORS_SEM_COTA_S)
        logger.warning("Cota do ORS acabou, usando só OSRM pelos próximos %s min", PAUSA_ORS_SEM_COTA_S // 60)
    if resp.status_code != 200:
        raise RotaIndisponivel(f"OpenRouteService {resp.status_code}: {resp.text[:200]}")

    feature = resp.json()["features"][0]
    resumo = feature["properties"].get("summary", {})
    return {
        "provedor": "openrouteservice",
        "desvia_zonas": True,
        "geometria": {"type": "LineString", "coordinates": feature["geometry"]["coordinates"]},
        "distancia_m": round(resumo.get("distance", 0)),
        "duracao_s": round(resumo.get("duration", 0)),
        "passos": [
            {"instrucao": p["instruction"], "distancia_m": round(p.get("distance", 0))}
            for seg in feature["properties"].get("segments", [])
            for p in seg.get("steps", [])
        ],
    }


def instrucao_osrm(passo):
    """O OSRM devolve a manobra em códigos em inglês; aqui vira frase em português."""
    m = passo.get("maneuver", {})
    tipo, modificador = m.get("type"), m.get("modifier", "")
    rua = passo.get("name") or ""
    na_rua = f" na {rua}" if rua else ""
    if tipo == "depart":
        return f"Siga{na_rua}" if rua else "Comece a seguir"
    if tipo == "arrive":
        return "Você chegou ao destino estimado da simulação"
    if tipo in ("roundabout", "rotary"):
        saida = m.get("exit")
        return f"Na rotatória, pegue a {saida}ª saída{na_rua}" if saida else f"Entre na rotatória{na_rua}"
    if modificador == "straight" or tipo in ("new name", "continue"):
        return f"Continue em frente{na_rua}"
    if modificador == "uturn":
        return f"Faça o retorno{na_rua}"
    if modificador in MANOBRAS:
        return f"Vire {MANOBRAS[modificador]}{na_rua}"
    return f"Siga{na_rua}"


async def _rota_osrm(origem, destino, modo, zonas, bloqueios=(), via=None):
    """`via` (lat, lng) é um ponto de passagem usado para contornar um bloqueio."""
    pontos = [origem, *([via] if via else []), destino]
    url = f"{config.OSRM_URLS[modo]}/" + ";".join(f"{p[1]},{p[0]}" for p in pontos)
    params = {"overview": "full", "geometries": "geojson", "steps": "true",
              "alternatives": "false" if via else "true"}
    async with httpx.AsyncClient(timeout=config.TIMEOUT_ROTA_S, headers={"User-Agent": config.USER_AGENT}) as cliente:
        resp = await cliente.get(url, params=params)
    if resp.status_code != 200 or resp.json().get("code") != "Ok":
        raise RotaIndisponivel(f"OSRM {resp.status_code}: {resp.text[:200]}")

    # Sem desvio de verdade, o melhor que dá é pegar a alternativa que não passa por
    # bloqueio de rua (intransitável) nem por zona de risco
    rotas = resp.json()["routes"]
    rotas.sort(key=lambda r: (
        len(zonas_cruzadas(r["geometry"]["coordinates"], bloqueios)),
        len(zonas_cruzadas(r["geometry"]["coordinates"], zonas)),
        r["duration"],
    ))
    rota = rotas[0]
    return {
        "provedor": "osrm",
        "desvia_zonas": False,
        "geometria": rota["geometry"],
        "distancia_m": round(rota["distance"]),
        "duracao_s": round(rota["duration"]),
        "passos": _passos_osrm(rota["legs"]),
    }


def _passos_osrm(pernas):
    """Junta os passos de todas as pernas, sem o "chegou"/"comece" do ponto de passagem no meio."""
    passos = []
    for i, perna in enumerate(pernas):
        for p in perna["steps"]:
            tipo = p.get("maneuver", {}).get("type")
            if (tipo == "arrive" and i < len(pernas) - 1) or (tipo == "depart" and i > 0):
                continue
            passos.append({"instrucao": instrucao_osrm(p), "distancia_m": round(p.get("distance", 0))})
    return passos


def _pontos_de_contorno(coords, bloqueio):
    """
    Pontos de passagem para os lados do bloqueio (perpendiculares ao sentido da rota ali),
    a 150 m e 300 m. O OSRM não sabe evitar áreas; passando por um desses pontos, o
    caminho costuma dar a volta pela rua paralela.
    """
    perto = min(range(len(coords)), key=lambda i: geo.distancia_m(
        bloqueio["lat"], bloqueio["lng"], coords[i][1], coords[i][0]))
    a, b = coords[max(0, perto - 2)], coords[min(len(coords) - 1, perto + 2)]
    sentido = geo.rumo(a[1], a[0], b[1], b[0])
    return [
        geo.deslocar(bloqueio["lat"], bloqueio["lng"], (sentido + lado) % 360, distancia)
        for distancia in (150, 300) for lado in (90, -90)
    ]


async def _contornar_bloqueios_osrm(origem, destino, modo, zonas, bloqueios, rota):
    """Sem ORS: tenta até 4 pontos de passagem para tirar a rota de cima do bloqueio."""
    coords = rota["geometria"]["coordinates"]
    cruzados = [b for b in bloqueios if geo.linha_cruza_circulo(coords, b["lat"], b["lng"], b["raio_m"])]
    if not cruzados:
        return rota
    for via in _pontos_de_contorno(coords, cruzados[0]):
        try:
            nova = await _rota_osrm(origem, destino, modo, zonas, bloqueios, via=via)
        except (RotaIndisponivel, httpx.HTTPError) as erro:
            logger.warning("Contorno de bloqueio falhou: %s", erro)
            return rota
        if not zonas_cruzadas(nova["geometria"]["coordinates"], bloqueios):
            nova["contorna_bloqueio"] = True
            return nova
    return rota


async def _rota_osrm_com_pausa(origem, destino, modo, zonas, bloqueios=()):
    if _pausado("osrm"):
        raise RotaIndisponivel("OSRM em pausa (caiu há pouco)")
    for tentativa in range(2):
        try:
            return await _rota_osrm(origem, destino, modo, zonas, bloqueios)
        except httpx.TimeoutException as erro:
            # Timeout não melhora tentando de novo na hora, só faz a pessoa esperar mais
            _pausar("osrm", PAUSA_OSRM_FORA_S)
            logger.warning("OSRM não respondeu, pausando por %s s", PAUSA_OSRM_FORA_S)
            raise RotaIndisponivel("OSRM não respondeu a tempo") from erro
        except (RotaIndisponivel, httpx.HTTPError) as erro:
            logger.warning("OSRM falhou (tentativa %s): %s", tentativa + 1, erro)
            if tentativa == 1:
                _pausar("osrm", PAUSA_OSRM_FORA_S)
                raise RotaIndisponivel(str(erro)) from erro


async def calcular_rota(origem, destino, modo, zonas, bloqueios=()):
    """origem e destino em (lat, lng). `bloqueios` são ruas intransitáveis informadas pela população."""
    rota = None
    if ors_disponivel():
        try:
            rota = await _rota_ors(origem, destino, modo, zonas, bloqueios)
        except (RotaIndisponivel, httpx.HTTPError, KeyError, IndexError) as erro:
            logger.warning("ORS falhou, indo para o OSRM: %s", erro)
    if rota is None:
        rota = await _rota_osrm_com_pausa(origem, destino, modo, zonas, bloqueios)
        if bloqueios:
            rota = await _contornar_bloqueios_osrm(origem, destino, modo, zonas, bloqueios, rota)
    rota["zonas_cruzadas"] = zonas_cruzadas(rota["geometria"]["coordinates"], zonas)
    rota["bloqueios_cruzados"] = zonas_cruzadas(rota["geometria"]["coordinates"], bloqueios)
    return rota
