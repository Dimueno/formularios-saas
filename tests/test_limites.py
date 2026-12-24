"""Limites do plano, teste grátis e cobrança."""
from datetime import timedelta

import pytest

from app.banco import repo_contas, repo_planos
from app.banco.conexao import banco
from app.servicos import cobranca, contas, formularios, planos, tempo
from app.servicos.erros import LimiteDoPlano
from tests.conftest import PESSOAIS, SENHA, Org, contar, responder


def _limitar(app, codigo, **limites):
    with app.app_context():
        plano = repo_planos.plano_por_codigo(codigo)
        repo_planos.atualizar_plano(plano["id"], {**plano, **limites})
        banco().confirmar()


def test_limite_de_formularios(app, org_a):
    with app.app_context():
        for _ in range(3):
            formularios.criar(org_a.dados())
        with pytest.raises(LimiteDoPlano):
            formularios.criar(org_a.dados())
        with pytest.raises(LimiteDoPlano):
            formularios.duplicar(org_a.dados(), 1)


def test_limite_de_respostas_bloqueia_sem_apagar(app, org_a):
    _limitar(app, "gratis", max_respostas_mes=5)
    formulario = org_a.formulario()
    for i in range(5):
        assert responder(app, formulario, [f"r{i}"]).status_code == 302
    with app.app_context():
        textos = [t for _, t in planos.avisos(org_a.dados())]
        assert any("atingido (5/5)" in t for t in textos)
    assert responder(app, formulario, ["sexta"]).status_code == 403
    assert contar(app, "respostas", org_a.id) == 5

    # Apagar respostas não devolve a cota do mês.
    org_a.cliente().post(f"/formularios/{formulario['id']}/respostas/excluir-todas")
    assert responder(app, formulario, ["de novo"]).status_code == 403


def test_contador_nao_passa_do_limite(app, org_a):
    with app.app_context():
        assert [repo_planos.consumir_resposta(org_a.id, "2026-01", 2) for _ in range(4)] == [
            True, True, False, False]


def test_aviso_perto_do_limite(app, org_a):
    _limitar(app, "gratis", max_respostas_mes=5)
    formulario = org_a.formulario()
    for i in range(4):
        responder(app, formulario, [str(i)])
    with app.app_context():
        assert any("perto do limite de respostas" in t for _, t in planos.avisos(org_a.dados()))


def test_periodo_de_teste(app):
    with app.app_context():
        usuario = contas.cadastrar("Nova", "Nina Souza", "nina@nova.test", SENHA, "basico", PESSOAIS)
        org_id = repo_contas.usuario_por_id(usuario)["organizacao_id"]
        atual = planos.situacao(repo_contas.organizacao(org_id))
        assert (atual["plano"]["codigo"], atual["origem"], atual["dias_teste"]) == (
            "basico", "teste", 14)

        for dias, avisa in ((2, True), (10, False)):
            fim = tempo.iso(tempo.agora() + timedelta(days=dias))
            banco().executar("UPDATE organizacoes SET teste_ate = ? WHERE id = ?", (fim, org_id))
            textos = [t for _, t in planos.avisos(repo_contas.organizacao(org_id))]
            assert any("teste grátis termina" in t for t in textos) is avisa

        banco().executar("UPDATE organizacoes SET teste_ate = ? WHERE id = ?",
                         ("2000-01-01T00:00:00", org_id))
        assert planos.plano_em_vigor(repo_contas.organizacao(org_id))["codigo"] == "gratis"


def test_ciclo_da_assinatura(app):
    org = Org(app, "gama", plano="basico")
    with app.app_context():
        codigo = lambda: planos.plano_em_vigor(org.dados())["codigo"]  # noqa: E731
        status = lambda: repo_planos.assinatura_atual(org.id)["status"]  # noqa: E731
        assert (codigo(), status()) == ("basico", "ativa")
        cobranca.registrar_falha(org.dados())
        assert (codigo(), status()) == ("basico", "em_atraso")  # dentro da tolerância
        cobranca.registrar_pagamento(org.dados())
        assert status() == "ativa"
        cobranca.cancelar(org.dados())
        assert (codigo(), status()) == ("basico", "cancelada")  # até o fim do período
        banco().executar("UPDATE assinaturas SET periodo_fim = '2000-01-01T00:00:00'")
        assert codigo() == "gratis"
        assert [f["status"] for f in repo_planos.faturas(org.id)] == ["paga", "paga"]


def test_rebaixar_nao_apaga_formularios(app):
    org = Org(app, "gama", plano="basico")
    with app.app_context():
        for _ in range(5):
            formularios.criar(org.dados())
        cobranca.cancelar(org.dados())
        banco().executar("UPDATE assinaturas SET periodo_fim = '2000-01-01T00:00:00'")
        banco().confirmar()
        with pytest.raises(LimiteDoPlano):
            formularios.criar(org.dados())
    assert contar(app, "formularios", org.id) == 5


def test_recursos_pagos(app, org_a):
    formulario = org_a.formulario()
    navegador = org_a.cliente()
    assert navegador.get(f"/formularios/{formulario['id']}/exportar.xlsx").status_code == 402
    corpo = {"titulo": "t", "versao": 2, "avisar_email": True, "secoes": [{"perguntas": []}]}
    assert navegador.post(f"/formularios/{formulario['id']}/salvar", json=corpo).status_code == 402
    pagina = navegador.http.get(f"/f/{formulario['token']}").get_data(as_text=True)
    assert "Feito com" in pagina

    pago = Org(app, "gama", plano="profissional")
    pagina = pago.cliente().get(f"/f/{pago.formulario()['token']}").get_data(as_text=True)
    assert "Feito com" not in pagina
