"""Painel do administrador da plataforma."""
from flask import Blueprint, flash, redirect, render_template, request, url_for

from ..banco import repo_planos
from ..servicos import admin
from .seguranca import exige_admin

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.get("")
@exige_admin
def inicio():
    return render_template("admin.html", **admin.visao_geral())


@bp.post("/organizacoes/<int:organizacao_id>/bloqueio")
@exige_admin
def bloqueio(organizacao_id):
    bloquear = request.form.get("bloquear") == "1"
    admin.bloquear(organizacao_id, bloquear)
    flash("Conta bloqueada." if bloquear else "Conta desbloqueada.", "ok")
    return redirect(url_for(".inicio"))


@bp.get("/planos")
@exige_admin
def planos():
    return render_template("admin_planos.html", planos=repo_planos.planos(somente_ativos=False))


@bp.post("/planos")
@bp.post("/planos/<int:plano_id>")
@exige_admin
def salvar_plano(plano_id=None):
    admin.salvar_plano(request.form, plano_id)
    flash("Plano salvo.", "ok")
    return redirect(url_for(".planos"))
