"""CPF, telefone, endereço, opção "Outra", imagens e anexos."""
import io

import pytest

from app.banco import repo_formularios, repo_planos
from app.banco.conexao import banco
from app.servicos import cobranca, formularios, relatorios
from app.servicos.erros import LimiteDoPlano
from tests.conftest import Cliente, Org, contar, responder

PDF = b"%PDF-1.4 conteudo de teste"
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32
ANEXO = [{"tipo": "anexo", "titulo": "documento", "config": {}}]


@pytest.fixture
def pro(app):
    return Org(app, "pro", plano="profissional")


def _valores(app):
    with app.app_context():
        return [l["valor"] for l in banco().todos("SELECT valor FROM itens_resposta ORDER BY id")]


def _enviar(app, formulario, campos):
    dados = {nome.replace("#", str(formulario["perguntas"][0])): v for nome, v in campos.items()}
    return Cliente(app).post(f"/f/{formulario['token']}", dados)


@pytest.mark.parametrize("tipo, enviado, gravado", [
    ("cpf", "11144477735", "111.444.777-35"),
    ("telefone", "31999990000", "(31) 99999-0000"),
    ("telefone", "(31) 3333-4444", "(31) 3333-4444"),
])
def test_dado_pessoal_validado_e_formatado(app, org_a, tipo, enviado, gravado):
    formulario = org_a.formulario([{"tipo": tipo, "titulo": "x", "config": {}}])
    assert responder(app, formulario, [enviado]).status_code == 302
    assert _valores(app) == [gravado]


@pytest.mark.parametrize("tipo, enviado", [("cpf", "111.444.777-00"), ("telefone", "12345")])
def test_dado_pessoal_invalido_e_recusado(app, org_a, tipo, enviado):
    formulario = org_a.formulario([{"tipo": tipo, "titulo": "x", "config": {}}])
    assert responder(app, formulario, [enviado]).status_code == 400
    assert _valores(app) == []


def _endereco(**mudancas):
    campos = {"cep": "01001-000", "logradouro": "praça da sé", "numero": "10", "complemento": "",
              "bairro": "sé", "cidade": "são paulo", "uf": "SP", **mudancas}
    return {f"p_#_{c}": v for c, v in campos.items()}


def test_endereco_completo_vira_uma_linha(app, org_a):
    formulario = org_a.formulario([{"tipo": "endereco", "titulo": "x", "config": {}}])
    assert _enviar(app, formulario, _endereco()).status_code == 302
    assert _valores(app) == ["PRAÇA DA SÉ, 10, SÉ, SÃO PAULO - SP, CEP 01001-000"]


@pytest.mark.parametrize("mudanca", [{"numero": ""}, {"cep": "99999999"}, {"cidade": "Curitiba"}])
def test_endereco_errado_e_recusado(app, org_a, mudanca):
    formulario = org_a.formulario([{"tipo": "endereco", "titulo": "x", "config": {}}])
    pagina = _enviar(app, formulario, _endereco(**mudanca))
    assert pagina.status_code == 400 and 'value="praça da sé"' in pagina.get_data(as_text=True)
    assert _valores(app) == []


def test_opcao_outra(app, org_a):
    formulario = org_a.formulario([
        {"tipo": "multipla", "titulo": "cor?", "config": {"opcoes": ["azul"], "outra": True}}])
    assert _enviar(app, formulario, {"p_#": "__outra__", "p_#_outra": ""}).status_code == 400
    assert _enviar(app, formulario, {"p_#": "__outra__", "p_#_outra": "verde"}).status_code == 302
    assert _valores(app) == ["OUTRA: VERDE"]
    with app.app_context():
        bloco = relatorios.resumo(org_a.id, formulario["id"])["blocos"][0]
    assert bloco["outras"] == ["VERDE"]
    assert [(d["rotulo"], d["total"]) for d in bloco["dados"]] == [("AZUL", 0), ("OUTRA", 1)]


