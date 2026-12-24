"""Ciclo anual e pagamento por cartão ou PIX."""
import pytest

from app.banco import repo_planos
from app.banco.conexao import banco, criar_tabelas
from app.servicos import cobranca, planos, tempo
from app.servicos.erros import ErroNegocio
from tests.conftest import Org


def _assinar(org, codigo, ciclo, forma):
    return cobranca.assinar(org.dados(), repo_planos.plano_por_codigo(codigo)["id"], ciclo, forma)


def _em_vigor(org):
    return planos.plano_em_vigor(org.dados())["codigo"]


def _dias_restantes(org):
    fim = tempo.ler(repo_planos.assinatura_atual(org.id)["periodo_fim"])
    return (fim - tempo.agora()).days


def test_anual_custa_dez_mensalidades_e_vale_um_ano(app, org_a):
    with app.app_context():
        assert _assinar(org_a, "basico", "anual", "cartao")
        assert repo_planos.faturas(org_a.id)[0]["valor_centavos"] == 29900
        assert _dias_restantes(org_a) >= 364
        cobranca.registrar_falha(org_a.dados())
        assert repo_planos.faturas(org_a.id)[0]["valor_centavos"] == 29900
        cobranca.registrar_pagamento(org_a.dados())
        assert _dias_restantes(org_a) >= 364


def test_pix_so_libera_depois_de_pago(app, org_a):
    with app.app_context():
        assert not _assinar(org_a, "basico", "mensal", "pix")
        assert _em_vigor(org_a) == "gratis"
        assert repo_planos.assinatura_pendente(org_a.id)["codigo_pix"].startswith("PIX-SIMULADO")
        cobranca.confirmar_pix(org_a.dados())
        assert _em_vigor(org_a) == "basico"
        assert repo_planos.faturas(org_a.id)[0]["status"] == "paga"
        with pytest.raises(ErroNegocio):
            cobranca.confirmar_pix(org_a.dados())


def test_pix_pendente_nao_derruba_o_plano_atual(app, org_a):
    with app.app_context():
        _assinar(org_a, "basico", "mensal", "cartao")
        _assinar(org_a, "profissional", "anual", "pix")
        assert _em_vigor(org_a) == "basico"
        cobranca.desistir_do_pix(org_a.dados())
        assert not repo_planos.assinatura_pendente(org_a.id)
        assert _em_vigor(org_a) == "basico" and len(repo_planos.faturas(org_a.id)) == 1

        _assinar(org_a, "basico", "anual", "pix")  # mesmo plano, outro ciclo
        cobranca.confirmar_pix(org_a.dados())
        assert repo_planos.assinatura_atual(org_a.id)["ciclo"] == "anual"


def test_opcao_invalida(app, org_a):
    with app.app_context():
        for ciclo, forma in (("semanal", "pix"), ("anual", "boleto"), ("", "")):
            with pytest.raises(ErroNegocio):
                _assinar(org_a, "basico", ciclo, forma)


def test_tela_de_plano_com_pix(app, org_a):
    navegador = org_a.cliente()
    with app.app_context():
        plano_id = repo_planos.plano_por_codigo("basico")["id"]
    navegador.post("/plano/assinar", {"plano_id": plano_id, "ciclo": "anual", "forma": "pix"})
    pagina = navegador.get("/plano").get_data(as_text=True)
    assert "Aguardando o PIX" in pagina and "R$ 299,00" in pagina
    navegador.post("/plano/simular/pix")
    pagina = navegador.get("/plano").get_data(as_text=True)
    assert "Aguardando o PIX" not in pagina and "Seu plano (anual)" in pagina


def test_banco_antigo_ganha_as_colunas_sem_perder_dados(app):
    org = Org(app, "gama", plano="basico")
    with app.app_context():
        for tabela, coluna in (("assinaturas", "ciclo"), ("assinaturas", "forma"),
                               ("faturas", "codigo_pix")):
            banco().executar(f"ALTER TABLE {tabela} DROP COLUMN {coluna}")
        banco().confirmar()
        criar_tabelas()
        assert repo_planos.assinatura_atual(org.id)["ciclo"] == "mensal"
        assert repo_planos.faturas(org.id)[0]["forma"] == "cartao"
