"""Formulários, seções e perguntas. Toda consulta do painel filtra por organizacao_id."""
import json

from .conexao import banco

CAMPOS_EDITAVEIS = (
    "titulo", "descricao", "encerra_em", "uma_resposta", "avisar_email",
    "mensagem_final", "cor",
)


def listar(organizacao_id):
    return banco().todos(
        "SELECT f.*, (SELECT COUNT(*) FROM respostas r WHERE r.formulario_id = f.id "
        "AND r.organizacao_id = f.organizacao_id) AS total_respostas "
        "FROM formularios f WHERE f.organizacao_id = ? ORDER BY f.atualizado_em DESC, f.id DESC",
        (organizacao_id,),
    )


def contar(organizacao_id):
    return banco().um(
        "SELECT COUNT(*) AS n FROM formularios WHERE organizacao_id = ?", (organizacao_id,)
    )["n"]


def buscar(organizacao_id, formulario_id):
    return banco().um(
        "SELECT * FROM formularios WHERE organizacao_id = ? AND id = ?",
        (organizacao_id, formulario_id),
    )


def buscar_por_token(token):
    """Usada só pelo link público; o token aleatório é a credencial."""
    return banco().um("SELECT * FROM formularios WHERE token = ?", (token,))


def criar(organizacao_id, token, titulo, agora):
    return banco().inserir(
        "INSERT INTO formularios (organizacao_id, token, titulo, criado_em, atualizado_em) "
        "VALUES (?,?,?,?,?)",
        (organizacao_id, token, titulo, agora, agora),
    )


def atualizar(organizacao_id, formulario_id, dados, versao_esperada, agora):
    atribuicoes = ", ".join(f"{c} = ?" for c in CAMPOS_EDITAVEIS)
    cursor = banco().executar(
        f"UPDATE formularios SET {atribuicoes}, versao = versao + 1, atualizado_em = ? "
        "WHERE organizacao_id = ? AND id = ? AND versao = ?",
        [dados[c] for c in CAMPOS_EDITAVEIS]
        + [agora, organizacao_id, formulario_id, versao_esperada],
    )
    return cursor.rowcount == 1


def definir_aberto(organizacao_id, formulario_id, aberto):
    banco().executar(
        "UPDATE formularios SET aberto = ? WHERE organizacao_id = ? AND id = ?",
        (int(aberto), organizacao_id, formulario_id),
    )


def definir_imagem(organizacao_id, formulario_id, imagem_id):
    banco().executar(
        "UPDATE formularios SET imagem_id = ? WHERE organizacao_id = ? AND id = ?",
        (imagem_id, organizacao_id, formulario_id),
    )


def excluir(organizacao_id, formulario_id):
    banco().executar(
        "DELETE FROM formularios WHERE organizacao_id = ? AND id = ?",
        (organizacao_id, formulario_id),
    )


def secoes(organizacao_id, formulario_id):
    """Seções em ordem, cada uma com suas perguntas."""
    lista = banco().todos(
        "SELECT * FROM secoes WHERE organizacao_id = ? AND formulario_id = ? ORDER BY posicao",
        (organizacao_id, formulario_id),
    )
    perguntas = banco().todos(
        "SELECT * FROM perguntas WHERE organizacao_id = ? AND formulario_id = ? ORDER BY posicao",
        (organizacao_id, formulario_id),
    )
    for p in perguntas:
        p["config"] = json.loads(p["config"])
    for s in lista:
        s["perguntas"] = [p for p in perguntas if p["secao_id"] == s["id"]]
    return lista


def salvar_estrutura(organizacao_id, formulario_id, secoes_novas):
    """Grava seções e perguntas preservando o id das que já existiam (e suas respostas)."""
    bd = banco()
    dono = (organizacao_id, formulario_id)
    atuais = {p["id"] for s in secoes(*dono) for p in s["perguntas"]}
    antigas = [s["id"] for s in secoes(*dono)]
    mantidas = set()
    for i, secao in enumerate(secoes_novas):
        secao_id = bd.inserir(
            "INSERT INTO secoes (organizacao_id, formulario_id, posicao, titulo, descricao) "
            "VALUES (?,?,?,?,?)",
            (*dono, i, secao["titulo"], secao["descricao"]),
        )
        for j, p in enumerate(secao["perguntas"]):
            valores = (
                secao_id, j, p["tipo"], p["titulo"], p["obrigatoria"],
                json.dumps(p["config"], ensure_ascii=False),
            )
            if p.get("id") in atuais and p["id"] not in mantidas:
                mantidas.add(p["id"])
                bd.executar(
                    "UPDATE perguntas SET secao_id = ?, posicao = ?, tipo = ?, titulo = ?, "
                    "obrigatoria = ?, config = ? "
                    "WHERE organizacao_id = ? AND formulario_id = ? AND id = ?",
                    (*valores, *dono, p["id"]),
                )
            else:
                bd.executar(
                    "INSERT INTO perguntas (secao_id, posicao, tipo, titulo, obrigatoria, "
                    "config, organizacao_id, formulario_id) VALUES (?,?,?,?,?,?,?,?)",
                    (*valores, *dono),
                )
    for pergunta_id in atuais - mantidas:
        bd.executar(
            "DELETE FROM perguntas WHERE organizacao_id = ? AND formulario_id = ? AND id = ?",
            (*dono, pergunta_id),
        )
    for secao_id in antigas:
        bd.executar(
            "DELETE FROM secoes WHERE organizacao_id = ? AND formulario_id = ? AND id = ?",
            (*dono, secao_id),
        )


def imagens_das_perguntas(organizacao_id, formulario_id=None):
    """Ids das imagens usadas nas perguntas de um formulário (ou de todos da organização)."""
    sql = "SELECT config FROM perguntas WHERE organizacao_id = ?"
    parametros = [organizacao_id]
    if formulario_id:
        sql += " AND formulario_id = ?"
        parametros.append(formulario_id)
    return {i for p in banco().todos(sql, parametros)
            if (i := json.loads(p["config"]).get("imagem"))}
