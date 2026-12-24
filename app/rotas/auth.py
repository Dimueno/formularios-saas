"""Página inicial, cadastro, login e convites."""
from flask import (Blueprint, current_app, flash, g, jsonify, redirect, render_template, request,
                   session, url_for)

from ..banco import repo_contas, repo_planos
from ..banco.conexao import banco
from ..idioma import IDIOMAS
from ..servicos import cep, contas, email, pessoais, senhas, tempo
from ..servicos.erros import ErroNegocio
from .seguranca import entrar_como

bp = Blueprint("auth", __name__)


def _caminho_interno(caminho):
    """Só caminhos deste site, para não redirecionar para outro."""
    return caminho.startswith("/") and not caminho.startswith("//") and "\\" not in caminho


@bp.get("/idioma/<codigo>")
def trocar_idioma(codigo):
    proximo = request.args.get("proximo", "")
    resposta = redirect(proximo if _caminho_interno(proximo) else url_for(".inicio"))
    if codigo in IDIOMAS:
        resposta.set_cookie("idioma", codigo, max_age=365 * 24 * 3600, samesite="Lax")
    return resposta


def _destino(usuario):
    if usuario["perfil"] == "admin":
        return url_for("admin.inicio")
    return url_for("formularios.painel")


@bp.get("/")
def inicio():
    if g.usuario:
        return redirect(_destino(g.usuario))
    return render_template("inicio.html", planos=repo_planos.planos())


@bp.get("/privacidade")
def privacidade():
    return render_template("privacidade.html")


@bp.route("/cadastrar", methods=["GET", "POST"])
def cadastrar():
    f = request.form
    if request.method == "POST":
        try:
            if not f.get("aceite"):
                raise ErroNegocio("É preciso concordar com o uso dos dados.")
            usuario_id = contas.cadastrar(
                f.get("organizacao", ""), f.get("nome", ""), f.get("email", ""),
                f.get("senha", ""), f.get("plano", "gratis"), f,
            )
            entrar_como(usuario_id)
            flash("Conta criada. Bem-vindo!", "ok")
            return redirect(url_for("formularios.painel"))
        except ErroNegocio as erro:
            banco().desfazer()
            flash(str(erro), "erro")  # reexibe o formulário sem perder o que foi digitado
    escolhido = f.get("plano") or request.args.get("plano", "gratis")
    return render_template("cadastrar.html", planos=repo_planos.planos(), escolhido=escolhido,
                           ufs=pessoais.UFS)


@bp.route("/entrar", methods=["GET", "POST"])
def entrar():
    if request.method == "POST":
        try:
            usuario = contas.autenticar(
                request.form.get("email", ""), request.form.get("senha", ""), request.remote_addr
            )
        except ErroNegocio as erro:
            flash(str(erro), "erro")
        else:
            entrar_como(usuario["id"])
            proximo = request.args.get("proximo", "")
            if _caminho_interno(proximo):
                return redirect(proximo)
            return redirect(_destino(usuario))
    return render_template("entrar.html")


@bp.post("/sair")
def sair():
    session.clear()
    return redirect(url_for("auth.entrar"))


@bp.route("/convite/<token>", methods=["GET", "POST"])
def convite(token):
    dados = contas.convite_valido(token)
    f = request.form
    if request.method == "POST":
        try:
            usuario_id = contas.aceitar_convite(token, f.get("nome", ""), f.get("senha", ""), f)
        except ErroNegocio as erro:
            banco().desfazer()
            flash(str(erro), "erro")
        else:
            entrar_como(usuario_id)
            return redirect(_destino(repo_contas.usuario_por_id(usuario_id)))
    return render_template("convite.html", convite=dados, ufs=pessoais.UFS)


@bp.route("/senha/esqueci", methods=["GET", "POST"])
def esqueci_senha():
    if request.method == "POST":
        senhas.pedir_recuperacao(request.form.get("email", ""), request.remote_addr)
        flash("Se houver uma conta com este e-mail, enviamos o link para criar uma nova senha.", "ok")
        return redirect(url_for(".entrar"))
    return render_template("senha_esqueci.html",
                           sem_servidor=not email.configurado()
                           and current_app.config["AMBIENTE"] == "desenvolvimento")


@bp.route("/senha/redefinir/<token>", methods=["GET", "POST"])
def redefinir_senha(token):
    senhas.usuario_do_link(token)
    if request.method == "POST":
        try:
            senhas.redefinir(token, request.form.get("senha", ""),
                             request.form.get("confirmacao", ""))
        except ErroNegocio as erro:
            banco().desfazer()
            flash(str(erro), "erro")
        else:
            session.clear()
            flash("Senha alterada. Entre com a nova senha.", "ok")
            return redirect(url_for(".entrar"))
    return render_template("senha_redefinir.html")


@bp.get("/cep/<numero>")
def buscar_cep(numero):
    # Limite por endereço, para ninguém usar o sistema como consulta em massa.
    agora = tempo.agora()
    desde = tempo.iso(agora - contas.JANELA)
    chave = f"cep:{request.remote_addr}"
    if repo_contas.contar_tentativas(chave, desde) >= 100:
        return jsonify(erro="limite"), 429
    repo_contas.registrar_tentativa(chave, tempo.iso(agora), desde)
    try:
        endereco = cep.consultar(numero)
    except cep.CepIndisponivel:
        return jsonify(erro="indisponivel"), 503
    return (jsonify(endereco), 200) if endereco else (jsonify(erro="nao_encontrado"), 404)
