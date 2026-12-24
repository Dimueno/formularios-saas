"""Converte os dados já gravados para o padrão (caixa alta, e-mail minúsculo, CPF formatado).

    python scripts/padronizar_dados.py

No SQLite, guarda antes uma cópia do banco ao lado do original.
"""
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config, criar_app  # noqa: E402
from app.banco.conexao import banco  # noqa: E402
from app.servicos.texto import padronizar_banco  # noqa: E402


def main():
    url = config.carregar()["BANCO_URL"]
    if url.startswith("sqlite:///"):
        origem = Path(url.removeprefix("sqlite:///"))
        if origem.exists():
            copia = origem.with_name(f"{origem.stem}-antes-{datetime.now():%Y%m%d-%H%M%S}.db")
            de, para = sqlite3.connect(origem), sqlite3.connect(copia)
            de.backup(para)
            de.close()
            para.close()
            print(f"Cópia de segurança: {copia}")
    else:
        print("Banco PostgreSQL: faça uma cópia de segurança antes.")
    app = criar_app()
    with app.app_context():
        padronizar_banco()
        banco().confirmar()
    print("Dados padronizados.")


if __name__ == "__main__":
    main()
