"""Relatórios, lista de respostas e exportação."""
from flask import Blueprint, Response, flash, g, redirect, render_template, url_for

from ..banco import repo_formularios, repo_respostas
from ..servicos import formularios, planos, relatorios, respostas
from ..servicos.erros import NaoEncontrado
from .seguranca import EDICAO, exige

bp = Blueprint("respostas", __name__, url_prefix="/formularios/<int:formulario_id>")

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@bp.get("/respostas")
@exige()
def resumo(formulario_id):
    return render_template(
        "resumo.html",
        plano=planos.plano_em_vigor(g.organizacao),
        **relatorios.resumo(g.organizacao["id"], formulario_id),
    )


@bp.get("/respostas/lista")
@exige()
def lista(formulario_id):
    org_id = g.organizacao["id"]
    formulario = formularios.obter(org_id, formulario_id)
    return render_template(
        "lista.html",
        formulario=formulario,
        perguntas=[p for s in repo_formularios.secoes(org_id, formulario_id)
                   for p in s["perguntas"]],
        respostas=respostas.listar(org_id, formulario_id),
        anexos=repo_respostas.ids_dos_anexos(org_id, formulario_id),
    )


@bp.get("/anexos/<int:anexo_id>")
@exige()
def anexo(formulario_id, anexo_id):
    arquivo = repo_respostas.anexo(g.organizacao["id"], formulario_id, anexo_id)
    if not arquivo:
        raise NaoEncontrado("Arquivo não encontrado.")
    resposta = Response(bytes(arquivo["dados"]), mimetype=arquivo["tipo"])
    resposta.headers.set("Content-Disposition", "attachment", filename=arquivo["nome"])
    return resposta


@bp.post("/respostas/<int:resposta_id>/excluir")
@exige(EDICAO)
def excluir(formulario_id, resposta_id):
    respostas.excluir(g.organizacao["id"], formulario_id, resposta_id)
    flash("Resposta apagada.", "ok")
    return redirect(url_for(".lista", formulario_id=formulario_id))


@bp.post("/respostas/excluir-todas")
@exige(EDICAO)
def excluir_todas(formulario_id):
    respostas.excluir_todas(g.organizacao["id"], formulario_id)
    flash("Todas as respostas foram apagadas.", "ok")
    return redirect(url_for(".lista", formulario_id=formulario_id))


def _arquivo(conteudo, tipo, nome):
    return Response(conteudo, mimetype=tipo,
                    headers={"Content-Disposition": f'attachment; filename="{nome}"'})


@bp.get("/exportar.csv")
@exige()
def csv(formulario_id):
    texto = relatorios.csv_texto(g.organizacao["id"], formulario_id)
    return _arquivo(texto, "text/csv", f"respostas-{formulario_id}.csv")


@bp.get("/exportar.xlsx")
@exige()
def xlsx(formulario_id):
    dados = relatorios.excel(g.organizacao, formulario_id)
    return _arquivo(dados, XLSX, f"respostas-{formulario_id}.xlsx")
