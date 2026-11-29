"""Contrato HTTP dos endpoints de rota integrados ao Django."""
from unittest.mock import patch

from asgiref.sync import async_to_sync

from django.test import SimpleTestCase, TestCase

from rios.models import PontoRisco, Rios
from usuarios.models import Usuario


class RotasIntegradasTests(SimpleTestCase):
    def test_status_publico(self):
        resposta = self.client.get("/status")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.json()["servico"], "hydrotech-rotas-integrado")

    def test_coordenadas_invalidas(self):
        resposta = self.client.get("/rota-fuga", {"lat": "nan", "lng": -47})
        self.assertEqual(resposta.status_code, 400)

    def test_alerta_invalido(self):
        resposta = self.client.get("/zonas-risco", {"alerta": "1,x"})
        self.assertEqual(resposta.status_code, 400)

    def test_zonas_filtradas(self):
        async def zonas_mock(forcar=False):
            return [
                {"id": 1, "lat": -22.9, "lng": -47.0},
                {"id": 2, "lat": -22.8, "lng": -47.1},
            ]

        with patch("rota_fuga.views.carregar_zonas", zonas_mock):
            resposta = self.client.get("/zonas-risco", {"alerta": "2", "atualizar": "true"})
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual([zona["id"] for zona in resposta.json()], [2])

    def test_rota_usa_servico_existente(self):
        async def planejar_mock(lat, lng, modo, alertas):
            return {"origem": {"lat": lat, "lng": lng}, "modo": modo, "alertas": sorted(alertas)}

        with patch("rota_fuga.views.planejar_fuga", planejar_mock):
            resposta = self.client.get("/rota-fuga", {
                "lat": -22.9, "lng": -47.0, "modo": "carro", "alerta": "2,1",
            })
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.json()["alertas"], [1, 2])

    def test_nao_calcula_rota_fora_da_area_de_risco(self):
        async def zonas_mock(forcar=False):
            return [{"id": 1, "lat": -22.9, "lng": -47.0, "raio_m": 300}]

        with patch("rota_fuga.servico.carregar_zonas", zonas_mock), \
                patch("rota_fuga.servico.area_mais_segura") as destinos:
            resposta = self.client.get("/rota-fuga", {"lat": -23.0, "lng": -47.0})

        self.assertEqual(resposta.status_code, 422)
        self.assertIn("fora das áreas de risco", resposta.json()["detail"])
        destinos.assert_not_called()

    def test_nao_calcula_rota_sem_pontos_cadastrados(self):
        async def zonas_mock(forcar=False):
            return []

        with patch("rota_fuga.servico.carregar_zonas", zonas_mock):
            resposta = self.client.get("/rota-fuga", {"lat": -22.9, "lng": -47.0})

        self.assertEqual(resposta.status_code, 422)

    def test_falha_na_consulta_de_zonas_nao_gera_rota(self):
        async def zonas_mock(forcar=False):
            raise RuntimeError("Banco indisponível")

        with patch("rota_fuga.servico.carregar_zonas", zonas_mock):
            resposta = self.client.get("/rota-fuga", {"lat": -22.9, "lng": -47.0})

        self.assertEqual(resposta.status_code, 503)


class ZonasDoBancoTests(TestCase):
    def test_zonas_usa_banco_sem_servico_fastapi(self):
        usuario = Usuario.objects.create(
            nome="Teste", email="rotas@example.invalid", senha="teste", data_nascimento="2000-01-01",
        )
        rio = Rios.objects.create(nome="Rio Teste", cidade="Campinas", estado="SP", criado_por=usuario)
        ponto = PontoRisco.objects.create(
            rio=rio, latitude=-22.9, longitude=-47.0, descricao="Ponto simulado", criado_por=usuario,
        )

        resposta = self.client.get("/zonas-risco", {"atualizar": "1"}, HTTP_ORIGIN="https://hydro-tech-psi.vercel.app")

        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta["Access-Control-Allow-Origin"], "https://hydro-tech-psi.vercel.app")
        self.assertEqual(resposta.json(), [{
            "id": ponto.id,
            "descricao": "Ponto simulado",
            "rio": "Rio Teste",
            "cidade": "Campinas",
            "lat": -22.9,
            "lng": -47.0,
            "raio_m": 300.0,
        }])


