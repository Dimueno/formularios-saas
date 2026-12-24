import pytest

from app.servicos.validacao import validar, validar_formulario
from tests.conftest import contar, responder


def pergunta(tipo, obrigatoria=0, **config):
    return {"id": 1, "tipo": tipo, "obrigatoria": obrigatoria, "config": config}


@pytest.mark.parametrize("p,valor,ok", [
    (pergunta("email"), "a@b.com", True),
    (pergunta("email"), "a@b", False),
    (pergunta("numero", minimo=0, maximo=10), "10", True),
    (pergunta("numero", minimo=0, maximo=10), "11", False),
    (pergunta("numero", minimo=0, maximo=10), "-1", False),
    (pergunta("numero", minimo=None, maximo=None), "nan", False),
    (pergunta("numero", minimo=None, maximo=None), "2,5", True),
    (pergunta("curta", tamanho_maximo=5), "12345", True),
    (pergunta("curta", tamanho_maximo=5), "123456", False),
    (pergunta("paragrafo", tamanho_maximo=None), "x" * 2001, False),
    (pergunta("escala"), "6", False),
    (pergunta("data"), "2026-02-30", False),
    (pergunta("lista", opcoes=["a"]), "b", False),
    (pergunta("caixas", opcoes=["a", "b"]), "a", True),
])
def test_validacao_por_tipo(p, valor, ok):
    assert (validar(p, [valor])[1] is None) is ok


def test_obrigatoria():
    assert validar(pergunta("curta", 1), ["   "])[1]
    assert validar(pergunta("curta", 0), [""]) == ([], None)


SECOES = [
    {"perguntas": [{"id": 1, "tipo": "multipla", "obrigatoria": 1,
                    "config": {"opcoes": ["Sim", "Não"], "saltos": {"Não": 2}}}]},
    {"perguntas": [{"id": 2, "tipo": "curta", "obrigatoria": 1, "config": {}}]},
    {"perguntas": [{"id": 3, "tipo": "curta", "obrigatoria": 0, "config": {}}]},
]


def test_salto_ignora_secao_pulada():
    enviado = {1: ["Não"], 2: ["forjado"], 3: ["FIM"]}
    itens, erros = validar_formulario(SECOES, lambda i: enviado.get(i, []))
    assert not erros and itens == [(1, "Não"), (3, "FIM")]


def test_sem_salto_exige_a_secao_do_meio():
    _, erros = validar_formulario(SECOES, lambda i: {1: ["Sim"]}.get(i, []))
    assert list(erros) == [2]


def test_formulario_publico_recusa_invalido(app, org_a):
    formulario = org_a.formulario([
        {"tipo": "email", "titulo": "E-mail", "obrigatoria": True, "config": {}}])
    for valor in ("", "errado"):
        assert responder(app, formulario, [valor]).status_code == 400
    assert contar(app, "respostas", org_a.id) == 0
    assert contar(app, "uso_mensal", org_a.id) == 0
