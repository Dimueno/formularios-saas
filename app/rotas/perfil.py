"""Dados e senha de quem está logado."""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from ..banco import repo_contas
from ..banco.conexao import banco
from ..servicos import contas, pessoais, senhas
from ..servicos.erros import ErroNegocio
from .seguranca import entrar_como

bp = Blueprint("perfil", __name__, url_prefix="/perfil")


@bp.before_request
def exigir_login():
    if not g.usuario:
        return redirect(url_for("auth.entrar", proximo=request.path))
    if g.organizacao and g.organizacao["bloqueada"]:
        abort(403)


def _pagina(enviados=None):
    dados = enviados or repo_contas.dados_pessoais(g.usuario["id"]) or {}
    return render_template("perfil.html", dados=dados, ufs=pessoais.UFS)


@bp.get("")
def inicio():
    return _pagina()


@bp.post("/dados")
def dados():
    try:
        contas.atualizar_dados(g.usuario, request.form.get("nome", ""), request.form)
    except ErroNegocio as erro:
        banco().desfazer()
        flash(str(erro), "erro")
        return _pagina(request.form)
    flash("Dados atualizados.", "ok")
    return redirect(url_for(".inicio"))


@bp.post("/senha")
def senha():
    try:
        senhas.trocar(g.usuario, request.form.get("atual", ""), request.form.get("senha", ""),
                      request.form.get("confirmacao", ""))
    except ErroNegocio as erro:
        banco().desfazer()
        flash(str(erro), "erro")
    else:
        entrar_como(g.usuario["id"])  # mantém esta sessão e derruba as outras
        flash("Senha alterada.", "ok")
    return redirect(url_for(".inicio"))