# ── Bloqueios de rua ──────────────────────────────────────────────────────────
from datetime import timedelta

from django.core.cache import cache
from django.utils import timezone

from rota_fuga import servico
from rota_fuga.models import BloqueioRua
from rota_fuga.roteamento import _passos_osrm, calcular_rota


def _usuario(email, defesa_civil=False, token=None):
    return Usuario.objects.create(
        nome="Teste", email=email, senha="x", data_nascimento="2000-01-01",
        is_defesa_civil=defesa_civil, api_token=token,
    )


class BloqueiosApiTests(TestCase):
    def setUp(self):
        cache.clear()  # zera os limites de requisição entre testes
        self.ana = _usuario("ana@example.invalid", token="token-ana")
        self.bia = _usuario("bia@example.invalid", token="token-bia")
        self.dc = _usuario("dc@example.invalid", defesa_civil=True, token="token-dc")

    def post(self, url, token=None, **dados):
        extra = {"HTTP_AUTHORIZATION": f"Bearer {token}"} if token else {}
        return self.client.post(url, dados, content_type="application/json", **extra)

    def reportar(self, token="token-ana", lat=-22.36, lng=-47.38, **extra):
        return self.post("/bloqueios/", token, latitude=lat, longitude=lng, tipo="alagamento", **extra)

    def ativo(self):
        return BloqueioRua.objects.create(latitude=-22.36, longitude=-47.38, criado_por=self.ana,
                                          expira_em=BloqueioRua.nova_validade())

    def test_visitante_ve_mas_nao_interage(self):
        b = self.ativo()
        self.assertEqual(self.client.get("/bloqueios/").status_code, 200)
        self.assertEqual(self.reportar(token=None).status_code, 401)
        self.assertEqual(self.post(f"/bloqueios/{b.id}/confirmar/").status_code, 401)
        self.assertEqual(self.post(f"/bloqueios/{b.id}/liberar/").status_code, 401)
        self.assertIsNone(self.client.get("/bloqueios/").json()[0]["meu_voto"])

    def test_conta_reporta_e_lista(self):
        resposta = self.reportar(descricao="  Rua   cheia de água ")
        self.assertEqual(resposta.status_code, 201)
        corpo = resposta.json()
        self.assertEqual(corpo["tipo_rotulo"], "Rua alagada")
        self.assertEqual(corpo["descricao"], "Rua cheia de água")
        self.assertEqual(corpo["meu_voto"], "reportou")
        lista = self.client.get("/bloqueios/").json()
        self.assertEqual([b["id"] for b in lista], [corpo["id"]])

    def test_coordenada_invalida(self):
        self.assertEqual(self.reportar(lat=95).status_code, 400)

    def test_reporte_no_mesmo_lugar_vira_confirmacao(self):
        primeiro = self.reportar().json()
        segundo = self.reportar(token="token-bia", lat=-22.36005, lng=-47.38005)
        self.assertEqual(segundo.status_code, 200)
        self.assertEqual(segundo.json()["id"], primeiro["id"])
        self.assertEqual(segundo.json()["confirmacoes"], 1)
        self.assertEqual(segundo.json()["meu_voto"], "confirmar")
        self.assertEqual(BloqueioRua.objects.count(), 1)

    def test_confirmacao_conta_uma_vez_por_conta(self):
        b = self.ativo()
        self.post(f"/bloqueios/{b.id}/confirmar/", "token-bia")
        resposta = self.post(f"/bloqueios/{b.id}/confirmar/", "token-bia")
        self.assertEqual(resposta.json()["confirmacoes"], 1)

    def test_expirado_some_da_lista(self):
        b = BloqueioRua.objects.create(latitude=-22.36, longitude=-47.38, expira_em=timezone.now() - timedelta(minutes=1))
        self.assertEqual(self.client.get("/bloqueios/").json(), [])
        self.assertEqual(self.post(f"/bloqueios/{b.id}/confirmar/", "token-bia").status_code, 404)

    def test_confirmar_renova_validade(self):
        b = BloqueioRua.objects.create(latitude=-22.36, longitude=-47.38, expira_em=timezone.now() + timedelta(minutes=5))
        self.assertEqual(self.post(f"/bloqueios/{b.id}/confirmar/", "token-bia").status_code, 200)
        b.refresh_from_db()
        self.assertGreater(b.expira_em, timezone.now() + timedelta(hours=2))

    def test_liberar_precisa_de_duas_contas_diferentes(self):
        b = self.ativo()
        self.assertFalse(self.post(f"/bloqueios/{b.id}/liberar/", "token-bia").json()["removido"])
        # A mesma conta de novo não conta
        self.assertFalse(self.post(f"/bloqueios/{b.id}/liberar/", "token-bia").json()["removido"])
        self.assertTrue(self.post(f"/bloqueios/{b.id}/liberar/", "token-ana").json()["removido"])
        self.assertEqual(self.client.get("/bloqueios/").json(), [])

    def test_defesa_civil_libera_na_hora(self):
        b = self.ativo()
        self.assertTrue(self.post(f"/bloqueios/{b.id}/liberar/", "token-dc").json()["removido"])

    def test_limite_de_reportes_por_conta(self):
        for i in range(20):
            self.assertIn(self.reportar(lat=-22.0 - i * 0.01).status_code, (200, 201))
        self.assertEqual(self.reportar(lat=-23.5).status_code, 429)


