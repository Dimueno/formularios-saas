"""Cadastro, login, equipe, imagens e exclusão da conta."""
import hashlib
import re
import secrets
from datetime import timedelta

from flask import current_app
from werkzeug.security import check_password_hash, generate_password_hash

from ..banco import repo_contas, repo_planos
from ..banco.conexao import banco
from ..idioma import tr
from . import email, pessoais, senhas, tempo
from .texto import caixa_alta
from .erros import ErroNegocio, NaoEncontrado

PERFIS = {"dono": "Dono", "editor": "Editor", "leitor": "Leitor"}
RE_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_TENTATIVAS_CONTA = 5
MAX_TENTATIVAS_IP = 20
JANELA = timedelta(minutes=15)
TAMANHO_IMAGEM = 1024 * 1024

# Hash de comparação para o login levar o mesmo tempo quando o e-mail não existe.
_HASH_FALSO = generate_password_hash(secrets.token_hex(16))


def email_valido(endereco):
    return len(endereco) <= 254 and bool(RE_EMAIL.match(endereco))


def _validar_pessoa(nome, endereco, senha):
    nome, endereco = caixa_alta(nome.strip()), endereco.strip().lower()
    if not 2 <= len(nome) <= 100:
        raise ErroNegocio("Informe o seu nome.")
    if not email_valido(endereco):
        raise ErroNegocio("E-mail inválido.")
    senhas.validar_forca(senha)
    if repo_contas.usuario_por_email(endereco):
        raise ErroNegocio("Já existe uma conta com este e-mail.")
    return nome, endereco


def cadastrar(nome_organizacao, nome, endereco, senha, codigo_plano, dados):
    """`dados` traz CPF, telefone, nascimento e endereço, como vieram do formulário."""
    nome_organizacao = caixa_alta(nome_organizacao.strip())
    if not 2 <= len(nome_organizacao) <= 100:
        raise ErroNegocio("Informe o nome da organização.")
    nome, endereco = _validar_pessoa(pessoais.validar_nome(nome), endereco, senha)
    dados = pessoais.validar(dados)
    plano = repo_planos.plano_por_codigo(codigo_plano)
    agora = tempo.agora()
    em_teste = plano and plano["ativo"] and plano["preco_centavos"] > 0 and plano["dias_teste"] > 0
    organizacao_id = repo_contas.criar_organizacao(
        nome_organizacao,
        plano["id"] if em_teste else None,
        tempo.iso(agora + timedelta(days=plano["dias_teste"])) if em_teste else None,
        tempo.iso(agora),
    )
    usuario_id = repo_contas.criar_usuario(
        organizacao_id, nome, endereco, generate_password_hash(senha), "dono", tempo.iso(agora)
    )
    repo_contas.salvar_dados_pessoais(usuario_id, dados)
    return usuario_id


def criar_administrador(nome, endereco, senha):
    """Administrador da plataforma: não pertence a nenhuma organização."""
    nome, endereco = _validar_pessoa(nome, endereco, senha)
    return repo_contas.criar_usuario(
        None, nome, endereco, generate_password_hash(senha), "admin", tempo.iso(tempo.agora())
    )


def autenticar(endereco, senha, ip):
    endereco = endereco.strip().lower()[:254]
    agora = tempo.agora()
    desde = tempo.iso(agora - JANELA)
    chaves = {f"login:{ip}:{endereco}": MAX_TENTATIVAS_CONTA, f"login-ip:{ip}": MAX_TENTATIVAS_IP}
    if any(repo_contas.contar_tentativas(c, desde) >= maximo for c, maximo in chaves.items()):
        raise ErroNegocio("Muitas tentativas. Aguarde 15 minutos e tente de novo.")
    usuario = repo_contas.usuario_por_email(endereco)
    correta = check_password_hash(usuario["senha_hash"] if usuario else _HASH_FALSO, senha)
    if not usuario or not correta:
        for chave in chaves:
            repo_contas.registrar_tentativa(chave, tempo.iso(agora), desde)
        banco().confirmar()  # a tentativa fica registrada mesmo devolvendo erro
        raise ErroNegocio("E-mail ou senha incorretos.")
    repo_contas.limpar_tentativas(f"login:{ip}:{endereco}")
    return usuario


# --- equipe ---------------------------------------------------------------
def _hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


