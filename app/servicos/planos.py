"""Plano em vigor, limites de uso e avisos.

O plano é calculado na hora, sem tarefa agendada: assinatura paga > teste > grátis.
Rebaixar o plano nunca apaga nada; só impede criar ou receber além do limite.
"""
from datetime import timedelta

from ..banco import repo_formularios, repo_planos
from ..idioma import tr
from . import tempo
from .erros import LimiteDoPlano

TOLERANCIA_ATRASO = timedelta(days=7)
AVISAR_A_PARTIR_DE = 0.8
AVISAR_TESTE_DIAS = 3


def situacao(organizacao):
    """Devolve {'plano', 'origem', 'dias_teste', 'assinatura'}."""
    agora = tempo.agora()
    assinatura = repo_planos.assinatura_atual(organizacao["id"])
    if assinatura:
        fim = tempo.ler(assinatura["periodo_fim"])
        vale = {
            "ativa": agora <= fim + TOLERANCIA_ATRASO,
            "em_atraso": agora <= fim + TOLERANCIA_ATRASO,
            "cancelada": agora <= fim,  # usa até o fim do período já pago
        }[assinatura["status"]]
        if vale:
            return {"plano": repo_planos.plano(assinatura["plano_id"]), "origem": "assinatura",
                    "dias_teste": None, "assinatura": assinatura}
    if not assinatura and organizacao["teste_ate"]:
        restante = tempo.ler(organizacao["teste_ate"]) - agora
        if restante.total_seconds() > 0:
            dias = restante.days + (1 if restante.seconds else 0)
            return {"plano": repo_planos.plano(organizacao["plano_teste_id"]), "origem": "teste",
                    "dias_teste": dias, "assinatura": None}
    return {"plano": repo_planos.plano_por_codigo("gratis"), "origem": "gratis",
            "dias_teste": None, "assinatura": assinatura}


def plano_em_vigor(organizacao):
    return situacao(organizacao)["plano"]


def uso(organizacao):
    plano = plano_em_vigor(organizacao)
    return {
        "formularios": (repo_formularios.contar(organizacao["id"]), plano["max_formularios"]),
        "respostas": (
            repo_planos.respostas_no_mes(organizacao["id"], tempo.mes_atual()),
            plano["max_respostas_mes"],
        ),
    }


def avisos(organizacao):
    lista = []
    atual = situacao(organizacao)
    if atual["origem"] == "teste" and atual["dias_teste"] <= AVISAR_TESTE_DIAS:
        lista.append(("alerta", tr("Seu teste grátis termina em {dias} dia(s). Assine para manter os recursos do plano pago.", dias=atual["dias_teste"])))
    assinatura = atual["assinatura"]
    if assinatura and assinatura["status"] == "em_atraso":
        lista.append(("erro", tr("Há uma fatura em atraso. Regularize para não voltar ao plano grátis.")))
    nomes = {"formularios": "formulários", "respostas": "respostas deste mês"}
    for chave, (usado, maximo) in uso(organizacao).items():
        nome = tr(nomes[chave])
        if usado >= maximo:
            consequencia = (tr("Não é possível criar novos.") if chave == "formularios"
                            else tr("Novas respostas estão bloqueadas."))
            lista.append(("erro", tr("Limite de {nome} atingido ({usado}/{maximo}). {consequencia} Nada foi apagado.", nome=nome, usado=usado, maximo=maximo, consequencia=consequencia)))
        elif usado >= maximo * AVISAR_A_PARTIR_DE:
            lista.append(("alerta", tr("Você está perto do limite de {nome} ({usado}/{maximo}).", nome=nome, usado=usado, maximo=maximo)))
    return lista


def exigir_vaga_para_formulario(organizacao):
    usado, maximo = uso(organizacao)["formularios"]
    if usado >= maximo:
        raise LimiteDoPlano(tr("Seu plano permite {maximo} formulários. Faça upgrade para criar mais.", maximo=maximo))


def exigir_recurso(organizacao, recurso, nome):
    if not plano_em_vigor(organizacao)[recurso]:
        raise LimiteDoPlano(tr("{nome} não está disponível no seu plano.", nome=tr(nome)))


def tem_cota_de_resposta(organizacao):
    usado, maximo = uso(organizacao)["respostas"]
    return usado < maximo


def consumir_resposta(organizacao):
    plano = plano_em_vigor(organizacao)
    if not repo_planos.consumir_resposta(
        organizacao["id"], tempo.mes_atual(), plano["max_respostas_mes"]
    ):
        raise LimiteDoPlano("Este formulário não está recebendo respostas no momento.")