def _rota_osrm_fake(coords):
    return {"code": "Ok", "routes": [{
        "geometry": {"type": "LineString", "coordinates": coords},
        "distance": 1000, "duration": 700,
        "legs": [{"steps": [{"maneuver": {"type": "depart"}, "name": "Rua A", "distance": 1000}]}],
    }]}


class _RespostaFake:
    def __init__(self, dados):
        self.status_code, self._dados, self.text = 200, dados, ""

    def json(self):
        return self._dados


class BloqueiosNoRoteamentoTests(SimpleTestCase):
    BLOQUEIO = {"id": 9, "lat": -22.0, "lng": -47.005, "raio_m": 35}
    RETA = [[-47.0, -22.0], [-47.01, -22.0]]                     # passa em cima do bloqueio
    VOLTA = [[-47.0, -22.0], [-47.005, -21.997], [-47.01, -22.0]]  # contorna pela paralela

    def test_osrm_contorna_bloqueio_com_ponto_de_passagem(self):
        pedidos = []

        async def get_fake(self_cliente, url, params=None):
            pedidos.append(url)
            return _RespostaFake(_rota_osrm_fake(BloqueiosNoRoteamentoTests.VOLTA if len(pedidos) > 1
                                                 else BloqueiosNoRoteamentoTests.RETA))

        with patch("rota_fuga.roteamento.config.ORS_API_KEY", ""), patch("httpx.AsyncClient.get", get_fake):
            rota = async_to_sync(calcular_rota)((-22.0, -47.0), (-22.0, -47.01), "pe", [], [self.BLOQUEIO])

        self.assertEqual(rota["bloqueios_cruzados"], [])
        self.assertTrue(rota["contorna_bloqueio"])
        self.assertEqual(pedidos[1].count(";"), 2)  # origem;via;destino

    def test_rota_sem_bloqueio_nao_faz_pedido_extra(self):
        pedidos = []

        async def get_fake(self_cliente, url, params=None):
            pedidos.append(url)
            return _RespostaFake(_rota_osrm_fake(BloqueiosNoRoteamentoTests.VOLTA))

        with patch("rota_fuga.roteamento.config.ORS_API_KEY", ""), patch("httpx.AsyncClient.get", get_fake):
            rota = async_to_sync(calcular_rota)((-22.0, -47.0), (-22.0, -47.01), "pe", [], [self.BLOQUEIO])
        self.assertEqual(len(pedidos), 1)
        self.assertEqual(rota["bloqueios_cruzados"], [])

    def test_passos_sem_chegada_no_ponto_de_passagem(self):
        pernas = [
            {"steps": [{"maneuver": {"type": "depart"}, "name": "Rua A", "distance": 10},
                       {"maneuver": {"type": "arrive"}, "distance": 0}]},
            {"steps": [{"maneuver": {"type": "depart"}, "name": "Rua B", "distance": 10},
                       {"maneuver": {"type": "arrive"}, "distance": 0}]},
        ]
        instrucoes = [p["instrucao"] for p in _passos_osrm(pernas)]
        self.assertEqual(instrucoes, ["Siga na Rua A", "Você chegou ao destino estimado da simulação"])

    def test_bloqueio_em_cima_da_partida_nao_entra_no_desvio(self):
        async def bloqueios_mock():
            return [{"id": 1, "lat": -22.0, "lng": -47.0, "raio_m": 35}, self.BLOQUEIO]

        with patch("rota_fuga.servico.carregar_bloqueios", bloqueios_mock):
            perto, avisos = async_to_sync(servico._bloqueios_para_desvio)(-22.0, -47.0)
        self.assertEqual([b["id"] for b in perto], [9])
        self.assertEqual(avisos, [])

    def test_falha_ao_ler_bloqueios_nao_impede_rota(self):
        async def bloqueios_mock():
            raise RuntimeError("banco fora")

        with patch("rota_fuga.servico.carregar_bloqueios", bloqueios_mock):
            perto, avisos = async_to_sync(servico._bloqueios_para_desvio)(-22.0, -47.0)
        self.assertEqual(perto, [])
        self.assertEqual(len(avisos), 1)