def test_sem_a_opcao_outra_nao_aceita_texto_livre(app, org_a):
    formulario = org_a.formulario([
        {"tipo": "multipla", "titulo": "cor?", "config": {"opcoes": ["azul"]}}])
    assert _enviar(app, formulario, {"p_#": "OUTRA: verde"}).status_code == 400


def test_anexo_so_no_plano_com_anexos(app):
    basico = Org(app, "bas", plano="basico")
    with pytest.raises(LimiteDoPlano):
        basico.formulario(ANEXO)


def test_anexo_e_guardado_e_so_a_propria_organizacao_baixa(app, pro, org_b):
    formulario = pro.formulario(ANEXO)
    resposta = _enviar(app, formulario, {"p_#": (io.BytesIO(PDF), "meu rg.pdf")})
    assert resposta.status_code == 302 and _valores(app) == ["meu rg.pdf"]
    url = f"/formularios/{formulario['id']}/anexos/1"
    arquivo = pro.cliente("leitor").get(url)
    assert arquivo.data == PDF and "attachment" in arquivo.headers["Content-Disposition"]
    assert org_b.cliente().get(url).status_code == 404
    assert Cliente(app).get(url).status_code == 302
    pro.cliente().post(f"/formularios/{formulario['id']}/respostas/excluir-todas")
    assert contar(app, "anexos", pro.id) == 0


@pytest.mark.parametrize("nome, conteudo", [
    ("virus.exe", b"MZ123"), ("pagina.pdf", b"<script>alert(1)</script>"),
    ("grande.pdf", PDF + b"0" * (5 * 1024 * 1024)),
])
def test_anexo_recusado(app, pro, nome, conteudo):
    formulario = pro.formulario(ANEXO)
    assert _enviar(app, formulario, {"p_#": (io.BytesIO(conteudo), nome)}).status_code == 400
    assert contar(app, "respostas", pro.id) == 0


def test_quem_perde_o_plano_nao_recebe_mais_anexos(app, pro):
    formulario = pro.formulario([{"tipo": "curta", "titulo": "nome", "config": {}}] + ANEXO)
    with app.app_context():
        basico = repo_planos.plano_por_codigo("basico")["id"]
        banco().executar("UPDATE assinaturas SET plano_id = ?", (basico,))
        banco().confirmar()
    pagina = Cliente(app).get(f"/f/{formulario['token']}").get_data(as_text=True)
    assert "NOME" in pagina and 'type="file"' not in pagina
    assert responder(app, formulario, ["ana"]).status_code == 302


def _imagens(app):
    with app.app_context():
        return banco().um("SELECT COUNT(*) AS n FROM imagens")["n"]


def test_imagem_na_pergunta(app, org_a, org_b):
    formulario = org_a.formulario()
    url = f"/formularios/{formulario['id']}/imagem-pergunta"
    navegador = org_a.cliente()
    enviada = navegador.post(url, {"imagem": (io.BytesIO(PNG), "a.png")}).get_json()
    assert org_b.cliente().post(url, {"imagem": (io.BytesIO(PNG), "a.png")}).status_code == 404

    def salvar(org, alvo, versao, imagem):
        with app.app_context():
            formularios.salvar(org.dados(), alvo["id"], {"titulo": "t", "versao": versao, "secoes": [
                {"perguntas": [{"tipo": "curta", "titulo": "q",
                                "config": {"imagem": imagem}}]}]})
            banco().confirmar()
            return repo_formularios.secoes(org.id, alvo["id"])[0]["perguntas"][0]["config"]

    assert salvar(org_a, formulario, 2, enviada["id"])["imagem"] == enviada["id"]
    assert enviada["url"] in Cliente(app).get(f"/f/{formulario['token']}").get_data(as_text=True)
    # Outra organização não consegue usar a imagem pelo número.
    assert "imagem" not in salvar(org_b, org_b.formulario(), 2, enviada["id"])
    with app.app_context():
        formularios.duplicar(org_a.dados(), formulario["id"])
        banco().confirmar()
    assert _imagens(app) == 2
    navegador.post(f"/formularios/{formulario['id']}/excluir")
    assert _imagens(app) == 1
