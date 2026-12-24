"""Conexão única por requisição, compatível com SQLite e PostgreSQL.

O SQL é escrito com "?" e convertido para "%s" quando o banco é PostgreSQL.
"""
import sqlite3

from flask import current_app, g

from .esquema import COLUNAS_NOVAS, ESQUEMA


class Banco:
    def __init__(self, url):
        self.postgres = url.startswith(("postgres://", "postgresql://"))
        if self.postgres:
            import psycopg
            from psycopg.rows import dict_row

            self.con = psycopg.connect(url, row_factory=dict_row)
        else:
            self.con = sqlite3.connect(url.removeprefix("sqlite:///"), timeout=15)
            self.con.row_factory = sqlite3.Row
            self.con.execute("PRAGMA foreign_keys = ON")

    def executar(self, sql, params=()):
        if self.postgres:
            sql = sql.replace("%", "%%").replace("?", "%s")
        return self.con.execute(sql, tuple(params))

    def um(self, sql, params=()):
        linhas = self.todos(sql, params)
        return linhas[0] if linhas else None

    def todos(self, sql, params=()):
        return [dict(linha) for linha in self.executar(sql, params).fetchall()]

    def inserir(self, sql, params=()):
        return self.um(sql + " RETURNING id", params)["id"]

    def confirmar(self):
        self.con.commit()

    def desfazer(self):
        self.con.rollback()

    def fechar(self):
        self.con.close()


def banco():
    if "banco" not in g:
        g.banco = Banco(current_app.config["BANCO_URL"])
    return g.banco


def criar_tabelas():
    bd = banco()
    tipos = (
        {"ID": "SERIAL PRIMARY KEY", "BINARIO": "BYTEA"}
        if bd.postgres
        else {"ID": "INTEGER PRIMARY KEY AUTOINCREMENT", "BINARIO": "BLOB"}
    )
    for comando in ESQUEMA.format(**tipos).split(";"):
        if comando.strip():
            bd.executar(comando)
    existiam = {} if bd.postgres else {
        t: [c["name"] for c in bd.todos(f"PRAGMA table_info({t})")] for t, _, _ in COLUNAS_NOVAS}
    if bd.postgres:
        existiam = {"planos": [c["column_name"] for c in bd.todos(
            "SELECT column_name FROM information_schema.columns WHERE table_name = 'planos'")]}
    for tabela, coluna, tipo in COLUNAS_NOVAS:
        if bd.postgres:
            bd.executar(f"ALTER TABLE {tabela} ADD COLUMN IF NOT EXISTS {coluna} {tipo}")
        elif coluna not in [c["name"] for c in bd.todos(f"PRAGMA table_info({tabela})")]:
            bd.executar(f"ALTER TABLE {tabela} ADD COLUMN {coluna} {tipo}")
    # Banco anterior aos anexos: o plano Profissional já passa a ter o recurso.
    if "anexos" not in existiam["planos"]:
        bd.executar("UPDATE planos SET anexos = 1 WHERE codigo = 'profissional'")
    bd.confirmar()


def registrar(app):
    @app.after_request
    def confirmar(resposta):
        if "banco" in g and resposta.status_code < 500:
            g.banco.confirmar()
        return resposta

    @app.teardown_appcontext
    def fechar(_erro):
        bd = g.pop("banco", None)
        if bd:
            bd.fechar()  # o que não foi confirmado é descartado
