"""Link público: quem responde não tem conta."""
import json

from flask import Blueprint, Response, abort, make_response, redirect, render_template, request, url_for

from ..banco import repo_contas
from ..banco.conexao import banco
from ..servicos import pessoais, planos, respostas
from ..servicos.validacao import OUTRA, PREFIXO_OUTRA

bp = Blueprint("publico", __name__)


def pagina(formulario, organizacao, previa=False, erros=None, aviso=None):
    from .formularios import imagem_url

    plano = planos.plano_em_vigor(organizacao)
    secoes = respostas.secoes_publicas(organizacao, formulario["id"])
    for s in secoes:
        for p in s["perguntas"]:
            p["imagem"] = imagem_url(organizacao["id"], p["config"].get("imagem"))
    return render_template(
        "responder.html",
        formulario=formulario,
        organizacao=organizacao,
        secoes=secoes,
        com_anexo=any(p["tipo"] == "anexo" for s in secoes for p in s["perguntas"]),
        marca=plano["marca_plataforma"],
        logo=imagem_url(organizacao["id"], organizacao["logo_imagem_id"])
        if plano["logo_proprio"] else None,
        imagem=imagem_url(organizacao["id"], formulario["imagem_id"]),
        previa=previa,
        erros=erros or {},
        aviso=aviso,
        enviados=request.form,
        ufs=pessoais.UFS,
    )


CAMPOS_ENDERECO = ("cep", "logradouro", "numero", "complemento", "bairro", "cidade", "uf")


def _valores(pergunta_id):
    """Junta o que o formulário enviou para uma pergunta."""
    nome = f"p_{pergunta_id}"
    arquivo = request.files.get(nome)
    if arquivo and arquivo.filename:
        return [arquivo.filename]
    endereco = {c: request.form.get(f"{nome}_{c}", "").strip() for c in CAMPOS_ENDERECO}
    if any(endereco.values()):
        return [json.dumps(endereco)]
    outra = PREFIXO_OUTRA + request.form.get(f"{nome}_outra", "").strip()
    return [outra if v == OUTRA else v for v in request.form.getlist(nome)]


def _indisponivel(mensagem, status=200):
    return render_template("erro.html", titulo="Formulário indisponível", mensagem=mensagem), status


@bp.route("/f/<token>", methods=["GET", "POST"])
def responder(token):
    formulario, organizacao = respostas.formulario_publico(token)
    motivo = respostas.motivo_indisponivel(formulario, organizacao)
    if motivo:
        return _indisponivel(motivo, 403 if request.method == "POST" else 200)
    cookie = f"r_{token}"
    marcado = bool(formulario["uma_resposta"]) and cookie in request.cookies
    if request.method == "GET":
        if marcado:
            return _indisponivel("Você já respondeu este formulário.")
        return pagina(formulario, organizacao)

    obrigado = redirect(url_for(".obrigado", token=token))
    if request.form.get("website"):
        return obrigado  # campo invisível preenchido: robô. Finge sucesso e descarta.
    try:
        erros = respostas.receber(
            formulario, organizacao,
            _valores,
            respostas.identificar(
                formulario, request.remote_addr, request.headers.get("User-Agent", "")
            ),
            marcado,
            lambda pergunta_id: request.files.get(f"p_{pergunta_id}"),
        )
    except respostas.JaRespondeu as erro:
        return _indisponivel(str(erro), 409)
    except respostas.ErroNegocio as erro:
        banco().desfazer()
        return pagina(formulario, organizacao, aviso=str(erro)), 400
    if erros:
        return pagina(formulario, organizacao, erros=erros,
                      aviso="Revise os campos destacados."), 400
    banco().confirmar()  # primeiro grava, depois envia os e-mails
    respostas.avisar_equipe(formulario, organizacao)
    resposta = make_response(obrigado)
    if formulario["uma_resposta"]:
        resposta.set_cookie(cookie, "1", max_age=365 * 24 * 3600, httponly=True, samesite="Lax")
    return resposta


@bp.get("/f/<token>/obrigado")
def obrigado(token):
    formulario, organizacao = respostas.formulario_publico(token)
    return render_template("obrigado.html", formulario=formulario,
                           marca=planos.plano_em_vigor(organizacao)["marca_plataforma"])


@bp.get("/imagens/<token>")
def imagem(token):
    dados = repo_contas.imagem_por_token(token)
    if not dados:
        abort(404)
    return Response(bytes(dados["dados"]), mimetype=dados["tipo"],
                    headers={"Cache-Control": "public, max-age=3600"})
