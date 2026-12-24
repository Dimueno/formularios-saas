"""Respostas e seus itens."""
from .conexao import banco


def ja_respondeu(organizacao_id, formulario_id, respondente):
    return banco().um(
        "SELECT 1 AS x FROM respostas "
        "WHERE organizacao_id = ? AND formulario_id = ? AND respondente = ?",
        (organizacao_id, formulario_id, respondente),
    ) is not None


def criar(organizacao_id, formulario_id, respondente, criada_em, itens):
    bd = banco()
    resposta_id = bd.inserir(
        "INSERT INTO respostas (organizacao_id, formulario_id, respondente, criada_em) "
        "VALUES (?,?,?,?)",
        (organizacao_id, formulario_id, respondente, criada_em),
    )
    for pergunta_id, valor in itens:
        bd.executar(
            "INSERT INTO itens_resposta (organizacao_id, resposta_id, pergunta_id, valor) "
            "VALUES (?,?,?,?)",
            (organizacao_id, resposta_id, pergunta_id, valor),
        )
    return resposta_id


def listar(organizacao_id, formulario_id):
    """Respostas da mais nova para a mais antiga, com 'valores' = {pergunta_id: [valores]}."""
    respostas = banco().todos(
        "SELECT id, criada_em FROM respostas WHERE organizacao_id = ? AND formulario_id = ? "
        "ORDER BY id DESC",
        (organizacao_id, formulario_id),
    )
    por_id = {r["id"]: r for r in respostas}
    for r in respostas:
        r["valores"] = {}
    itens = banco().todos(
        "SELECT i.resposta_id, i.pergunta_id, i.valor FROM itens_resposta i "
        "JOIN respostas r ON r.id = i.resposta_id "
        "WHERE i.organizacao_id = ? AND r.organizacao_id = ? AND r.formulario_id = ? "
        "ORDER BY i.id",
        (organizacao_id, organizacao_id, formulario_id),
    )
    for item in itens:
        por_id[item["resposta_id"]]["valores"].setdefault(item["pergunta_id"], []).append(
            item["valor"]
        )
    return respostas


def excluir(organizacao_id, formulario_id, resposta_id):
    cursor = banco().executar(
        "DELETE FROM respostas WHERE organizacao_id = ? AND formulario_id = ? AND id = ?",
        (organizacao_id, formulario_id, resposta_id),
    )
    return cursor.rowcount == 1


def excluir_todas(organizacao_id, formulario_id):
    banco().executar(
        "DELETE FROM respostas WHERE organizacao_id = ? AND formulario_id = ?",
        (organizacao_id, formulario_id),
    )


# --- anexos ----------------------------------------------------------------
def criar_anexo(organizacao_id, formulario_id, resposta_id, pergunta_id, nome, tipo, dados):
    banco().executar(
        "INSERT INTO anexos (organizacao_id, formulario_id, resposta_id, pergunta_id, nome, "
        "tipo, dados) VALUES (?,?,?,?,?,?,?)",
        (organizacao_id, formulario_id, resposta_id, pergunta_id, nome, tipo, dados),
    )


def ids_dos_anexos(organizacao_id, formulario_id):
    """{(resposta_id, pergunta_id): anexo_id}, sem carregar os arquivos."""
    return {(a["resposta_id"], a["pergunta_id"]): a["id"] for a in banco().todos(
        "SELECT id, resposta_id, pergunta_id FROM anexos "
        "WHERE organizacao_id = ? AND formulario_id = ?", (organizacao_id, formulario_id))}


def anexo(organizacao_id, formulario_id, anexo_id):
    return banco().um(
        "SELECT nome, tipo, dados FROM anexos "
        "WHERE organizacao_id = ? AND formulario_id = ? AND id = ?",
        (organizacao_id, formulario_id, anexo_id),
    )
