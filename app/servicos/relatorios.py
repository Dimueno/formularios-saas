"""Resumo por pergunta e exportação em CSV e Excel."""
import csv
import io
from collections import Counter

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Font

from ..banco import repo_formularios, repo_respostas
from ..idioma import tr
from . import planos, tempo
from .formularios import obter
from .validacao import PREFIXO_OUTRA


def _perguntas(organizacao_id, formulario_id):
    return [p for s in repo_formularios.secoes(organizacao_id, formulario_id)
            for p in s["perguntas"]]


def resumo(organizacao_id, formulario_id):
    formulario = obter(organizacao_id, formulario_id)
    respostas = repo_respostas.listar(organizacao_id, formulario_id)
    blocos = []
    for p in _perguntas(organizacao_id, formulario_id):
        valores = [v for r in respostas for v in r["valores"].get(p["id"], [])]
        respondentes = sum(1 for r in respostas if p["id"] in r["valores"])
        bloco = {"id": p["id"], "titulo": p["titulo"], "tipo": p["tipo"],
                 "respondentes": respondentes}
        if p["tipo"] in ("multipla", "caixas", "lista", "escala"):
            opcoes = ["1", "2", "3", "4", "5"] if p["tipo"] == "escala" else p["config"]["opcoes"]
            outras = [v[len(PREFIXO_OUTRA):] for v in valores if v.startswith(PREFIXO_OUTRA)]
            contagem = Counter("OUTRA" if v.startswith(PREFIXO_OUTRA) else v for v in valores)
            bloco["outras"] = outras[:5]
            # Opções apagadas depois de respondidas continuam aparecendo.
            opcoes = opcoes + [v for v in contagem if v not in opcoes]
            bloco["dados"] = [
                {"rotulo": o, "total": contagem[o],
                 "percentual": round(100 * contagem[o] / respondentes) if respondentes else 0}
                for o in opcoes
            ]
            if p["tipo"] == "escala" and valores:
                bloco["media"] = round(sum(map(int, valores)) / len(valores), 1)
        elif p["tipo"] == "numero":
            numeros = []
            for v in valores:
                try:
                    numeros.append(float(v))
                except ValueError:
                    pass  # pergunta que mudou de tipo
            if numeros:
                bloco["estatisticas"] = {
                    "mínimo": f"{min(numeros):g}", "máximo": f"{max(numeros):g}",
                    "média": f"{sum(numeros) / len(numeros):.2f}",
                }
        else:
            bloco["textos"] = valores[:5]
        blocos.append(bloco)
    return {"formulario": formulario, "total": len(respostas), "blocos": blocos}


def _celula_segura(texto):
    """Impede que uma resposta vire fórmula ao abrir a planilha (CSV injection)."""
    texto = ILLEGAL_CHARACTERS_RE.sub("", texto)
    if texto.startswith(("=", "+", "-", "@", "\t", "\r", "\n")):
        try:
            float(texto)
        except ValueError:
            return "'" + texto
    return texto


def _tabela(organizacao_id, formulario_id):
    obter(organizacao_id, formulario_id)
    perguntas = _perguntas(organizacao_id, formulario_id)
    yield [tr("Enviada em")] + [_celula_segura(p["titulo"]) for p in perguntas]
    for r in reversed(repo_respostas.listar(organizacao_id, formulario_id)):
        yield [tempo.exibir(r["criada_em"])] + [
            _celula_segura("; ".join(r["valores"].get(p["id"], []))) for p in perguntas
        ]


def csv_texto(organizacao_id, formulario_id):
    saida = io.StringIO()
    csv.writer(saida, delimiter=";").writerows(_tabela(organizacao_id, formulario_id))
    return "\ufeff" + saida.getvalue()  # BOM para o Excel reconhecer os acentos


def excel(organizacao, formulario_id):
    obter(organizacao["id"], formulario_id)  # de outra organização é 404, antes do plano
    planos.exigir_recurso(organizacao, "exporta_excel", "Exportação para Excel")
    livro = Workbook()
    aba = livro.active
    aba.title = tr("Respostas")
    for linha in _tabela(organizacao["id"], formulario_id):
        aba.append(linha)
    for celula in aba[1]:
        celula.font = Font(bold=True)
    for coluna in aba.columns:
        aba.column_dimensions[coluna[0].column_letter].width = 28
    aba.freeze_panes = "A2"
    saida = io.BytesIO()
    livro.save(saida)
    return saida.getvalue()
