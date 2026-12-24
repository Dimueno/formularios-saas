"""Equipe, plano/cobrança e conta."""
from flask import Blueprint, current_app, flash, g, redirect, render_template, request, session, url_for

from ..banco import repo_contas, repo_planos
from ..servicos import cobranca, contas, email, planos, senhas
from ..servicos.erros import ErroNegocio, NaoEncontrado
from .formularios import imagem_url
from .seguranca import DONO, exige

bp = Blueprint("organizacao", __name__)


@bp.get("/equipe")
@exige(DONO)
def equipe():
    org_id = g.organizacao["id"]
    return render_template("equipe.html", membros=repo_contas.usuarios(org_id),
                           convites=repo_contas.convites(org_id),
                           link=session.pop("link_convite", None))


@bp.post("/equipe")
@exige(DONO)
def convidar():
    link = contas.convidar(g.organizacao, request.form.get("email", ""),
                           request.form.get("perfil", ""))
    if email.configurado():
        flash("Convite enviado por e-mail.", "ok")
    else:
        session["link_convite"] = link  # sem SMTP, o dono copia o link
        flash("Convite criado. Sem servidor de e-mail: copie o link abaixo.", "ok")
    return redirect(url_for(".equipe"))


@bp.post("/equipe/<int:usuario_id>/perfil")
@exige(DONO)
def perfil(usuario_id):
    contas.alterar_perfil(g.organizacao["id"], usuario_id, request.form.get("perfil", ""),
                          g.usuario["id"])
    flash("Perfil atualizado.", "ok")
    return redirect(url_for(".equipe"))


@bp.post("/equipe/<int:usuario_id>/senha")
@exige(DONO)
def link_de_senha(usuario_id):
    membro = repo_contas.usuario_da_organizacao(g.organizacao["id"], usuario_id)
    if not membro:
        raise NaoEncontrado("Usuário não encontrado.")
    link = senhas.enviar_link(membro)
    if email.configurado():
        flash("Link de nova senha enviado por e-mail.", "ok")
    elif current_app.config["AMBIENTE"] == "desenvolvimento":
        session["link_convite"] = link
        flash("Link de nova senha criado. Sem servidor de e-mail: copie o link abaixo.", "ok")
    else:
        flash("O servidor de e-mail não está configurado.", "erro")
    return redirect(url_for(".equipe"))


@bp.post("/equipe/<int:usuario_id>/remover")
@exige(DONO)
def remover(usuario_id):
    contas.remover_membro(g.organizacao["id"], usuario_id, g.usuario["id"])
    flash("Usuário removido.", "ok")
    return redirect(url_for(".equipe"))


@bp.post("/convites/<int:convite_id>/cancelar")
@exige(DONO)
def cancelar_convite(convite_id):
    repo_contas.remover_convite(g.organizacao["id"], convite_id)
    return redirect(url_for(".equipe"))


@bp.get("/plano")
@exige(DONO)
def plano():
    org = g.organizacao
    return render_template(
        "plano.html",
        situacao=planos.situacao(org),
        uso=planos.uso(org),
        avisos=planos.avisos(org),
        planos=repo_planos.planos(),
        faturas=repo_planos.faturas(org["id"]),
        simulado=cobranca.simulado(),
        pendente=repo_planos.assinatura_pendente(org["id"]),
        formas=cobranca.FORMAS,
    )


@bp.post("/plano/assinar")
@exige(DONO)
def assinar():
    pago = cobranca.assinar(
        g.organizacao, request.form.get("plano_id", type=int),
        request.form.get("ciclo", ""), request.form.get("forma", ""),
    )
    flash("Assinatura registrada." if pago else
          "PIX gerado. O plano é liberado assim que o pagamento for confirmado.", "ok")
    return redirect(url_for(".plano"))


@bp.post("/plano/pix/desistir")
@exige(DONO)
def desistir_pix():
    cobranca.desistir_do_pix(g.organizacao)
    flash("Cobrança PIX cancelada.", "ok")
    return redirect(url_for(".plano"))


@bp.post("/plano/cancelar")
@exige(DONO)
def cancelar():
    cobranca.cancelar(g.organizacao)
    flash("Assinatura cancelada. O plano vale até o fim do período pago.", "ok")
    return redirect(url_for(".plano"))


@bp.post("/plano/simular/<any(pagamento, falha, pix):evento>")
@exige(DONO)
def simular(evento):
    if not cobranca.simulado():
        raise NaoEncontrado("Disponível só no modo de simulação.")
    acao = {"pagamento": cobranca.registrar_pagamento, "falha": cobranca.registrar_falha,
            "pix": cobranca.confirmar_pix}[evento]
    acao(g.organizacao)
    flash("Evento de cobrança simulado.", "ok")
    return redirect(url_for(".plano"))


@bp.get("/conta")
@exige(DONO)
def conta():
    org = g.organizacao
    return render_template("conta.html", plano=planos.plano_em_vigor(org),
                           logo=imagem_url(org["id"], org["logo_imagem_id"]))


@bp.post("/conta/logo")
@exige(DONO)
def logo():
    org = g.organizacao
    nova = None
    if not request.form.get("remover"):
        planos.exigir_recurso(org, "logo_proprio", "Logo da organização")
        arquivo = request.files.get("logo")
        dados = arquivo.read() if arquivo else None
        if not dados:
            raise ErroNegocio("Escolha um arquivo de imagem.")
        nova = contas.salvar_imagem(org["id"], dados)
    repo_contas.definir_logo(org["id"], nova)
    if org["logo_imagem_id"]:
        repo_contas.excluir_imagem(org["id"], org["logo_imagem_id"])
    flash("Logo atualizado.", "ok")
    return redirect(url_for(".conta"))


@bp.post("/conta/excluir")
@exige(DONO)
def excluir():
    contas.excluir_conta(g.organizacao, g.usuario, request.form.get("senha", ""),
                         request.form.get("confirmacao", ""))
    session.clear()
    flash("Conta e todos os dados foram excluídos.", "ok")
    return redirect(url_for("auth.entrar"))
