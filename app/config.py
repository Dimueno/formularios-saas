"""Configuração lida do ambiente / arquivo .env. Nada sensível fica no código."""
import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent


def carregar(extras=None):
    load_dotenv(RAIZ / ".env")
    instancia = RAIZ / "instance"
    env = os.environ.get
    config = {
        "AMBIENTE": env("AMBIENTE") or "desenvolvimento",
        "SECRET_KEY": env("CHAVE_SECRETA") or "",
        "BANCO_URL": env("BANCO_URL") or f"sqlite:///{instancia / 'perguntai.db'}",
        "URL_BASE": (env("URL_BASE") or "http://127.0.0.1:5000").rstrip("/"),
        "SMTP_HOST": env("SMTP_HOST") or "",
        "SMTP_PORTA": int(env("SMTP_PORTA") or 587),
        "SMTP_USUARIO": env("SMTP_USUARIO") or "",
        "SMTP_SENHA": env("SMTP_SENHA") or "",
        "EMAIL_REMETENTE": env("EMAIL_REMETENTE") or "nao-responda@exemplo.com",
        "PASTA_EMAILS": str(instancia / "emails"),
        "MEIO_PAGAMENTO": env("MEIO_PAGAMENTO") or "simulado",
        "PERMITIR_COBRANCA_SIMULADA": env("PERMITIR_COBRANCA_SIMULADA") == "1",
        "FUSO_HORAS": int(env("FUSO_HORAS") or -3),
        "PROXIES": int(env("PROXIES") or 0),
        "MAX_CONTENT_LENGTH": 2 * 1024 * 1024,
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
    }
    config.update(extras or {})

    producao = config["AMBIENTE"] == "producao"
    config["SESSION_COOKIE_SECURE"] = producao
    if not config["SECRET_KEY"]:
        if producao:
            raise RuntimeError("Defina CHAVE_SECRETA no .env antes de rodar em produção.")
        # Em desenvolvimento, uma chave aleatória é criada uma vez e guardada fora do Git.
        arquivo = instancia / "chave_dev"
        instancia.mkdir(exist_ok=True)
        if not arquivo.exists():
            arquivo.write_text(secrets.token_hex(32))
        config["SECRET_KEY"] = arquivo.read_text().strip()
    if producao and config["MEIO_PAGAMENTO"] == "simulado" and not config["PERMITIR_COBRANCA_SIMULADA"]:
        raise RuntimeError(
            "A cobrança simulada libera planos pagos sem pagamento. Integre um meio real "
            "ou defina PERMITIR_COBRANCA_SIMULADA=1 apenas para demonstração."
        )
    instancia.mkdir(exist_ok=True)
    return config