# ── Pontos de segurança da Defesa Civil ───────────────────────────────────────
from rota_fuga.models import PontoSeguranca


class PontosSegurancaApiTests(TestCase):
    def setUp(self):
        _usuario("cidada@example.invalid", token="token-cidada")
        _usuario("dc2@example.invalid", defesa_civil=True, token="token-dc2")
        self.ativo = PontoSeguranca.objects.create(nome="Escola Alta", latitude=-22.35, longitude=-47.37)
        self.inativo = PontoSeguranca.objects.create(nome="Ginásio", latitude=-22.34, longitude=-47.36, ativo=False)

    def enviar(self, metodo, url, token=None, **dados):
        extra = {"HTTP_AUTHORIZATION": f"Bearer {token}"} if token else {}
        return getattr(self.client, metodo)(url, dados, content_type="application/json", **extra)

    def test_publico_ve_so_os_ativos(self):
        resposta = self.client.get("/pontos-seguranca/")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual([p["nome"] for p in resposta.json()], ["Escola Alta"])

    def test_defesa_civil_ve_todos(self):
        resposta = self.client.get("/pontos-seguranca/", HTTP_AUTHORIZATION="Bearer token-dc2")
        self.assertEqual({p["nome"] for p in resposta.json()}, {"Escola Alta", "Ginásio"})

    def test_so_defesa_civil_cadastra_edita_e_remove(self):
        novo = {"nome": "Igreja Matriz", "tipo": "abrigo", "latitude": -22.36, "longitude": -47.38, "capacidade": 200}
        self.assertEqual(self.enviar("post", "/pontos-seguranca/", **novo).status_code, 401)
        self.assertEqual(self.enviar("post", "/pontos-seguranca/", "token-cidada", **novo).status_code, 403)
        criado = self.enviar("post", "/pontos-seguranca/", "token-dc2", **novo)
        self.assertEqual(criado.status_code, 201)
        self.assertEqual(criado.json()["tipo_rotulo"], "Abrigo")
        url = f"/pontos-seguranca/{criado.json()['id']}/"
        self.assertEqual(self.enviar("patch", url, "token-cidada", ativo=False).status_code, 403)
        self.assertEqual(self.enviar("patch", url, "token-dc2", ativo=False).status_code, 200)
        self.assertEqual(self.enviar("delete", url, "token-dc2").status_code, 204)

    def test_nome_obrigatorio_e_coordenada_valida(self):
        resposta = self.enviar("post", "/pontos-seguranca/", "token-dc2", nome="  ", latitude=-200, longitude=0)
        self.assertEqual(resposta.status_code, 400)
        self.assertIn("nome", resposta.json())
        self.assertIn("latitude", resposta.json())