def convidar(organizacao, endereco, perfil):
    endereco = endereco.strip().lower()
    if not email_valido(endereco):
        raise ErroNegocio("E-mail inválido.")
    if perfil not in PERFIS:
        raise ErroNegocio("Perfil inválido.")
    if repo_contas.usuario_por_email(endereco):
        raise ErroNegocio("Este e-mail já tem uma conta na plataforma.")
    token = secrets.token_urlsafe(32)
    agora = tempo.agora()
    repo_contas.criar_convite(
        organizacao["id"], endereco, perfil, _hash_token(token),
        tempo.iso(agora + timedelta(days=7)), tempo.iso(agora),
    )
    link = f"{current_app.config['URL_BASE']}/convite/{token}"
    email.enviar(
        endereco,
        tr("Convite para {nome}", nome=organizacao["nome"]),
        tr("Você foi convidado para a equipe de {nome} como {perfil}.", nome=organizacao["nome"],
           perfil=tr(PERFIS[perfil])) + "\n\n" + tr("Crie sua senha em: {link}", link=link)
        + "\n\n" + tr("O convite vale por 7 dias."),
    )
    return link


def convite_valido(token):
    convite = repo_contas.convite_por_token(_hash_token(token))
    if not convite or convite["expira_em"] < tempo.iso(tempo.agora()):
        raise NaoEncontrado("Convite inválido ou expirado.")
    return convite


def aceitar_convite(token, nome, senha, dados):
    convite = convite_valido(token)
    nome, endereco = _validar_pessoa(pessoais.validar_nome(nome), convite["email"], senha)
    dados = pessoais.validar(dados)
    usuario_id = repo_contas.criar_usuario(
        convite["organizacao_id"], nome, endereco, generate_password_hash(senha),
        convite["perfil"], tempo.iso(tempo.agora()),
    )
    repo_contas.salvar_dados_pessoais(usuario_id, dados)
    repo_contas.remover_convite(convite["organizacao_id"], convite["id"])
    return usuario_id


def atualizar_dados(usuario, nome, dados):
    nome = pessoais.validar_nome(nome)
    dados = pessoais.validar(dados)
    repo_contas.alterar_nome(usuario["id"], nome)
    repo_contas.salvar_dados_pessoais(usuario["id"], dados)


def _outro_membro(organizacao_id, usuario_id, quem_pede_id):
    alvo = repo_contas.usuario_da_organizacao(organizacao_id, usuario_id)
    if not alvo:
        raise NaoEncontrado("Usuário não encontrado.")
    if alvo["id"] == quem_pede_id:
        # Garante que sempre reste pelo menos um dono: ninguém se rebaixa nem se remove.
        raise ErroNegocio("Você não pode alterar o seu próprio acesso.")
    return alvo


def alterar_perfil(organizacao_id, usuario_id, perfil, quem_pede_id):
    if perfil not in PERFIS:
        raise ErroNegocio("Perfil inválido.")
    _outro_membro(organizacao_id, usuario_id, quem_pede_id)
    repo_contas.alterar_perfil(organizacao_id, usuario_id, perfil)


def remover_membro(organizacao_id, usuario_id, quem_pede_id):
    _outro_membro(organizacao_id, usuario_id, quem_pede_id)
    repo_contas.remover_usuario(organizacao_id, usuario_id)


# --- imagens --------------------------------------------------------------
def _tipo_da_imagem(dados):
    """Confere os primeiros bytes; o nome e o tipo informados pelo navegador não valem."""
    if dados.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if dados.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if dados[:4] == b"RIFF" and dados[8:12] == b"WEBP":
        return "image/webp"
    return None


def salvar_imagem(organizacao_id, dados):
    if len(dados) > TAMANHO_IMAGEM:
        raise ErroNegocio("A imagem deve ter no máximo 1 MB.")
    tipo = _tipo_da_imagem(dados)
    if not tipo:
        raise ErroNegocio("Envie uma imagem PNG, JPG ou WEBP.")
    return repo_contas.criar_imagem(organizacao_id, secrets.token_urlsafe(16), tipo, dados)


# --- LGPD -----------------------------------------------------------------
def excluir_conta(organizacao, usuario, senha, confirmacao):
    if not check_password_hash(usuario["senha_hash"], senha):
        raise ErroNegocio("Senha incorreta.")
    if caixa_alta(confirmacao.strip()) != caixa_alta(organizacao["nome"]):
        raise ErroNegocio("Digite o nome da organização exatamente como aparece.")
    repo_contas.excluir_organizacao(organizacao["id"])
