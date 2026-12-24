"""Nenhuma organização pode ver nem alterar dados de outra."""
import pytest

from tests.conftest import contar, responder

ROTAS_GET = [
    "/formularios/{f}/editor", "/formularios/{f}/previa", "/formularios/{f}/respostas",
    "/formularios/{f}/respostas/lista", "/formularios/{f}/exportar.csv",
    "/formularios/{f}/exportar.xlsx",
]
ROTAS_POST = [
    "/formularios/{f}/duplicar", "/formularios/{f}/excluir", "/formularios/{f}/abrir",
    "/formularios/{f}/fechar", "/formularios/{f}/imagem", "/formularios/{f}/respostas/{r}/excluir",
    "/formularios/{f}/respostas/excluir-todas",
]


@pytest.fixture
def alvo(app, org_b):
    formulario = org_b.formulario()
    assert responder(app, formulario, ["informação sigilosa"]).status_code == 302
    return formulario


@pytest.mark.parametrize("rota", ROTAS_GET)
def test_nao_le_formulario_de_outra_organizacao(org_a, alvo, rota):
    resposta = org_a.cliente().get(rota.format(f=alvo["id"]))
    assert resposta.status_code == 404
    assert b"sigilosa" not in resposta.data.lower() and b"beta" not in resposta.data.lower()


@pytest.mark.parametrize("rota", ROTAS_POST)
def test_nao_altera_formulario_de_outra_organizacao(app, org_a, org_b, alvo, rota):
    org_a.cliente().post(rota.format(f=alvo["id"], r=1), {"remover": "1"})
    assert contar(app, "formularios", org_b.id) == 1
    assert contar(app, "formularios", org_a.id) == 0
    assert contar(app, "respostas", org_b.id) == 1
    assert org_b.cliente().get(f"/formularios/{alvo['id']}/previa").status_code == 200


def test_nao_salva_por_cima_nem_rouba_pergunta_alheia(app, org_a, org_b, alvo):
    a = org_a.cliente()
    corpo = {"titulo": "invadido", "versao": 2, "secoes": [{"perguntas": []}]}
    assert a.post(f"/formularios/{alvo['id']}/salvar", json=corpo).status_code == 404

    # Salvando o próprio formulário com o id de uma pergunta de outra organização.
    meu = org_a.formulario()
    corpo = {"titulo": "meu", "versao": 2, "secoes": [{"perguntas": [
        {"id": alvo["perguntas"][0], "tipo": "curta", "titulo": "capturada", "config": {}}]}]}
    assert a.post(f"/formularios/{meu['id']}/salvar", json=corpo).status_code == 200
    lista = org_b.cliente().get(f"/formularios/{alvo['id']}/respostas/lista").get_data(as_text=True)
    assert "SEGREDO DE BETA" in lista and "SIGILOSA" in lista and "CAPTURADA" not in lista


def test_apagar_resposta_de_outro_pelo_proprio_formulario(app, org_a, org_b, alvo):
    meu = org_a.formulario()
    assert org_a.cliente().post(f"/formularios/{meu['id']}/respostas/1/excluir").status_code == 404
    assert contar(app, "respostas", org_b.id) == 1


def test_painel_e_equipe_mostram_so_o_que_e_seu(org_a, alvo):
    navegador = org_a.cliente()
    for url in ("/painel", "/equipe", "/plano", "/conta"):
        assert "beta" not in navegador.get(url).get_data(as_text=True).lower()


def test_nao_mexe_em_usuario_de_outra_organizacao(app, org_a, org_b):
    navegador = org_a.cliente()
    vitima = org_b.usuarios["editor"]
    assert navegador.post(f"/equipe/{vitima}/remover").status_code == 404
    navegador.post(f"/equipe/{vitima}/perfil", {"perfil": "dono"})
    assert contar(app, "usuarios", org_b.id) == 3
    assert org_b.cliente("editor").get("/equipe").status_code == 403


def test_excluir_conta_apaga_tudo_e_so_dela(app, org_a, org_b, alvo):
    meu = org_a.formulario()
    responder(app, meu, ["x"])
    org_a.cliente().post("/conta/excluir", {"confirmacao": "Org alfa", "senha": "senha-de-teste-123"})
    for tabela in ("usuarios", "formularios", "secoes", "perguntas", "respostas",
                   "itens_resposta", "uso_mensal"):
        assert contar(app, tabela, org_a.id) == 0, tabela
    assert contar(app, "respostas", org_b.id) == 1
