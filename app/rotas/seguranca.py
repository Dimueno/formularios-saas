"""CSRF, usuário logado, permissões, cabeçalhos e tratamento de erros."""
import hashlib
import hmac
import secrets
import sqlite3
from functools import wraps
from urllib.parse import urlparse

from flask import abort, current_app, flash, g, jsonify, redirect, render_template, request, session, url_for
from markupsafe import Markup

from ..banco import repo_contas
from ..banco.conexao import banco
from ..idioma import IDIOMAS, atual, tr
from ..servicos import cobranca, tempo
from ..servicos.contas import PERFIS
from ..servicos.erros import ErroNegocio
from ..traducoes import INGLES

TODOS = ("dono", "editor", "leitor")
EDICAO = ("dono", "editor")
DONO = ("dono",)


def token_csrf():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def campo_csrf():
    return Markup(f'<input type="hidden" name="csrf" value="{token_csrf()}">')


def _marca_da_senha(senha_hash):
    """Muda quando a senha muda, derrubando as sessões abertas em outros aparelhos."""
    chave = current_app.config["SECRET_KEY"].encode()
    return hmac.new(chave, senha_hash.encode(), hashlib.sha256).hexdigest()[:32]


def entrar_como(usuario_id):
    session.clear()  # evita fixação de sessão
    session["usuario_id"] = usuario_id
    session["marca"] = _marca_da_senha(repo_contas.usuario_por_id(usuario_id)["senha_hash"])


def exige(perfis=TODOS):
    """Só usuários de uma organização, com um dos perfis informados."""
    def decorador(funcao):
        @wraps(funcao)
        def protegida(*args, **kwargs):
            if not g.usuario:
                return redirect(url_for("auth.entrar", proximo=request.path))
            if not g.organizacao:
                abort(403)
            if g.organizacao["bloqueada"]:
                return render_template(
                    "erro.html", titulo="Conta bloqueada",
                    mensagem="Fale com o suporte da plataforma para reativar o acesso.",
                ), 403
            if g.usuario["perfil"] not in perfis:
                abort(403)
            return funcao(*args, **kwargs)
        return protegida
    return decorador


def exige_admin(funcao):
    @wraps(funcao)
    def protegida(*args, **kwargs):
        if not g.usuario:
            return redirect(url_for("auth.entrar", proximo=request.path))
        if g.usuario["perfil"] != "admin":
            abort(403)
        return funcao(*args, **kwargs)
    return protegida


def _voltar():
    origem = request.referrer
    if origem and urlparse(origem).netloc == request.host:
        return origem
    return url_for("auth.inicio")


def _dinheiro(centavos):
    texto = f"R$ {centavos / 100:,.2f}"
    if atual() == "en":
        return texto
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def registrar(app):
    @app.before_request
    def preparar():
        g.usuario = g.organizacao = None
        escolhido = request.cookies.get("idioma")
        g.idioma = escolhido if escolhido in IDIOMAS else "pt"
        g.tema = "escuro" if request.cookies.get("tema") == "escuro" else "claro"
        if request.endpoint == "static":
            return
        if session.get("usuario_id"):
            g.usuario = repo_contas.usuario_por_id(session["usuario_id"])
            if not g.usuario or session.get("marca") != _marca_da_senha(g.usuario["senha_hash"]):
                session.clear()
                g.usuario = None
            elif g.usuario["organizacao_id"]:
                g.organizacao = repo_contas.organizacao(g.usuario["organizacao_id"])
        if request.endpoint == "publico.responder":
            request.max_content_length = 12 * 1024 * 1024  # anexos; o resto fica em 2 MB
        if request.method == "POST":
            enviado = request.headers.get("X-CSRF-Token") or request.form.get("csrf", "")
            if not hmac.compare_digest(enviado.encode(), session.get("csrf", "").encode()) \
                    or not enviado:
                abort(400, tr("Sua sessão expirou. Recarregue a página e tente de novo."))

    @app.after_request
    def cabecalhos(resposta):
        resposta.headers["X-Content-Type-Options"] = "nosniff"
        resposta.headers["X-Frame-Options"] = "DENY"
        resposta.headers["Referrer-Policy"] = "same-origin"
        resposta.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'"
        )
        if g.get("usuario"):
            resposta.headers["Cache-Control"] = "no-store"
        return resposta

    @app.errorhandler(ErroNegocio)
    def erro_de_negocio(erro):
        banco().desfazer()
        if request.is_json:
            return jsonify(erro=tr(str(erro))), erro.status
        if request.method == "POST" and erro.status in (400, 402):
            flash(str(erro), "erro")
            return redirect(_voltar())
        return render_template("erro.html", titulo="Não foi possível", mensagem=str(erro)), \
            erro.status

    @app.errorhandler(sqlite3.IntegrityError)
    def conflito(_erro):
        banco().desfazer()
        return render_template(
            "erro.html", titulo="Envio duplicado",
            mensagem="Este registro já existe. Volte e atualize a página.",
        ), 409

    mensagens = {
        400: ("Requisição inválida", None),
        403: ("Acesso negado", "Seu perfil não permite esta ação."),
        404: ("Página não encontrada", "Confira o endereço."),
        413: ("Arquivo grande demais", "O envio é grande demais."),
    }
    for codigo, (titulo, texto) in mensagens.items():
        def tratar(erro, codigo=codigo, titulo=titulo, texto=texto):
            detalhe = texto or erro.description
            if request.is_json:
                return jsonify(erro=tr(detalhe)), codigo
            return render_template("erro.html", titulo=titulo, mensagem=detalhe), codigo
        app.register_error_handler(codigo, tratar)

    app.jinja_env.globals.update(csrf=campo_csrf, token_csrf=token_csrf, PERFIS=PERFIS,
                                tr=tr, idioma=atual, textos_ingles=INGLES,
                                preco_anual=lambda p: cobranca.preco(p, "anual"))
    app.jinja_env.filters.update(
        data=tempo.exibir,
        dinheiro=_dinheiro,
    )
