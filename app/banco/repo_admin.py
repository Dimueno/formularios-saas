"""Consultas que atravessam organizações. Só o painel do administrador da plataforma usa.

Traz números e cadastro, nunca o conteúdo de formulários ou respostas.
"""
from .conexao import banco


def organizacoes(mes):
    return banco().todos(
        "SELECT o.id, o.nome, o.bloqueada, o.criada_em, "
        "(SELECT COUNT(*) FROM usuarios u WHERE u.organizacao_id = o.id) AS usuarios, "
        "(SELECT COUNT(*) FROM formularios f WHERE f.organizacao_id = o.id) AS formularios, "
        "COALESCE((SELECT respostas FROM uso_mensal m WHERE m.organizacao_id = o.id "
        "AND m.mes = ?), 0) AS respostas_mes "
        "FROM organizacoes o ORDER BY o.nome",
        (mes,),
    )


def assinaturas():
    return banco().todos(
        "SELECT a.*, o.nome AS organizacao, p.nome AS plano FROM assinaturas a "
        "JOIN organizacoes o ON o.id = a.organizacao_id JOIN planos p ON p.id = a.plano_id "
        "ORDER BY a.id DESC"
    )


def receita(desde, ate):
    return banco().um(
        "SELECT COALESCE(SUM(valor_centavos), 0) AS total FROM faturas "
        "WHERE status = 'paga' AND paga_em >= ? AND paga_em < ?",
        (desde, ate),
    )["total"]


def definir_bloqueio(organizacao_id, bloqueada):
    banco().executar(
        "UPDATE organizacoes SET bloqueada = ? WHERE id = ?", (int(bloqueada), organizacao_id)
    )
