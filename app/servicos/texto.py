"""Padrão de escrita dos dados: caixa alta; e-mail em minúsculas; CPF 000.000.000-00.

Senhas, links, códigos e textos do próprio sistema não passam por aqui.
"""
import json

from ..banco.conexao import banco


def caixa_alta(texto):
    return str(texto or "").upper()


def formatar_cpf(digitos):
    d = "".join(c for c in str(digitos) if c.isdigit())
    return f"{d[:3]}.{d[3:6]}.{d[6:9]}-{d[9:]}" if len(d) == 11 else str(digitos)


def _converter(tabela, chave, colunas):
    for linha in banco().todos(f"SELECT {chave}, {', '.join(colunas)} FROM {tabela}"):
        novos = {c: funcao(linha[c]) for c, funcao in colunas.items() if linha[c] is not None}
        if any(novos[c] != linha[c] for c in novos):
            banco().executar(
                f"UPDATE {tabela} SET {', '.join(f'{c} = ?' for c in novos)} WHERE {chave} = ?",
                [*novos.values(), linha[chave]],
            )


def _config(bruta):
    config = json.loads(bruta)
    if "opcoes" in config:
        config["opcoes"] = list(dict.fromkeys(caixa_alta(o) for o in config["opcoes"]))
    if "saltos" in config:
        config["saltos"] = {caixa_alta(o): alvo for o, alvo in config["saltos"].items()}
    return json.dumps(config, ensure_ascii=False)


def padronizar_banco():
    """Converte os dados gravados antes do padrão. Pode rodar mais de uma vez."""
    alta, baixa = caixa_alta, str.lower
    _converter("organizacoes", "id", {"nome": alta})
    _converter("usuarios", "id", {"nome": alta, "email": baixa})
    _converter("convites", "id", {"email": baixa})
    _converter("dados_pessoais", "usuario_id", {
        "cpf": formatar_cpf, "logradouro": alta, "numero": alta, "complemento": alta,
        "bairro": alta, "cidade": alta, "uf": alta})
    _converter("formularios", "id", {"titulo": alta, "descricao": alta, "mensagem_final": alta})
    _converter("secoes", "id", {"titulo": alta, "descricao": alta})
    _converter("perguntas", "id", {"titulo": alta, "config": _config})
    # Nas respostas, o tratamento depende do tipo da pergunta.
    for linha in banco().todos(
            "SELECT i.id, i.valor, p.tipo FROM itens_resposta i "
            "JOIN perguntas p ON p.id = i.pergunta_id"):
        if linha["tipo"] == "anexo":
            continue  # nome do arquivo fica como foi enviado
        novo = baixa(linha["valor"]) if linha["tipo"] == "email" else alta(linha["valor"])
        if novo != linha["valor"]:
            banco().executar("UPDATE itens_resposta SET valor = ? WHERE id = ?", (novo, linha["id"]))
