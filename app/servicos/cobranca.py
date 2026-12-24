"""Cobrança isolada do resto do sistema.

Para integrar Mercado Pago, Stripe ou Asaas: crie uma classe que herde de MeioPagamento,
registre em MEIOS e chame registrar_pagamento / registrar_falha a partir do webhook do
provedor, sempre conferindo a assinatura do webhook antes.
"""
import uuid
from abc import ABC, abstractmethod
from datetime import timedelta

from flask import current_app

from ..banco import repo_planos
from . import tempo
from .erros import ErroNegocio, NaoEncontrado

MESES_COBRADOS_NO_ANUAL = 10
CICLOS = {"mensal": timedelta(days=30), "anual": timedelta(days=365)}
FORMAS = {"cartao": "Cartão", "pix": "PIX"}


def preco(plano, ciclo):
    """Em centavos. O anual custa 10 mensalidades (2 meses grátis)."""
    meses = MESES_COBRADOS_NO_ANUAL if ciclo == "anual" else 1
    return plano["preco_centavos"] * meses


class MeioPagamento(ABC):
    @abstractmethod
    def criar_assinatura(self, organizacao, plano, ciclo, forma):
        """Cria no provedor. Devolve (id_externo, pago_agora).

        Os dados do cartão são digitados na página do provedor, nunca passam por aqui.
        """

    @abstractmethod
    def gerar_pix(self, valor_centavos):
        """Devolve o código "copia e cola" de uma cobrança PIX."""

    @abstractmethod
    def cancelar_assinatura(self, id_externo):
        """Interrompe as próximas cobranças no provedor."""


class MeioSimulado(MeioPagamento):
    """Sem dinheiro de verdade: cartão aprova na hora, PIX espera a confirmação simulada."""

    def criar_assinatura(self, organizacao, plano, ciclo, forma):
        return f"sim_{uuid.uuid4().hex}", forma == "cartao"

    def gerar_pix(self, valor_centavos):
        # Propositalmente fora do padrão do Banco Central: nenhum app de banco aceita.
        return f"PIX-SIMULADO-{valor_centavos}-{uuid.uuid4().hex}"

    def cancelar_assinatura(self, id_externo):
        return None


MEIOS = {"simulado": MeioSimulado}


def meio():
    return MEIOS[current_app.config["MEIO_PAGAMENTO"]]()


def simulado():
    return current_app.config["MEIO_PAGAMENTO"] == "simulado"


def assinar(organizacao, plano_id, ciclo="mensal", forma="cartao"):
    plano = repo_planos.plano(plano_id)
    if not plano or not plano["ativo"] or plano["preco_centavos"] <= 0:
        raise NaoEncontrado("Plano não disponível.")
    if ciclo not in CICLOS or forma not in FORMAS:
        raise ErroNegocio("Escolha o ciclo e a forma de pagamento.")
    atual = repo_planos.assinatura_atual(organizacao["id"])
    em_andamento = atual and atual["status"] != "cancelada"
    if em_andamento and (atual["plano_id"], atual["ciclo"]) == (plano["id"], ciclo):
        raise ErroNegocio("Você já assina este plano.")
    repo_planos.excluir_pendentes(organizacao["id"])
    agora = tempo.agora()
    valor = preco(plano, ciclo)
    id_externo, pago = meio().criar_assinatura(organizacao, plano, ciclo, forma)
    if pago and em_andamento:
        cancelar(organizacao)
    # Sem pagamento a assinatura fica pendente e não libera nada.
    assinatura_id = repo_planos.criar_assinatura(
        organizacao["id"], plano["id"], "ativa" if pago else "pendente", id_externo, ciclo, forma,
        tempo.iso(agora + CICLOS[ciclo] if pago else agora), tempo.iso(agora),
    )
    repo_planos.criar_fatura(
        organizacao["id"], assinatura_id, valor, "paga" if pago else "aberta",
        tempo.iso(agora), tempo.iso(agora) if pago else None,
        meio().gerar_pix(valor) if forma == "pix" else None,
    )
    return pago


def confirmar_pix(organizacao):
    """O provedor avisou que o PIX de uma assinatura nova foi pago."""
    pendente = repo_planos.assinatura_pendente(organizacao["id"])
    if not pendente:
        raise ErroNegocio("Não há PIX aguardando pagamento.")
    atual = repo_planos.assinatura_atual(organizacao["id"])
    if atual and atual["status"] != "cancelada":
        cancelar(organizacao)
    agora = tempo.agora()
    repo_planos.quitar_faturas_abertas(organizacao["id"], pendente["id"], tempo.iso(agora))
    repo_planos.atualizar_assinatura(
        organizacao["id"], pendente["id"], "ativa", tempo.iso(agora + CICLOS[pendente["ciclo"]])
    )


def desistir_do_pix(organizacao):
    pendente = repo_planos.assinatura_pendente(organizacao["id"])
    if pendente:
        meio().cancelar_assinatura(pendente["id_externo"])
        repo_planos.excluir_pendentes(organizacao["id"])


def _ativa_ou_atrasada(organizacao):
    atual = repo_planos.assinatura_atual(organizacao["id"])
    if not atual or atual["status"] == "cancelada":
        raise ErroNegocio("Não há assinatura em andamento.")
    return atual


def registrar_falha(organizacao):
    """A cobrança da renovação falhou: abre fatura e marca em atraso."""
    atual = _ativa_ou_atrasada(organizacao)
    if atual["status"] == "em_atraso":
        raise ErroNegocio("A assinatura já está em atraso.")
    agora = tempo.iso(tempo.agora())
    plano = repo_planos.plano(atual["plano_id"])
    repo_planos.atualizar_assinatura(organizacao["id"], atual["id"], "em_atraso", agora)
    valor = preco(plano, atual["ciclo"])
    repo_planos.criar_fatura(
        organizacao["id"], atual["id"], valor, "aberta", agora,
        codigo_pix=meio().gerar_pix(valor) if atual["forma"] == "pix" else None,
    )


def registrar_pagamento(organizacao):
    atual = _ativa_ou_atrasada(organizacao)
    agora = tempo.agora()
    if not repo_planos.quitar_faturas_abertas(organizacao["id"], atual["id"], tempo.iso(agora)):
        raise ErroNegocio("Não há fatura em aberto.")
    repo_planos.atualizar_assinatura(
        organizacao["id"], atual["id"], "ativa", tempo.iso(agora + CICLOS[atual["ciclo"]])
    )


def cancelar(organizacao):
    atual = _ativa_ou_atrasada(organizacao)
    meio().cancelar_assinatura(atual["id_externo"])
    repo_planos.atualizar_assinatura(
        organizacao["id"], atual["id"], "cancelada", atual["periodo_fim"],
        tempo.iso(tempo.agora()),
    )
