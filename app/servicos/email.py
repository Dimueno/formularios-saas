"""Envio por SMTP; sem servidor configurado, grava o e-mail em um arquivo."""
import smtplib
import uuid
from email.message import EmailMessage
from pathlib import Path

from flask import current_app


def configurado():
    return bool(current_app.config["SMTP_HOST"])


def enviar(destino, assunto, texto):
    """Nunca levanta exceção: falha de e-mail não pode derrubar quem está respondendo."""
    cfg = current_app.config
    try:
        mensagem = EmailMessage()
        mensagem["From"] = cfg["EMAIL_REMETENTE"]
        mensagem["To"] = destino
        mensagem["Subject"] = " ".join(assunto.split())
        mensagem.set_content(texto)
        if not configurado():
            pasta = Path(cfg["PASTA_EMAILS"])
            pasta.mkdir(parents=True, exist_ok=True)
            (pasta / f"{uuid.uuid4().hex}.eml").write_bytes(bytes(mensagem))
            return True
        with smtplib.SMTP(cfg["SMTP_HOST"], cfg["SMTP_PORTA"], timeout=10) as smtp:
            smtp.starttls()
            if cfg["SMTP_USUARIO"]:
                smtp.login(cfg["SMTP_USUARIO"], cfg["SMTP_SENHA"])
            smtp.send_message(mensagem)
        return True
    except Exception:
        current_app.logger.exception("Falha ao enviar e-mail")
        return False
