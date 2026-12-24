import pytest

from app.banco import repo_contas
from app.banco.conexao import banco
from app.servicos import admin, contas
from tests.conftest import PESSOAIS, Cliente, contar


@pytest.mark.parametrize("perfil,esperado", [("dono", 200), ("editor", 200), ("leitor", 403)])
def test_quem_pode_editar(org_a, perfil, esperado):
    formulario = org_a.formulario()
    navegador = org_a.cliente(perfil)
    assert navegador.get(f"/formularios/{formulario['id']}/editor").status_code == esperado
    assert navegador.get(f"/formularios/{formulario['id']}/respostas").status_code == 200


def test_leitor_nao_cria_nem_apaga(app, org_a):
    formulario = org_a.formulario()
    leitor = org_a.cliente("leitor")
    for url in ("/formularios", f"/formularios/{formulario['id']}/excluir",
                f"/formularios/{formulario['id']}/respostas/excluir-todas"):
        assert leitor.post(url).status_code == 403
    assert contar(app, "formularios", org_a.id) == 1


@pytest.mark.parametrize("perfil", ["editor", "leitor"])
def test_so_o_dono_gerencia_equipe_plano_e_conta(org_a, perfil):
    navegador = org_a.cliente(perfil)
    for url in ("/equipe", "/plano", "/conta"):
        assert navegador.get(url).status_code == 403
    assert navegador.post("/equipe", {"email": "z@z.test", "perfil": "dono"}).status_code == 403
    assert navegador.post("/plano/assinar", {"plano_id": 2}).status_code == 403


def test_dono_nao_rebaixa_a_si_mesmo(app, org_a):
    org_a.cliente().post(f"/equipe/{org_a.usuarios['dono']}/perfil", {"perfil": "leitor"})
    with app.app_context():
        assert repo_contas.usuario_por_id(org_a.usuarios["dono"])["perfil"] == "dono"


def test_admin_e_clientes_ficam_separados(app, org_a):
    assert org_a.cliente().get("/admin").status_code == 403
    with app.app_context():
        contas.criar_administrador("Adm", "adm@p.test", "senha-adm-123")
        banco().confirmar()
    adm = Cliente(app)
    adm.entrar("adm@p.test", "senha-adm-123")
    assert adm.get("/admin").status_code == 200
    assert adm.get("/admin/planos").status_code == 200
    assert adm.get("/painel").status_code == 403

    cliente = org_a.cliente()
    adm.post(f"/admin/organizacoes/{org_a.id}/bloqueio", {"bloquear": "1"})
    assert cliente.get("/painel").status_code == 403
    with app.app_context():
        assert admin.visao_geral()["organizacoes"][0]["bloqueada"] == 1


def test_banco_novo_ja_permite_cadastro(app):
    resposta = Cliente(app).post("/cadastrar", {
        "organizacao": "Nova", "nome": "Nina Souza", "email": "nina@nova.test", **PESSOAIS,
        "senha": "senha-de-teste-123", "plano": "gratis", "aceite": "1"})
    assert resposta.status_code == 302
