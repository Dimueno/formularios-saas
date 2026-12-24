"""Planos, assinaturas, faturas e consumo mensal."""
from .conexao import banco

CAMPOS_PLANO = (
    "codigo", "nome", "preco_centavos", "max_formularios", "max_respostas_mes",
    "marca_plataforma", "exporta_excel", "aviso_email", "logo_proprio", "dias_teste", "ativo", "anexos",
)


def planos(somente_ativos=True):
    filtro = "WHERE ativo = 1 " if somente_ativos else ""
    return banco().todos(f"SELECT * FROM planos {filtro}ORDER BY preco_centavos, id")


def plano(plano_id):
    return banco().um("SELECT * FROM planos WHERE id = ?", (plano_id,))


def plano_por_codigo(codigo):
    return banco().um("SELECT * FROM planos WHERE codigo = ?", (codigo,))


def criar_plano(dados):
    return banco().inserir(
        f"INSERT INTO planos ({', '.join(CAMPOS_PLANO)}) "
        f"VALUES ({', '.join('?' * len(CAMPOS_PLANO))})",
        [dados[c] for c in CAMPOS_PLANO],
    )


def atualizar_plano(plano_id, dados):
    atribuicoes = ", ".join(f"{c} = ?" for c in CAMPOS_PLANO)
    banco().executar(
        f"UPDATE planos SET {atribuicoes} WHERE id = ?",
        [dados[c] for c in CAMPOS_PLANO] + [plano_id],
    )


# --- consumo --------------------------------------------------------------
def respostas_no_mes(organizacao_id, mes):
    linha = banco().um(
        "SELECT respostas FROM uso_mensal WHERE organizacao_id = ? AND mes = ?",
        (organizacao_id, mes),
    )
    return linha["respostas"] if linha else 0


def consumir_resposta(organizacao_id, mes, limite):
    """Soma 1 no contador só se ainda houver cota. Atômico: não estoura com envios simultâneos."""
    bd = banco()
    bd.executar(
        "INSERT INTO uso_mensal (organizacao_id, mes, respostas) VALUES (?,?,0) "
        "ON CONFLICT (organizacao_id, mes) DO NOTHING",
        (organizacao_id, mes),
    )
    cursor = bd.executar(
        "UPDATE uso_mensal SET respostas = respostas + 1 "
        "WHERE organizacao_id = ? AND mes = ? AND respostas < ?",
        (organizacao_id, mes, limite),
    )
    return cursor.rowcount == 1


# --- assinaturas e faturas ------------------------------------------------
def assinatura_atual(organizacao_id):
    """A que vale. Um PIX ainda não pago ('pendente') não substitui a assinatura em vigor."""
    return banco().um(
        "SELECT * FROM assinaturas WHERE organizacao_id = ? AND status <> 'pendente' "
        "ORDER BY id DESC LIMIT 1",
        (organizacao_id,),
    )


def assinatura_pendente(organizacao_id):
    return banco().um(
        "SELECT a.*, p.nome AS plano, f.codigo_pix, f.valor_centavos FROM assinaturas a "
        "JOIN planos p ON p.id = a.plano_id "
        "JOIN faturas f ON f.assinatura_id = a.id AND f.organizacao_id = a.organizacao_id "
        "WHERE a.organizacao_id = ? AND a.status = 'pendente' ORDER BY a.id DESC LIMIT 1",
        (organizacao_id,),
    )


def excluir_pendentes(organizacao_id):
    banco().executar(
        "DELETE FROM assinaturas WHERE organizacao_id = ? AND status = 'pendente'",
        (organizacao_id,),
    )


def criar_assinatura(organizacao_id, plano_id, status, id_externo, ciclo, forma, periodo_fim,
                     criada_em):
    return banco().inserir(
        "INSERT INTO assinaturas (organizacao_id, plano_id, status, id_externo, ciclo, forma, "
        "periodo_fim, criada_em) VALUES (?,?,?,?,?,?,?,?)",
        (organizacao_id, plano_id, status, id_externo, ciclo, forma, periodo_fim, criada_em),
    )


def atualizar_assinatura(organizacao_id, assinatura_id, status, periodo_fim, cancelada_em=None):
    banco().executar(
        "UPDATE assinaturas SET status = ?, periodo_fim = ?, cancelada_em = ? "
        "WHERE organizacao_id = ? AND id = ?",
        (status, periodo_fim, cancelada_em, organizacao_id, assinatura_id),
    )


def criar_fatura(organizacao_id, assinatura_id, valor, status, criada_em, paga_em=None,
                 codigo_pix=None):
    banco().executar(
        "INSERT INTO faturas (organizacao_id, assinatura_id, valor_centavos, status, criada_em, "
        "paga_em, codigo_pix) VALUES (?,?,?,?,?,?,?)",
        (organizacao_id, assinatura_id, valor, status, criada_em, paga_em, codigo_pix),
    )


def quitar_faturas_abertas(organizacao_id, assinatura_id, paga_em):
    cursor = banco().executar(
        "UPDATE faturas SET status = 'paga', paga_em = ? "
        "WHERE organizacao_id = ? AND assinatura_id = ? AND status = 'aberta'",
        (paga_em, organizacao_id, assinatura_id),
    )
    return cursor.rowcount


def faturas(organizacao_id):
    return banco().todos(
        "SELECT f.*, a.ciclo, a.forma FROM faturas f "
        "JOIN assinaturas a ON a.id = f.assinatura_id AND a.organizacao_id = f.organizacao_id "
        "WHERE f.organizacao_id = ? ORDER BY f.id DESC",
        (organizacao_id,),
    )
