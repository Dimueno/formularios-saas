"""Regras de senha, troca e recuperação, dados pessoais e CEP."""
import pytest

from app.banco import repo_contas
from app.banco.conexao import banco
from app.servicos import cep, contas, pessoais, senhas, texto
from app.servicos.erros import ErroNegocio
from tests.conftest import PESSOAIS, SENHA, Cliente, responder

NOVA = "Outra@Senha9"


def _cadastro(app, **mudancas):
    dados = {"organizacao": "Nova", "nome": "Nina Souza", "email": "nina@nova.test",
             "senha": NOVA, "plano": "gratis", "aceite": "1", **PESSOAIS, **mudancas}
    navegador = Cliente(app)
    return navegador, navegador.post("/cadastrar", dados)


def _pessoas(app):
    with app.app_context():
        return banco().um("SELECT COUNT(*) AS n FROM usuarios")["n"]


@pytest.mark.parametrize("senha", ["Ab1@xyz", "abcdefg@", "1234567@", "abcd1234"])
def test_senha_fraca_e_recusada(app, senha):
    with app.app_context(), pytest.raises(ErroNegocio):
        senhas.validar_forca(senha)


def test_senha_com_tudo_e_aceita(app):
    with app.app_context():
        senhas.validar_forca("abc123#x")


@pytest.mark.parametrize("campo, valor", [
    ("senha", "semnumero@"), ("nome", "Nina"), ("cpf", "111.111.111-11"),
    ("cpf", "111.444.777-00"), ("telefone", "9999-9999"), ("nascimento", "2999-01-01"),
    ("nascimento", "20/05/1990"), ("cep", "123"), ("cep", "99999-999"), ("numero", ""),
    ("cidade", "Curitiba"), ("uf", "XX"),
])
def test_cadastro_recusa_dado_invalido_sem_criar_nada(app, campo, valor):
    _, resposta = _cadastro(app, **{campo: valor})
    assert resposta.status_code == 200
    assert _pessoas(app) == 0


def test_cadastro_guarda_os_dados_limpos(app):
    _, resposta = _cadastro(app)
    assert resposta.status_code == 302
    with app.app_context():
        dados = repo_contas.dados_pessoais(repo_contas.usuario_por_email("nina@nova.test")["id"])
    assert (dados["cpf"], dados["telefone"], dados["cep"]) == ("111.444.777-35", "31999999999", "01001000")


def test_sem_o_servico_de_cep_vale_o_digitado(app):
    def fora_do_ar(_cep):
        raise cep.CepIndisponivel
    app.config["BUSCA_CEP"] = fora_do_ar
    _, resposta = _cadastro(app, cep="30140071", cidade="Belo Horizonte", uf="MG")
    assert resposta.status_code == 302
    assert Cliente(app).get("/cep/30140071").status_code == 503


def test_busca_de_cep_tem_resposta_e_limite(app):
    navegador = Cliente(app)
    assert navegador.get("/cep/01001-000").get_json()["cidade"] == "São Paulo"
    assert navegador.get("/cep/99999999").status_code == 404
    for _ in range(98):
        navegador.get("/cep/01001000")
    assert navegador.get("/cep/01001000").status_code == 429


def test_cpf():
    assert pessoais.cpf_valido("111.444.777-35")
    assert not pessoais.cpf_valido("111.444.777-36")


def test_trocar_senha_derruba_as_outras_sessoes(app, org_a):
    este, outro = org_a.cliente(), org_a.cliente()
    este.post("/perfil/senha", {"atual": SENHA, "senha": NOVA, "confirmacao": NOVA})
    assert este.get("/painel").status_code == 200
    assert outro.get("/painel").status_code == 302
    assert Cliente(app).entrar("dono@alfa.test", SENHA).status_code == 200
    assert Cliente(app).entrar("dono@alfa.test", NOVA).status_code == 302


@pytest.mark.parametrize("atual, nova, confirmacao", [
    ("errada", NOVA, NOVA), (SENHA, NOVA, NOVA + "x"), (SENHA, "fraca", "fraca")])
def test_troca_recusada_mantem_a_senha(app, org_a, atual, nova, confirmacao):
    org_a.cliente().post("/perfil/senha",
                         {"atual": atual, "senha": nova, "confirmacao": confirmacao})
    assert Cliente(app).entrar("dono@alfa.test", SENHA).status_code == 302


def _link(app, email):
    with app.app_context():
        link = senhas.gerar_link(repo_contas.usuario_por_email(email))
        banco().confirmar()
    return "/senha/redefinir/" + link.rsplit("/", 1)[1]


