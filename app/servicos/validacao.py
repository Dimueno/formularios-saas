"""Tipos de pergunta, validação das respostas e regra de pular seção."""
import json
import math
from datetime import date

from ..idioma import tr
from . import pessoais
from .contas import email_valido
from .erros import ErroNegocio
from .texto import caixa_alta, formatar_cpf

TIPOS = {
    "curta": "Resposta curta",
    "paragrafo": "Resposta longa",
    "multipla": "Múltipla escolha",
    "caixas": "Caixas de seleção",
    "lista": "Lista suspensa",
    "escala": "Escala de 1 a 5",
    "data": "Data",
    "email": "E-mail",
    "numero": "Número",
    "cpf": "CPF",
    "telefone": "Telefone",
    "endereco": "Endereço (com CEP)",
    "anexo": "Anexo (documento ou foto)",
}
COM_OPCOES = ("multipla", "caixas", "lista")
COM_SALTO = ("multipla", "lista")
COM_OUTRA = ("multipla", "caixas")
OUTRA = "__outra__"  # valor enviado pela opção "Outra"
PREFIXO_OUTRA = "OUTRA: "
TAMANHO_PADRAO = {"curta": 200, "paragrafo": 2000}
TAMANHO_MAXIMO = 5000


def _numero(texto):
    try:
        n = float(str(texto).replace(",", "."))
    except ValueError:
        return None
    return n if math.isfinite(n) else None


def _outra(valor, config):
    """Texto digitado em "Outra", já no padrão, ou None."""
    if not config.get("outra") or not valor.upper().startswith(PREFIXO_OUTRA):
        return None
    texto = valor[len(PREFIXO_OUTRA):].strip()
    return PREFIXO_OUTRA + caixa_alta(texto)[:200] if texto else None


def _endereco(valor):
    """Recebe o JSON montado pela rota e devolve o endereço em uma linha."""
    try:
        campos = json.loads(valor)
        if not isinstance(campos, dict):
            raise ValueError
    except ValueError:
        raise ErroNegocio("Preencha o endereço completo (use S/N se não houver número).")
    e = pessoais.endereco(campos)
    rua = ", ".join(p for p in (e["logradouro"], e["numero"], e["complemento"], e["bairro"]) if p)
    return f"{rua}, {e['cidade']} - {e['uf']}, CEP {e['cep'][:5]}-{e['cep'][5:]}"


def validar(pergunta, valores):
    """Recebe os textos enviados. Devolve (valores_limpos, mensagem_de_erro ou None)."""
    tipo, config = pergunta["tipo"], pergunta["config"]
    valores = [v.strip() for v in valores if v.strip()]
    if not valores:
        return [], "Esta pergunta é obrigatória." if pergunta["obrigatoria"] else None
    # Padrão dos dados: texto livre em caixa alta, e-mail em minúsculas.
    # As opções de escolha já vêm gravadas no padrão.
    if tipo == "email":
        valores = [v.lower() for v in valores]
    elif tipo in TAMANHO_PADRAO:
        valores = [caixa_alta(v) for v in valores]
    if tipo == "caixas":
        limpos = [v if v in config["opcoes"] else _outra(v, config) for v in valores]
        if None in limpos:
            return [], "Opção inválida."
        return list(dict.fromkeys(limpos)), None
    valor = valores[0]
    erro = None
    if tipo in ("multipla", "lista") and valor not in config["opcoes"]:
        outra = _outra(valor, config) if tipo == "multipla" else None
        if outra:
            valor = outra
        else:
            erro = "Opção inválida."
    elif tipo == "cpf":
        if pessoais.cpf_valido(valor):
            valor = formatar_cpf(valor)
        else:
            erro = "CPF inválido."
    elif tipo in ("telefone", "endereco"):
        try:
            if tipo == "endereco":
                valor = _endereco(valor)
            else:
                n = pessoais.telefone(valor)
                valor = f"({n[:2]}) {n[2:-4]}-{n[-4:]}"
        except ErroNegocio as falha:
            erro = str(falha)
    elif tipo == "escala" and valor not in ("1", "2", "3", "4", "5"):
        erro = "Escolha um valor de 1 a 5."
    elif tipo == "email" and not email_valido(valor):
        erro = "Informe um e-mail válido."
    elif tipo == "data":
        try:
            valor = date.fromisoformat(valor).isoformat()
        except ValueError:
            erro = "Data inválida."
    elif tipo == "numero":
        n = _numero(valor)
        minimo, maximo = config.get("minimo"), config.get("maximo")
        if n is None:
            erro = "Informe um número."
        elif minimo is not None and n < minimo:
            erro = tr("O número deve ser no mínimo {valor}.", valor=f"{minimo:g}")
        elif maximo is not None and n > maximo:
            erro = tr("O número deve ser no máximo {valor}.", valor=f"{maximo:g}")
        else:
            valor = f"{n:.15g}"
    elif tipo in TAMANHO_PADRAO:
        limite = config.get("tamanho_maximo") or TAMANHO_PADRAO[tipo]
        if len(valor) > limite:
            erro = tr("Use no máximo {limite} caracteres.", limite=limite)
    return ([] if erro else [valor]), erro


def proxima_secao(secoes, indice, valores_por_pergunta):
    """Índice da próxima seção; len(secoes) significa enviar o formulário.

    Vale o salto da última pergunta respondida que tiver regra. Só se salta para frente.
    """
    destino = indice + 1
    for p in secoes[indice]["perguntas"]:
        escolha = valores_por_pergunta.get(p["id"]) or []
        saltos = p["config"].get("saltos") or {}
        if p["tipo"] in COM_SALTO and escolha and escolha[0] in saltos:
            alvo = saltos[escolha[0]]
            destino = len(secoes) if alvo == "fim" else max(int(alvo), indice + 1)
    return min(destino, len(secoes))


def validar_formulario(secoes, obter):
    """Valida só o caminho percorrido. `obter(pergunta_id)` devolve a lista enviada.

    Devolve (itens [(pergunta_id, valor)], erros {pergunta_id: mensagem}).
    """
    itens, erros, indice = [], {}, 0
    while indice < len(secoes):
        respondidas = {}
        for p in secoes[indice]["perguntas"]:
            valores, erro = validar(p, obter(p["id"]))
            if erro:
                erros[p["id"]] = erro
            respondidas[p["id"]] = valores
            itens += [(p["id"], v) for v in valores]
        indice = proxima_secao(secoes, indice, respondidas)
    return itens, erros
