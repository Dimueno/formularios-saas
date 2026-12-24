"""Mostra os últimos e-mails gravados em instance/emails (quando não há SMTP).

    python scripts/ver_emails.py        # o mais recente
    python scripts/ver_emails.py 5      # os cinco mais recentes
"""
import sys
from email import policy
from email.parser import BytesParser
from pathlib import Path

pasta = Path(__file__).resolve().parent.parent / "instance" / "emails"
quantos = int(sys.argv[1]) if len(sys.argv) > 1 else 1
arquivos = sorted(pasta.glob("*.eml"), key=lambda a: a.stat().st_mtime, reverse=True)[:quantos]
sys.stdout.reconfigure(encoding="utf-8")
if not arquivos:
    print("Nenhum e-mail gravado.")
for arquivo in arquivos:
    mensagem = BytesParser(policy=policy.default).parsebytes(arquivo.read_bytes())
    print(f"Para: {mensagem['To']}\nAssunto: {mensagem['Subject']}\n\n{mensagem.get_content()}\n{'-' * 60}")
