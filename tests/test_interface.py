"""Idioma, modo escuro e rodapé de contato."""
import ast
import re
from html.parser import HTMLParser
from pathlib import Path

from app.servicos.contas import PERFIS
from app.servicos.validacao import TIPOS
from app.traducoes import INGLES
from tests.conftest import Cliente, Org, responder

APP = Path(__file__).resolve().parent.parent / "app"
CHAMADAS = {"tr", "flash", "abort", "ErroNegocio", "NaoEncontrado", "LimiteDoPlano",
            "JaRespondeu", "SemPermissao"}


def test_todo_texto_tem_traducao():
    textos = {*PERFIS.values(), *TIPOS.values()}
    for arquivo in [*APP.rglob("*.html"), *APP.rglob("*.js")]:
        textos |= {m[1] for m in re.findall(r"""\btr\(\s*(['"])(.*?)\1\s*[,)]""",
                                            arquivo.read_text(encoding="utf-8"))}
    for arquivo in APP.rglob("*.py"):
        for no in ast.walk(ast.parse(arquivo.read_text(encoding="utf-8"))):
            if not isinstance(no, ast.Call):
                continue
            nome = getattr(no.func, "id", getattr(no.func, "attr", ""))
            if nome in CHAMADAS:
                for argumento in no.args[:1] if nome != "abort" else no.args[1:]:
                    if isinstance(argumento, ast.Constant) and isinstance(argumento.value, str):
                        textos.add(argumento.value)
    textos -= {"ok", "erro", ""}
    assert not sorted(textos - set(INGLES))


class Visivel(HTMLParser):
    """Junta o texto que aparece na tela, ignorando scripts."""

    def __init__(self):
        super().__init__()
        self.partes, self.ignorar = [], False

    def handle_starttag(self, tag, atributos):
        self.ignorar = tag == "script"
        self.partes += [v for k, v in atributos
                        if k in ("placeholder", "aria-label", "alt", "data-confirmar") and v]

    def handle_endtag(self, tag):
        self.ignorar = False

    def handle_data(self, dado):
        if not self.ignorar:
            self.partes.append(dado)


def _sobras_em_portugues(html):
    leitor = Visivel()
    leitor.feed(html.replace("<b>í</b>", ""))  # o "í" do logotipo
    texto = " ".join(leitor.partes).replace("Perguntaí", "").replace("Português", "")
    return re.findall(r"\w*[ãõçáéíóúâêôÃÇÁÉÍÓÚ]\w*", texto)


def _em_ingles(navegador):
    navegador.http.set_cookie("idioma", "en")
    return navegador


def test_telas_em_ingles_nao_deixam_portugues(app):
    org = Org(app, "gama", plano="basico")
    formulario = org.formulario([{"tipo": "escala", "titulo": "Rate", "config": {}}],
                                mensagem_final="")
    responder(app, formulario, ["4"])
    f = formulario["id"]
    anonimo, dono = _em_ingles(Cliente(app)), _em_ingles(org.cliente())
    paginas = {anonimo: ["/", "/entrar", "/cadastrar", "/privacidade", "/nao-existe", "/senha/esqueci"],
               dono: ["/painel", "/perfil", "/equipe", "/plano", "/conta", f"/formularios/{f}/editor",
                      f"/formularios/{f}/respostas", f"/formularios/{f}/respostas/lista",
                      f"/formularios/{f}/previa"]}
    for navegador, urls in paginas.items():
        for url in urls:
            html = navegador.get(url).get_data(as_text=True)
            # "FORMULÁRIO GAMA" é o título escolhido pela organização: não se traduz.
            html = html.replace("FORMULÁRIO GAMA", "")
            assert not _sobras_em_portugues(html), url


def test_erros_e_exportacao_em_ingles(app, org_a):
    navegador = _em_ingles(org_a.cliente())
    formulario = org_a.formulario()
    csv = navegador.get(f"/formularios/{formulario['id']}/exportar.csv").data.decode("utf-8-sig")
    assert csv.startswith("Sent on")
    for _ in range(3):
        pagina = navegador.post("/formularios", follow_redirects=True).get_data(as_text=True)
    assert "Your plan allows 3 forms" in pagina


def test_troca_de_idioma_so_volta_para_este_site(app):
    navegador = Cliente(app)
    resposta = navegador.get("/idioma/en?proximo=/entrar")
    assert resposta.headers["Location"] == "/entrar"
    assert "Sign in" in navegador.get("/entrar").get_data(as_text=True)
    assert navegador.get("/idioma/pt?proximo=//exemplo.com").headers["Location"] == "/"


def test_modo_escuro_e_contato(app, org_a):
    navegador = org_a.cliente()
    navegador.http.set_cookie("tema", "escuro")
    pagina = navegador.get("/painel").get_data(as_text=True)
    assert 'data-tema="escuro"' in pagina and 'class="lateral"' in pagina
    assert "wa.me/5531999791000" in pagina


def test_formulario_de_plano_pago_nao_mostra_o_desenvolvedor(app, org_a):
    """Quem paga para tirar a marca não recebe o rodapé de contato no formulário público."""
    pago = Org(app, "gama", plano="basico")
    anonimo = Cliente(app)
    assert "wa.me" not in anonimo.get(f"/f/{pago.formulario()['token']}").get_data(as_text=True)
    assert "wa.me" in anonimo.get(f"/f/{org_a.formulario()['token']}").get_data(as_text=True)


def test_login_sem_menu_lateral_mas_com_contato(app):
    pagina = Cliente(app).get("/entrar").get_data(as_text=True)
    assert 'class="lateral"' not in pagina
    assert "wa.me/5531999791000" in pagina
