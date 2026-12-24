"""Fábrica da aplicação Flask."""
from flask import Flask
from werkzeug.middleware.proxy_fix import ProxyFix

from . import config
from .banco import conexao


def criar_app(extras=None):
    app = Flask(__name__)
    app.config.update(config.carregar(extras))
    if app.config["PROXIES"]:
        n = app.config["PROXIES"]
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=n, x_proto=n, x_host=n)

    from .servicos import admin as servico_admin
    from .rotas import admin, auth, formularios, organizacao, perfil, publico, respostas, seguranca

    conexao.registrar(app)
    seguranca.registrar(app)
    for modulo in (auth, formularios, respostas, publico, organizacao, perfil, admin):
        app.register_blueprint(modulo.bp)

    with app.app_context():
        conexao.criar_tabelas()
        servico_admin.garantir_planos_padrao()  # sem eles não há cadastro
        conexao.banco().confirmar()
    return app