class RotaParaPontoSegurancaTests(SimpleTestCase):
    ZONA = {"id": 1, "lat": -22.0, "lng": -47.0, "raio_m": 300, "descricao": "Z", "rio": "R", "cidade": "C"}
    PERTO = {"id": 10, "nome": "Escola Alta", "tipo": "Abrigo", "endereco": "Rua A, 1", "lat": -22.0, "lng": -46.99,
             "capacidade": 100, "instrucoes": ""}
    LONGE = {**PERTO, "id": 11, "nome": "Ginásio", "lng": -46.97}
    DENTRO_DO_RISCO = {**PERTO, "id": 12, "nome": "Praça", "lng": -47.0005}

    def planejar(self, pontos):
        async def zonas_mock(forcar=False):
            return [self.ZONA]

        async def bloqueios_mock():
            return []

        async def pontos_mock():
            return pontos

        async def rota_mock(origem, destino, modo, zonas, bloqueios=()):
            return {"provedor": "osrm", "desvia_zonas": False, "zonas_cruzadas": [], "bloqueios_cruzados": [],
                    "geometria": {"type": "LineString", "coordinates": [[origem[1], origem[0]], [destino[1], destino[0]]]},
                    "distancia_m": 1200, "duracao_s": 900,
                    "passos": [{"instrucao": "Siga", "distancia_m": 1200}, {"instrucao": "Chegou", "distancia_m": 0}]}

        async def estimado_mock(lat, lng, zonas):
            return [{"lat": -22.02, "lng": -47.0, "nome": "Destino estimado", "tipo": "Ponto de demonstração",
                     "distancia_linha_reta_m": 2000, "distancia_risco_m": 1700, "nota": 0.5}], []

        async def endereco_mock(lat, lng):
            return "Rua estimada"

        with patch("rota_fuga.servico.carregar_zonas", zonas_mock), \
                patch("rota_fuga.servico.carregar_bloqueios", bloqueios_mock), \
                patch("rota_fuga.servico.carregar_pontos_seguranca", pontos_mock), \
                patch("rota_fuga.servico.calcular_rota", rota_mock), \
                patch("rota_fuga.servico.area_mais_segura", estimado_mock), \
                patch("rota_fuga.servico.nome_do_local", endereco_mock):
            return async_to_sync(servico.planejar_fuga)(-22.0, -47.0, "pe")

    def test_leva_ao_ponto_de_seguranca_mais_perto(self):
        r = self.planejar([self.LONGE, self.PERTO])
        self.assertEqual(r["tipo_destino"], "ponto_seguranca")
        self.assertEqual(r["destino"]["ponto_seguranca_id"], 10)
        self.assertEqual(r["destino"]["endereco"], "Rua A, 1")
        self.assertEqual(r["rota"]["passos"][-1]["instrucao"], "Você chegou ao ponto de segurança: Escola Alta")

    def test_ignora_ponto_dentro_da_area_de_risco(self):
        r = self.planejar([self.DENTRO_DO_RISCO, self.LONGE])
        self.assertEqual(r["destino"]["ponto_seguranca_id"], 11)
        self.assertTrue(any("dentro de uma área de risco" in a for a in r["avisos"]))

    def test_sem_ponto_de_seguranca_usa_estimativa_com_aviso(self):
        r = self.planejar([])
        self.assertEqual(r["tipo_destino"], "estimado")
        self.assertIn(servico.AVISO_SEM_PONTO_SEGURANCA, r["avisos"])
