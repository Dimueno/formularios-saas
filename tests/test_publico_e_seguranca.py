"""Encerramento, uma resposta por pessoa, anti-robô, CSRF, login e e-mail."""
from pathlib import Path

from app.banco.conexao import banco
from tests.conftest import SENHA, Cliente, Org, contar, responder


def test_fechado_nao_recebe(app, org_a):
    formulario = org_a.formulario()
    org_a.cliente().post(f"/formularios/{formulario['id']}/fechar")
    assert responder(app, formulario, ["x"]).status_code == 403
    assert contar(app, "respostas", org_a.id) == 0


def test_data_de_encerramento(app, org_a):
    formulario = org_a.formulario()
    with app.app_context():
        banco().executar("UPDATE formularios SET encerra_em = '2000-01-01T00:00:00'")
        banco().confirmar()
    pagina = Cliente(app).get(f"/f/{formulario['token']}").get_data(as_text=True)
    assert "prazo para responder" in pagina
    assert responder(app, formulario, ["x"]).status_code == 403


def test_uma_resposta_por_pessoa(app, org_a):
    formulario = org_a.formulario(uma_resposta=True)
    pessoa = Cliente(app)
    assert responder(app, formulario, ["1"], pessoa).status_code == 302
    assert responder(app, formulario, ["2"], pessoa).status_code == 409
    assert responder(app, formulario, ["3"]).status_code == 409  # sem cookie, mesmo aparelho
    assert contar(app, "respostas", org_a.id) == 1


def test_campo_anti_robo_descarta(app, org_a):
    formulario = org_a.formulario()
    assert responder(app, formulario, ["spam"], website="http://spam").status_code == 302
    assert contar(app, "respostas", org_a.id) == 0


def test_csrf_obrigatorio(app, org_a):
    formulario = org_a.formulario()
    cru = app.test_client()
    assert cru.post(f"/f/{formulario['token']}", data={}).status_code == 400
    assert cru.post("/entrar", data={"email": "a", "senha": "b"}).status_code == 400
    logado = org_a.cliente()
    assert logado.http.post(f"/formularios/{formulario['id']}/excluir",
                            data={"csrf": "errado"}).status_code == 400


def test_limite_de_tentativas_de_login(app, org_a):
    navegador = Cliente(app)
    for _ in range(5):
        navegador.entrar("dono@alfa.test", "errada")
    resposta = navegador.entrar("dono@alfa.test", SENHA)
    assert resposta.status_code == 200 and "Muitas tentativas" in resposta.get_data(as_text=True)


def test_senha_guardada_com_hash(app, org_a):
    with app.app_context():
        for linha in banco().todos("SELECT senha_hash FROM usuarios"):
            assert SENHA not in linha["senha_hash"]


def test_login_nao_redireciona_para_fora(app, org_a):
    navegador = Cliente(app)
    resposta = navegador.post("/entrar?proximo=//exemplo.com",
                              {"email": "dono@alfa.test", "senha": SENHA})
    assert resposta.headers["Location"] == "/painel"


def test_texto_do_usuario_e_escapado(app, org_a):
    formulario = org_a.formulario()
    responder(app, formulario, ["<script>alert(1)</script>"])
    pagina = org_a.cliente().get(f"/formularios/{formulario['id']}/respostas/lista")
    assert b"<script>alert" not in pagina.data


def test_aviso_de_resposta_nova_nao_leva_o_conteudo(app):
    org = Org(app, "gama", plano="basico")
    formulario = org.formulario(avisar_email=True)
    pasta = Path(app.config["PASTA_EMAILS"])
    antes = set(pasta.glob("*.eml"))  # convites da equipe
    responder(app, formulario, ["conteudo-reservado"])
    novos = set(pasta.glob("*.eml")) - antes
    assert len(novos) == 2  # dono e editor
    assert all(b"conteudo-reservado" not in e.read_bytes() for e in novos)