def test_link_de_recuperacao_funciona_uma_vez(app, org_a):
    url = _link(app, "dono@alfa.test")
    navegador = Cliente(app)
    navegador.post(url, {"senha": NOVA, "confirmacao": NOVA})
    assert Cliente(app).entrar("dono@alfa.test", NOVA).status_code == 302
    assert navegador.get(url).status_code == 404


def test_link_vencido_nao_funciona(app, org_a):
    url = _link(app, "dono@alfa.test")
    with app.app_context():
        banco().executar("UPDATE redefinicoes SET expira_em = '2000-01-01T00:00:00'")
        banco().confirmar()
    assert Cliente(app).get(url).status_code == 404


def test_esqueci_nao_revela_quem_tem_conta(app, org_a, tmp_path):
    pasta = tmp_path / "emails"
    antes = len(list(pasta.glob("*.eml")))
    paginas = [Cliente(app).post("/senha/esqueci", {"email": e}, follow_redirects=True)
               .get_data(as_text=True).split("<main")[1]
               for e in ("dono@alfa.test", "ninguem@alfa.test")]
    assert paginas[0] == paginas[1]
    assert len(list(pasta.glob("*.eml"))) == antes + 1


def test_dono_so_recupera_senha_da_propria_equipe(app, org_a, org_b):
    navegador = org_a.cliente()
    assert navegador.post(f"/equipe/{org_b.usuarios['editor']}/senha").status_code == 404
    assert navegador.post(f"/equipe/{org_a.usuarios['editor']}/senha").status_code == 302
    editor = org_a.cliente("editor")
    assert editor.post(f"/equipe/{org_a.usuarios['leitor']}/senha").status_code == 403


def test_perfil_mostra_so_os_proprios_dados(app, org_a):
    navegador = org_a.cliente("leitor")
    navegador.post("/perfil/dados", {"nome": "Lia Ramos", **PESSOAIS, "numero": "777"})
    assert 'value="777"' in navegador.get("/perfil").get_data(as_text=True)
    assert 'value="777"' not in org_a.cliente().get("/perfil").get_data(as_text=True)


def test_excluir_usuario_apaga_os_dados_pessoais(app, org_a):
    org_a.cliente().post(f"/equipe/{org_a.usuarios['editor']}/remover")
    with app.app_context():
        assert repo_contas.dados_pessoais(org_a.usuarios["editor"]) is None


def test_dados_do_cadastro_saem_no_padrao(app):
    _cadastro(app, organizacao="escola são joão", nome="nina de souza", email="Nina@Nova.TEST",
              complemento="apto 2b", cpf="11144477735")
    with app.app_context():
        usuario = repo_contas.usuario_por_email("nina@nova.test")
        assert usuario["nome"] == "NINA DE SOUZA"
        assert repo_contas.organizacao(usuario["organizacao_id"])["nome"] == "ESCOLA SÃO JOÃO"
        dados = repo_contas.dados_pessoais(usuario["id"])
        assert (dados["cpf"], dados["complemento"]) == ("111.444.777-35", "APTO 2B")


def test_formulario_e_respostas_saem_no_padrao(app, org_a):
    formulario = org_a.formulario([
        {"tipo": "curta", "titulo": "cidade natal?", "config": {}},
        {"tipo": "email", "titulo": "seu e-mail", "config": {}},
        {"tipo": "multipla", "titulo": "gostou?", "config": {"opcoes": ["sim", "não"]}}])
    assert responder(app, formulario, ["são paulo", "Maria@Provedor.COM", "NÃO"]).status_code == 302
    with app.app_context():
        valores = [l["valor"] for l in banco().todos("SELECT valor FROM itens_resposta ORDER BY id")]
        assert valores == ["SÃO PAULO", "maria@provedor.com", "NÃO"]
        assert banco().um("SELECT titulo FROM perguntas ORDER BY id")["titulo"] == "CIDADE NATAL?"


def test_conversao_dos_dados_antigos(app, org_a):
    formulario = org_a.formulario([
        {"tipo": "multipla", "titulo": "a", "config": {"opcoes": ["x"]}}])
    with app.app_context():
        banco().executar("UPDATE perguntas SET config = ?",
                         ('{"opcoes": ["Não", "Sim"], "saltos": {"Não": "fim"}}',))
        banco().executar("UPDATE usuarios SET nome = 'joão' WHERE id = ?", (org_a.usuarios["dono"],))
        texto.padronizar_banco()
        texto.padronizar_banco()
        assert repo_contas.usuario_por_id(org_a.usuarios["dono"])["nome"] == "JOÃO"
        config = banco().um("SELECT config FROM perguntas")["config"]
        assert '"NÃO": "fim"' in config and '["NÃO", "SIM"]' in config
    assert formulario
