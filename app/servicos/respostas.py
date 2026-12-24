"""Recebimento pelo link público e gestão das respostas."""
import hashlib
import hmac

from flask import current_app

from ..banco import repo_contas, repo_formularios, repo_respostas
from . import anexos, email, planos, tempo
from .erros import ErroNegocio, NaoEncontrado
from .formularios import obter
from .validacao import validar_formulario


class JaRespondeu(ErroNegocio):
    pass


def formulario_publico(token):
    formulario = repo_formularios.buscar_por_token(token)
    if not formulario:
        raise NaoEncontrado("Formulário não encontrado.")
    organizacao = repo_contas.organizacao(formulario["organizacao_id"])
    return formulario, organizacao


def motivo_indisponivel(formulario, organizacao):
    """None se o formulário pode receber respostas."""
    if organizacao["bloqueada"] or not formulario["aberto"]:
        return "Este formulário não está aceitando respostas."
    if formulario["encerra_em"] and formulario["encerra_em"] <= tempo.iso(tempo.agora()):
        return "O prazo para responder este formulário terminou."
    if not planos.tem_cota_de_resposta(organizacao):
        return "Este formulário não está recebendo respostas no momento."
    return None


def identificar(formulario, ip, navegador):
    """Código irreversível de quem responde; o IP em si não é guardado."""
    segredo = current_app.config["SECRET_KEY"].encode()
    base = f"{formulario['id']}|{ip}|{navegador}".encode()
    return hmac.new(segredo, base, hashlib.sha256).hexdigest()


def secoes_publicas(organizacao, formulario_id):
    """O que aparece para quem responde: sem o recurso no plano, os anexos ficam de fora."""
    secoes = repo_formularios.secoes(organizacao["id"], formulario_id)
    if not planos.plano_em_vigor(organizacao)["anexos"]:
        for s in secoes:
            s["perguntas"] = [p for p in s["perguntas"] if p["tipo"] != "anexo"]
    return secoes


def receber(formulario, organizacao, obter_valores, respondente, ja_marcado=False,
            obter_arquivo=None):
    """Devolve o dicionário de erros por pergunta; vazio significa resposta gravada."""
    motivo = motivo_indisponivel(formulario, organizacao)
    if motivo:
        raise ErroNegocio(motivo)
    unica = bool(formulario["uma_resposta"])
    if unica and (ja_marcado or repo_respostas.ja_respondeu(
            organizacao["id"], formulario["id"], respondente)):
        raise JaRespondeu("Você já respondeu este formulário.")
    secoes = secoes_publicas(organizacao, formulario["id"])
    itens, erros = validar_formulario(secoes, obter_valores)
    de_anexo = {p["id"] for s in secoes for p in s["perguntas"] if p["tipo"] == "anexo"}
    arquivos = []
    for i, (pergunta_id, _nome) in enumerate(itens):
        if pergunta_id not in de_anexo:
            continue
        try:
            arquivo = anexos.ler(obter_arquivo(pergunta_id))
        except ErroNegocio as falha:
            erros[pergunta_id] = str(falha)
        else:
            arquivos.append((pergunta_id, *arquivo))
            itens[i] = (pergunta_id, arquivo[0])
    if sum(len(a[3]) for a in arquivos) > anexos.MAX_POR_RESPOSTA:
        raise ErroNegocio("Os arquivos somados passam de 10 MB.")
    if erros:
        return erros
    if not itens:
        raise ErroNegocio("Preencha pelo menos uma resposta.")
    planos.consumir_resposta(organizacao)
    resposta_id = repo_respostas.criar(
        organizacao["id"], formulario["id"], respondente if unica else None,
        tempo.iso(tempo.agora()), itens,
    )
    for pergunta_id, nome, tipo, dados in arquivos:
        repo_respostas.criar_anexo(
            organizacao["id"], formulario["id"], resposta_id, pergunta_id, nome, tipo, dados)
    return {}


def avisar_equipe(formulario, organizacao):
    """Chamado depois de gravar. O e-mail não leva o conteúdo da resposta."""
    if not formulario["avisar_email"] or not planos.plano_em_vigor(organizacao)["aviso_email"]:
        return
    link = f"{current_app.config['URL_BASE']}/formularios/{formulario['id']}/respostas"
    for usuario in repo_contas.usuarios(organizacao["id"]):
        if usuario["perfil"] in ("dono", "editor"):
            email.enviar(usuario["email"], f"Nova resposta: {formulario['titulo']}",
                         f"Chegou uma resposta nova.\n\nVeja em: {link}")


def listar(organizacao_id, formulario_id):
    obter(organizacao_id, formulario_id)
    return repo_respostas.listar(organizacao_id, formulario_id)


def excluir(organizacao_id, formulario_id, resposta_id):
    obter(organizacao_id, formulario_id)
    if not repo_respostas.excluir(organizacao_id, formulario_id, resposta_id):
        raise NaoEncontrado("Resposta não encontrada.")


def excluir_todas(organizacao_id, formulario_id):
    obter(organizacao_id, formulario_id)
    repo_respostas.excluir_todas(organizacao_id, formulario_id)
