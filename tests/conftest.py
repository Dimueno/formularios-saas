import re

import pytest

from app import criar_app
from app.banco import repo_contas, repo_formularios, repo_planos
from app.banco.conexao import banco
from app.servicos import cobranca, contas, formularios

SENHA = "senha-de-teste-123"
ENDERECO = {"cep": "01001000", "logradouro": "Praça da Sé", "numero": "1", "complemento": "",
            "bairro": "Sé", "cidade": "São Paulo", "uf": "SP"}
PESSOAIS = {"cpf": "111.444.777-35", "telefone": "(31) 9 9999-9999", "nascimento": "1990-05-20",
            **ENDERECO}


def cep_de_teste(cep):
    """Substitui o ViaCEP: os testes não usam a internet."""
    if cep == "01001000":
        return {"logradouro": "Praça da Sé", "bairro": "Sé", "localidade": "São Paulo", "uf": "SP"}
    return {"erro": True}


@pytest.fixture
def app(tmp_path):
    aplicacao = criar_app({
        "TESTING": True,
        "AMBIENTE": "teste",
        "SECRET_KEY": "chave-so-dos-testes",
        "BANCO_URL": f"sqlite:///{tmp_path / 'teste.db'}",
        "PASTA_EMAILS": str(tmp_path / "emails"),
        "SMTP_HOST": "",
        "MEIO_PAGAMENTO": "simulado",
        "PROXIES": 0,
        "BUSCA_CEP": cep_de_teste,
    })
    return aplicacao


class Cliente:
    """Navegador de teste que envia o token CSRF sozinho."""

    def __init__(self, app):
        self.http = app.test_client()

    def token(self):
        with self.http.session_transaction() as sessao:
            sessao.setdefault("csrf", "token-de-teste")
            return sessao["csrf"]

    def get(self, url, **kwargs):
        return self.http.get(url, **kwargs)

    def post(self, url, data=None, **kwargs):
        if "json" in kwargs:
            kwargs.setdefault("headers", {})["X-CSRF-Token"] = self.token()
            return self.http.post(url, **kwargs)
        return self.http.post(url, data={**(data or {}), "csrf": self.token()}, **kwargs)

    def entrar(self, email, senha=SENHA):
        return self.post("/entrar", {"email": email, "senha": senha})


class Org:
    """Uma organização pronta, com dono, editor, leitor e um formulário aberto."""

    def __init__(self, app, apelido, plano=None):
        self.app = app
        self.apelido = apelido
        with app.app_context():
            dono = contas.cadastrar(f"Org {apelido}", f"Dono {apelido}",
                                    f"dono@{apelido}.test", SENHA, "gratis", PESSOAIS)
            self.id = repo_contas.usuario_por_id(dono)["organizacao_id"]
            self.usuarios = {"dono": dono}
            for perfil in ("editor", "leitor"):
                link = contas.convidar(self.dados(), f"{perfil}@{apelido}.test", perfil)
                self.usuarios[perfil] = contas.aceitar_convite(
                    link.rsplit("/", 1)[1], f"{perfil} {apelido}", SENHA, PESSOAIS)
            if plano:
                cobranca.assinar(self.dados(), repo_planos.plano_por_codigo(plano)["id"])
            banco().confirmar()

    def dados(self):
        return repo_contas.organizacao(self.id)

    def cliente(self, perfil="dono"):
        navegador = Cliente(self.app)
        assert navegador.entrar(f"{perfil}@{self.apelido}.test").status_code == 302
        return navegador

    def formulario(self, perguntas=None, secoes=None, **opcoes):
        """Cria, salva e abre. Devolve o registro com 'perguntas' (lista de ids)."""
        if secoes is None:
            secoes = [{"perguntas": perguntas or [
                {"tipo": "curta", "titulo": f"Segredo de {self.apelido}", "config": {}}]}]
        with self.app.app_context():
            formulario_id = formularios.criar(self.dados(), f"Formulário {self.apelido}")
            formularios.salvar(self.dados(), formulario_id, {
                "titulo": f"Formulário {self.apelido}", "versao": 1,
                "secoes": secoes, **opcoes})
            formularios.abrir_ou_fechar(self.id, formulario_id, True)
            banco().confirmar()
            registro = formularios.obter(self.id, formulario_id)
            registro["perguntas"] = [
                p["id"] for s in repo_formularios.secoes(self.id, formulario_id)
                for p in s["perguntas"]]
        return registro


def responder(app, formulario, valores, cliente=None, **extra):
    cliente = cliente or Cliente(app)
    dados = {f"p_{i}": v for i, v in zip(formulario["perguntas"], valores)}
    return cliente.post(f"/f/{formulario['token']}", {**dados, **extra})


def contar(app, tabela, organizacao_id):
    assert re.fullmatch(r"[a-z_]+", tabela)
    with app.app_context():
        return banco().um(f"SELECT COUNT(*) AS n FROM {tabela} WHERE organizacao_id = ?",
                          (organizacao_id,))["n"]


@pytest.fixture
def org_a(app):
    return Org(app, "alfa")


@pytest.fixture
def org_b(app):
    return Org(app, "beta")
