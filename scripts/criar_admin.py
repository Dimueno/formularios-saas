"""Cria o administrador da plataforma (use em produção).

    python scripts/criar_admin.py
"""
import sys
from getpass import getpass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import criar_app  # noqa: E402
from app.banco.conexao import banco  # noqa: E402
from app.servicos import contas  # noqa: E402
from app.servicos.erros import ErroNegocio  # noqa: E402


def main():
    nome = input("Nome: ")
    email = input("E-mail: ")
    senha = getpass("Senha (mínimo 8 caracteres): ")
    with criar_app().app_context():
        try:
            contas.criar_administrador(nome, email, senha)
        except ErroNegocio as erro:
            sys.exit(str(erro))
        banco().confirmar()
    print("Administrador criado.")


if __name__ == "__main__":
    main()
