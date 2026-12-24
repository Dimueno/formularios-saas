"""Busca de endereço pelo CEP (ViaCEP). Só o número do CEP sai do sistema."""
import json
import re
import urllib.request

from flask import current_app


class CepIndisponivel(Exception):
    """O serviço não respondeu; o endereço pode ser digitado à mão."""


def _viacep(cep):
    try:
        with urllib.request.urlopen(f"https://viacep.com.br/ws/{cep}/json/", timeout=5) as resposta:
            return json.load(resposta)
    except (OSError, ValueError) as erro:
        raise CepIndisponivel from erro


def somente_digitos(texto):
    return re.sub(r"\D", "", str(texto or ""))


def consultar(cep):
    """Devolve o endereço, ou None se o CEP não existe."""
    cep = somente_digitos(cep)
    if len(cep) != 8:
        return None
    dados = current_app.config.get("BUSCA_CEP", _viacep)(cep)
    if not dados or dados.get("erro"):
        return None
    return {"logradouro": dados.get("logradouro", ""), "bairro": dados.get("bairro", ""),
            "cidade": dados.get("localidade", ""), "uf": dados.get("uf", "")}
