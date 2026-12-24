"""Administração da plataforma."""
import re

from ..banco import repo_admin, repo_contas, repo_planos
from . import planos, tempo
from .erros import ErroNegocio, NaoEncontrado


def visao_geral():
    organizacoes = repo_admin.organizacoes(tempo.mes_atual())
    for linha in organizacoes:
        atual = planos.situacao(repo_contas.organizacao(linha["id"]))
        linha["plano"] = atual["plano"]["nome"]
        linha["origem"] = atual["origem"]
    return {
        "organizacoes": organizacoes,
        "assinaturas": repo_admin.assinaturas(),
        "receita_mes": repo_admin.receita(*tempo.inicio_e_fim_do_mes()),
    }


def bloquear(organizacao_id, bloqueada):
    if not repo_contas.organizacao(organizacao_id):
        raise NaoEncontrado("Organização não encontrada.")
    repo_admin.definir_bloqueio(organizacao_id, bloqueada)


def salvar_plano(campos, plano_id=None):
    atual = repo_planos.plano(plano_id) if plano_id else None
    if plano_id and not atual:
        raise NaoEncontrado("Plano não encontrado.")
    codigo = atual["codigo"] if atual else campos.get("codigo", "").strip().lower()
    nome = campos.get("nome", "").strip()
    if not re.fullmatch(r"[a-z0-9_-]{2,30}", codigo) or not nome:
        raise ErroNegocio("Informe nome e um código com letras minúsculas e números.")
    if not atual and repo_planos.plano_por_codigo(codigo):
        raise ErroNegocio("Já existe um plano com este código.")
    try:
        preco = round(float(campos.get("preco", "0").replace(",", ".")) * 100)
        numeros = {c: int(campos.get(c, "0"))
                   for c in ("max_formularios", "max_respostas_mes", "dias_teste")}
    except (ValueError, OverflowError):
        raise ErroNegocio("Preço e limites precisam ser números.")
    if not 0 <= preco <= 10**8 or any(not 0 <= n <= 10**8 for n in numeros.values()):
        raise ErroNegocio("Preço e limites fora do intervalo permitido.")
    dados = {"codigo": codigo, "nome": nome[:50], "preco_centavos": preco, **numeros}
    for flag in ("marca_plataforma", "exporta_excel", "aviso_email", "logo_proprio", "ativo", "anexos"):
        dados[flag] = int(flag in campos)
    if codigo == "gratis":
        # É o plano de retorno de quem não paga: precisa existir e continuar de graça.
        dados.update(preco_centavos=0, ativo=1, dias_teste=0)
    if atual:
        repo_planos.atualizar_plano(plano_id, dados)
    else:
        repo_planos.criar_plano(dados)


PLANOS_PADRAO = (
    ("gratis", "Grátis", 0, 3, 100, 1, 0, 0, 0, 0, 1, 0),
    ("basico", "Básico", 2990, 20, 1000, 0, 1, 1, 1, 14, 1, 0),
    ("profissional", "Profissional", 7990, 200, 10000, 0, 1, 1, 1, 14, 1, 1),
)


def garantir_planos_padrao():
    for valores in PLANOS_PADRAO:
        if not repo_planos.plano_por_codigo(valores[0]):
            repo_planos.criar_plano(dict(zip(repo_planos.CAMPOS_PLANO, valores)))
