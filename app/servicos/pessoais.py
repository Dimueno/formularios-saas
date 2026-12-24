"""Validação dos dados pessoais: nome, CPF, contato, nascimento e endereço."""
from datetime import date

from . import cep as servico_cep
from .erros import ErroNegocio
from .texto import caixa_alta, formatar_cpf

UFS = ("AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO").split()
CAMPOS = ("cpf", "telefone", "nascimento", "cep", "logradouro", "numero", "complemento",
          "bairro", "cidade", "uf")


def validar_nome(nome):
    nome = caixa_alta(" ".join(str(nome or "").split()))
    if len(nome.split()) < 2 or len(nome) > 100:
        raise ErroNegocio("Informe nome e sobrenome.")
    return nome


def cpf_valido(cpf):
    cpf = servico_cep.somente_digitos(cpf)
    if len(cpf) != 11 or cpf == cpf[0] * 11:
        return False
    for tamanho in (9, 10):
        soma = sum(int(d) * peso for d, peso in zip(cpf[:tamanho], range(tamanho + 1, 1, -1)))
        if int(cpf[tamanho]) != soma * 10 % 11 % 10:
            return False
    return True


def telefone(texto):
    numero = servico_cep.somente_digitos(texto)
    celular = len(numero) == 11 and numero[2] == "9"
    fixo = len(numero) == 10 and numero[2] in "2345"
    if not (celular or fixo) or "0" in numero[:2]:
        raise ErroNegocio("Informe o telefone com DDD, por exemplo (31) 9 9999-9999.")
    return numero


def _nascimento(texto):
    try:
        data = date.fromisoformat(str(texto or ""))
    except ValueError:
        raise ErroNegocio("Data de nascimento inválida.")
    hoje = date.today()
    if not hoje.year - 120 <= data.year or data >= hoje:
        raise ErroNegocio("Data de nascimento inválida.")
    return data.isoformat()


def endereco(f):
    numero_cep = servico_cep.somente_digitos(f.get("cep"))
    if len(numero_cep) != 8:
        raise ErroNegocio("O CEP precisa ter 8 números.")
    campos = {c: caixa_alta(" ".join(str(f.get(c) or "").split()))[:120]
              for c in ("logradouro", "numero", "complemento", "bairro", "cidade")}
    campos["uf"] = str(f.get("uf") or "").strip().upper()
    obrigatorios = ("logradouro", "numero", "bairro", "cidade")
    if not all(campos[c] for c in obrigatorios) or campos["uf"] not in UFS:
        raise ErroNegocio("Preencha o endereço completo (use S/N se não houver número).")
    try:
        achado = servico_cep.consultar(numero_cep)
    except servico_cep.CepIndisponivel:
        return {"cep": numero_cep, **campos}  # sem o serviço, vale o que foi digitado
    if not achado:
        raise ErroNegocio("CEP não encontrado.")
    if achado["uf"] != campos["uf"] or achado["cidade"].casefold() != campos["cidade"].casefold():
        raise ErroNegocio("A cidade e o estado não correspondem ao CEP.")
    return {"cep": numero_cep, **campos}


def validar(f):
    """Recebe o formulário e devolve os campos limpos, ou levanta ErroNegocio."""
    cpf = servico_cep.somente_digitos(f.get("cpf"))
    if not cpf_valido(cpf):
        raise ErroNegocio("CPF inválido.")
    return {"cpf": formatar_cpf(cpf), "telefone": telefone(f.get("telefone")),
            "nascimento": _nascimento(f.get("nascimento")), **endereco(f)}
