"""Regras, troca e recuperação de senha."""
import hashlib
import re
import secrets
from datetime import timedelta

from flask import current_app
from werkzeug.security import check_password_hash, generate_password_hash

from ..banco import repo_contas
from ..idioma import tr
from . import email, tempo
from .erros import ErroNegocio, NaoEncontrado

MINIMO = 8
VALIDADE = timedelta(hours=1)
REGRAS = "A senha precisa ter no mínimo 8 caracteres, com letra, número e caractere especial."


def validar_forca(senha):
    fraca = (len(senha) < MINIMO
             or not any(c.isalpha() for c in senha)
             or not any(c.isdigit() for c in senha)
             or not re.search(r"[^\w\s]|_", senha))
    if fraca:
        raise ErroNegocio(REGRAS)


def _gravar(usuario_id, nova, confirmacao):
    if nova != confirmacao:
        raise ErroNegocio("A confirmação não é igual à nova senha.")
    validar_forca(nova)
    repo_contas.alterar_senha(usuario_id, generate_password_hash(nova))
    repo_contas.apagar_redefinicoes(usuario_id)


def trocar(usuario, atual, nova, confirmacao):
    if not check_password_hash(usuario["senha_hash"], atual):
        raise ErroNegocio("Senha atual incorreta.")
    _gravar(usuario["id"], nova, confirmacao)


def _hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


def gerar_link(usuario):
    token = secrets.token_urlsafe(32)
    repo_contas.apagar_redefinicoes(usuario["id"])
    repo_contas.criar_redefinicao(
        usuario["id"], _hash_token(token), tempo.iso(tempo.agora() + VALIDADE)
    )
    return f"{current_app.config['URL_BASE']}/senha/redefinir/{token}"


def enviar_link(usuario):
    link = gerar_link(usuario)
    email.enviar(
        usuario["email"], tr("Redefinição de senha"),
        tr("Para criar uma nova senha, acesse: {link}", link=link) + "\n\n"
        + tr("O link vale por 1 hora e só funciona uma vez. Se você não pediu, ignore este e-mail."),
    )
    return link


def pedir_recuperacao(endereco, ip):
    """Não revela se o e-mail tem conta: quem chama mostra sempre a mesma mensagem."""
    endereco = endereco.strip().lower()[:254]
    agora = tempo.agora()
    desde = tempo.iso(agora - timedelta(minutes=15))
    chaves = {f"senha:{endereco}": 3, f"senha-ip:{ip}": 20}
    if any(repo_contas.contar_tentativas(c, desde) >= maximo for c, maximo in chaves.items()):
        return
    for chave in chaves:
        repo_contas.registrar_tentativa(chave, tempo.iso(agora), desde)
    usuario = repo_contas.usuario_por_email(endereco)
    if usuario:
        enviar_link(usuario)


def usuario_do_link(token):
    usuario = repo_contas.usuario_por_redefinicao(_hash_token(token), tempo.iso(tempo.agora()))
    if not usuario:
        raise NaoEncontrado("Link inválido ou expirado. Peça um novo.")
    return usuario


def redefinir(token, nova, confirmacao):
    usuario = usuario_do_link(token)
    _gravar(usuario["id"], nova, confirmacao)
    repo_contas.limpar_tentativas_de_login(usuario["email"])
