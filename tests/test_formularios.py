"""Exportação, edição, duplicação e imagens."""
import io

import pytest
from openpyxl import load_workbook

from app.banco import repo_formularios
from app.servicos import contas, formularios, relatorios
from app.servicos.erros import ErroNegocio
from tests.conftest import Org, responder


def test_csv_e_excel(app):
    org = Org(app, "gama", plano="basico")
    formulario = org.formulario([
        {"tipo": "curta", "titulo": "Nome", "config": {}},
        {"tipo": "caixas", "titulo": "Gostos", "config": {"opcoes": ["Café", "Chá"]}},
    ])
    responder(app, formulario, ["João", ["CAFÉ", "CHÁ"]])
    responder(app, formulario, ['=HYPERLINK("x")', "CHÁ"])
    navegador = org.cliente("leitor")

    texto = navegador.get(f"/formularios/{formulario['id']}/exportar.csv").data.decode("utf-8-sig")
    assert "Enviada em;NOME;GOSTOS" in texto
    assert '"CAFÉ; CHÁ"' in texto and "'=HYPERLINK" in texto

    binario = navegador.get(f"/formularios/{formulario['id']}/exportar.xlsx").data
    linhas = list(load_workbook(io.BytesIO(binario)).active.values)
    assert linhas[1][1:] == ("JOÃO", "CAFÉ; CHÁ")
    assert linhas[2][1] == "'=HYPERLINK(\"X\")"


def test_resumo_conta_as_opcoes(app, org_a):
    formulario = org_a.formulario([
        {"tipo": "multipla", "titulo": "?", "config": {"opcoes": ["A", "B"]}}])
    for valor in ("A", "A", "B"):
        responder(app, formulario, [valor])
    with app.app_context():
        dados = relatorios.resumo(org_a.id, formulario["id"])["blocos"][0]["dados"]
    assert [(d["total"], d["percentual"]) for d in dados] == [(2, 67), (1, 33)]


def test_editar_preserva_respostas_das_perguntas_mantidas(app, org_a):
    formulario = org_a.formulario([
        {"tipo": "curta", "titulo": "fica", "config": {}},
        {"tipo": "curta", "titulo": "sai", "config": {}}])
    responder(app, formulario, ["guardada", "descartada"])
    with app.app_context():
        formularios.salvar(org_a.dados(), formulario["id"], {"titulo": "t", "versao": 2, "secoes": [
            {"perguntas": []},
            {"perguntas": [{"id": formulario["perguntas"][0], "tipo": "curta",
                            "titulo": "mudou de seção", "config": {}}]}]})
        texto = relatorios.csv_texto(org_a.id, formulario["id"])
    assert "GUARDADA" in texto and "DESCARTADA" not in texto


def test_versao_antiga_nao_sobrescreve(app, org_a):
    formulario = org_a.formulario()
    with app.app_context(), pytest.raises(ErroNegocio, match="outra janela"):
        formularios.salvar(org_a.dados(), formulario["id"],
                           {"titulo": "t", "versao": 1, "secoes": [{"perguntas": []}]})


def test_duplicar(app, org_a):
    formulario = org_a.formulario()
    with app.app_context():
        novo = formularios.duplicar(org_a.dados(), formulario["id"])
        copia = formularios.obter(org_a.id, novo)
        assert copia["titulo"].startswith("CÓPIA DE") and not copia["aberto"]
        assert copia["token"] != formulario["token"]
        ids = [p["id"] for s in repo_formularios.secoes(org_a.id, novo) for p in s["perguntas"]]
        assert ids and ids != formulario["perguntas"]


def test_nao_abre_sem_perguntas(app, org_a):
    with app.app_context():
        formulario_id = formularios.criar(org_a.dados())
        with pytest.raises(ErroNegocio):
            formularios.abrir_ou_fechar(org_a.id, formulario_id, True)


def test_so_aceita_imagem_de_verdade(app, org_a):
    with app.app_context():
        with pytest.raises(ErroNegocio):
            contas.salvar_imagem(org_a.id, b"<svg onload=alert(1)>")
        with pytest.raises(ErroNegocio):
            contas.salvar_imagem(org_a.id, b"\x89PNG\r\n\x1a\n" + b"0" * 1_100_000)
        assert contas.salvar_imagem(org_a.id, b"\x89PNG\r\n\x1a\n123")
