"""Painel de formulários e editor."""
from flask import Blueprint, current_app, flash, g, jsonify, redirect, render_template, request, url_for

from ..banco import repo_contas, repo_formularios
from ..idioma import tr
from ..servicos import formularios, planos, tempo
from ..servicos.erros import ErroNegocio
from ..servicos.validacao import TIPOS
from .seguranca import EDICAO, exige

bp = Blueprint("formularios", __name__)


def imagem_url(organizacao_id, imagem_id):
    if not imagem_id:
        return None
    imagem = repo_contas.imagem_da_organizacao(organizacao_id, imagem_id)
    return url_for("publico.imagem", token=imagem["token"]) if imagem else None


@bp.get("/painel")
@exige()
def painel():
    org = g.organizacao
    return render_template(
        "painel.html",
        formularios=repo_formularios.listar(org["id"]),
        uso=planos.uso(org),
        situacao=planos.situacao(org),
        avisos=planos.avisos(org),
        agora=tempo.iso(tempo.agora()),
        url_base=current_app.config["URL_BASE"],
    )


@bp.post("/formularios")
@exige(EDICAO)
def criar():
    return redirect(url_for(".editor", formulario_id=formularios.criar(g.organizacao)))


@bp.get("/formularios/<int:formulario_id>/editor")
@exige(EDICAO)
def editor(formulario_id):
    org = g.organizacao
    f = formularios.obter(org["id"], formulario_id)
    dados = {c: f[c] for c in ("titulo", "descricao", "mensagem_final", "cor", "versao")}
    dados.update(
        uma_resposta=bool(f["uma_resposta"]),
        avisar_email=bool(f["avisar_email"]),
        encerra_em=tempo.para_campo_local(f["encerra_em"]),
        secoes=repo_formularios.secoes(org["id"], formulario_id),
    )
    for s in dados["secoes"]:
        for p in s["perguntas"]:
            p["imagem_url"] = imagem_url(org["id"], p["config"].get("imagem"))
    return render_template(
        "editor.html",
        formulario=f,
        dados=dados,
        tipos={chave: tr(nome) for chave, nome in TIPOS.items()},
        plano=planos.plano_em_vigor(org),
        imagem=imagem_url(org["id"], f["imagem_id"]),
    )


@bp.post("/formularios/<int:formulario_id>/salvar")
@exige(EDICAO)
def salvar(formulario_id):
    formularios.salvar(g.organizacao, formulario_id, request.get_json(silent=True))
    return jsonify(ok=True)


@bp.post("/formularios/<int:formulario_id>/imagem-pergunta")
@exige(EDICAO)
def imagem_de_pergunta(formulario_id):
    arquivo = request.files.get("imagem")
    try:
        imagem_id = formularios.enviar_imagem_de_pergunta(
            g.organizacao["id"], formulario_id, arquivo.read() if arquivo else b"")
    except ErroNegocio as erro:
        return jsonify(erro=tr(str(erro))), erro.status
    return jsonify(id=imagem_id, url=imagem_url(g.organizacao["id"], imagem_id))


@bp.post("/formularios/<int:formulario_id>/imagem")
@exige(EDICAO)
def imagem(formulario_id):
    dados = None
    if not request.form.get("remover"):
        arquivo = request.files.get("imagem")
        dados = arquivo.read() if arquivo else None
        if not dados:
            flash("Escolha um arquivo de imagem.", "erro")
            return redirect(url_for(".editor", formulario_id=formulario_id))
    formularios.trocar_imagem(g.organizacao["id"], formulario_id, dados)
    flash("Imagem de topo atualizada.", "ok")
    return redirect(url_for(".editor", formulario_id=formulario_id))


@bp.post("/formularios/<int:formulario_id>/duplicar")
@exige(EDICAO)
def duplicar(formulario_id):
    formularios.duplicar(g.organizacao, formulario_id)
    flash("Formulário duplicado.", "ok")
    return redirect(url_for(".painel"))


@bp.post("/formularios/<int:formulario_id>/<any(abrir, fechar):acao>")
@exige(EDICAO)
def abrir_fechar(formulario_id, acao):
    formularios.abrir_ou_fechar(g.organizacao["id"], formulario_id, acao == "abrir")
    flash("Formulário aberto." if acao == "abrir" else "Formulário fechado.", "ok")
    return redirect(url_for(".painel"))


@bp.post("/formularios/<int:formulario_id>/excluir")
@exige(EDICAO)
def excluir(formulario_id):
    formularios.excluir(g.organizacao["id"], formulario_id)
    flash("Formulário excluído.", "ok")
    return redirect(url_for(".painel"))


@bp.get("/formularios/<int:formulario_id>/previa")
@exige()
def previa(formulario_id):
    from .publico import pagina

    return pagina(formularios.obter(g.organizacao["id"], formulario_id), g.organizacao, previa=True)
