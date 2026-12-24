"""Criação, edição, duplicação e abertura de formulários."""
import re
import secrets

from ..banco import repo_contas, repo_formularios
from ..idioma import tr
from . import contas, planos, tempo
from .erros import ErroNegocio, NaoEncontrado
from .texto import caixa_alta
from .validacao import COM_OPCOES, COM_OUTRA, COM_SALTO, TAMANHO_MAXIMO, TIPOS

MAX_SECOES, MAX_PERGUNTAS, MAX_OPCOES = 20, 100, 50


def obter(organizacao_id, formulario_id):
    formulario = repo_formularios.buscar(organizacao_id, formulario_id)
    if not formulario:
        raise NaoEncontrado("Formulário não encontrado.")
    return formulario


def criar(organizacao, titulo=None):
    planos.exigir_vaga_para_formulario(organizacao)
    titulo = caixa_alta(titulo or tr("Formulário sem título"))
    formulario_id = repo_formularios.criar(
        organizacao["id"], secrets.token_urlsafe(12), titulo, tempo.iso(tempo.agora())
    )
    repo_formularios.salvar_estrutura(
        organizacao["id"], formulario_id, [{"titulo": "", "descricao": "", "perguntas": []}]
    )
    return formulario_id


def _texto(valor, maximo):
    return caixa_alta(valor).strip()[:maximo]


def _inteiro_ou_nada(valor):
    try:
        return int(valor)
    except (TypeError, ValueError, OverflowError):
        return None


def _decimal_ou_nada(valor):
    if valor in (None, ""):
        return None
    try:
        n = float(str(valor).replace(",", "."))
    except ValueError:
        raise ErroNegocio("Mínimo e máximo precisam ser números.")
    if n != n or abs(n) == float("inf"):
        raise ErroNegocio("Mínimo e máximo precisam ser números.")
    return n


def _config(tipo, bruta, indice_secao, total_secoes):
    if tipo in COM_OPCOES:
        opcoes = list(dict.fromkeys(
            t for t in (_texto(o, 200) for o in (bruta.get("opcoes") or [])) if t
        ))[:MAX_OPCOES]
        if not opcoes:
            raise ErroNegocio("Perguntas de escolha precisam de pelo menos uma opção.")
        config = {"opcoes": opcoes}
        if tipo in COM_OUTRA and bruta.get("outra"):
            config["outra"] = True
        if tipo in COM_SALTO:
            saltos = {}
            for opcao, alvo in (bruta.get("saltos") or {}).items():
                opcao = _texto(opcao, 200)
                numero = _inteiro_ou_nada(alvo)
                if opcao in opcoes and alvo == "fim":
                    saltos[opcao] = "fim"
                elif opcao in opcoes and numero is not None and indice_secao < numero < total_secoes:
                    saltos[opcao] = numero
            config["saltos"] = saltos
        return config
    if tipo in ("curta", "paragrafo"):
        limite = _inteiro_ou_nada(bruta.get("tamanho_maximo"))
        return {"tamanho_maximo": min(limite, TAMANHO_MAXIMO) if limite and limite > 0 else None}
    if tipo == "numero":
        minimo, maximo = _decimal_ou_nada(bruta.get("minimo")), _decimal_ou_nada(bruta.get("maximo"))
        if minimo is not None and maximo is not None and minimo > maximo:
            raise ErroNegocio("O mínimo não pode ser maior que o máximo.")
        return {"minimo": minimo, "maximo": maximo}
    return {}


def _com_imagem(config, bruta, imagens_validas):
    imagem = _inteiro_ou_nada(bruta.get("imagem"))
    if imagem in imagens_validas:
        config["imagem"] = imagem
    return config


def _estrutura(brutas, imagem_existe):
    """Reconstrói o JSON do editor mantendo só o que é permitido."""
    if not isinstance(brutas, list) or not 1 <= len(brutas) <= MAX_SECOES:
        raise ErroNegocio(tr("O formulário deve ter de 1 a {maximo} seções.", maximo=MAX_SECOES))
    secoes, total = [], 0
    for i, s in enumerate(brutas):
        perguntas = []
        for p in s.get("perguntas") or []:
            tipo = p.get("tipo")
            if tipo not in TIPOS:
                raise ErroNegocio("Tipo de pergunta inválido.")
            titulo = _texto(p.get("titulo"), 300)
            if not titulo:
                raise ErroNegocio("Toda pergunta precisa de um enunciado.")
            perguntas.append({
                "id": _inteiro_ou_nada(p.get("id")),
                "tipo": tipo,
                "titulo": titulo,
                "obrigatoria": int(bool(p.get("obrigatoria"))),
                "config": _com_imagem(
                    _config(tipo, p.get("config") or {}, i, len(brutas)), p.get("config") or {},
                    {n for n in [_inteiro_ou_nada((p.get("config") or {}).get("imagem"))]
                     if n and imagem_existe(n)}),
            })
        total += len(perguntas)
        secoes.append({"titulo": _texto(s.get("titulo"), 200),
                       "descricao": _texto(s.get("descricao"), 1000), "perguntas": perguntas})
    if total > MAX_PERGUNTAS:
        raise ErroNegocio(tr("Use no máximo {maximo} perguntas.", maximo=MAX_PERGUNTAS))
    return secoes


def salvar(organizacao, formulario_id, dados):
    formulario = obter(organizacao["id"], formulario_id)
    if not isinstance(dados, dict):
        raise ErroNegocio("Dados inválidos.")
    titulo = _texto(dados.get("titulo"), 200)
    if not titulo:
        raise ErroNegocio("Dê um título ao formulário.")
    cor = str(dados.get("cor") or "")
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", cor):
        cor = formulario["cor"]
    try:
        encerra_em = tempo.de_campo_local(dados.get("encerra_em"))
    except (ValueError, TypeError, OverflowError):
        raise ErroNegocio("Data de encerramento inválida.")
    avisar = bool(dados.get("avisar_email"))
    if avisar and not formulario["avisar_email"]:
        planos.exigir_recurso(organizacao, "aviso_email", "Aviso por e-mail")
    try:
        secoes = _estrutura(
            dados.get("secoes"),
            lambda i: repo_contas.imagem_da_organizacao(organizacao["id"], i) is not None)
    except (AttributeError, TypeError):
        raise ErroNegocio("Dados inválidos.")
    # Quem perdeu o recurso mantém o que já tinha, mas não acrescenta anexos.
    anteriores = repo_formularios.secoes(organizacao["id"], formulario_id)
    if _contar_anexos(secoes) > _contar_anexos(anteriores):
        planos.exigir_recurso(organizacao, "anexos", "Anexos nas respostas")
    imagens_antes = repo_formularios.imagens_das_perguntas(organizacao["id"], formulario_id)
    gravou = repo_formularios.atualizar(
        organizacao["id"], formulario_id,
        {
            "titulo": titulo,
            "descricao": _texto(dados.get("descricao"), 2000),
            "encerra_em": encerra_em,
            "uma_resposta": int(bool(dados.get("uma_resposta"))),
            "avisar_email": int(avisar),
            "mensagem_final": _texto(dados.get("mensagem_final"), 1000),
            "cor": cor,
        },
        _inteiro_ou_nada(dados.get("versao")),
        tempo.iso(tempo.agora()),
    )
    if not gravou:
        raise ErroNegocio("Este formulário foi alterado em outra janela. Recarregue a página.")
    repo_formularios.salvar_estrutura(organizacao["id"], formulario_id, secoes)
    _apagar_imagens_sem_uso(organizacao["id"], imagens_antes)


def _contar_anexos(secoes):
    return sum(p["tipo"] == "anexo" for s in secoes for p in s["perguntas"])


def _apagar_imagens_sem_uso(organizacao_id, candidatas):
    for imagem_id in candidatas - repo_formularios.imagens_das_perguntas(organizacao_id):
        repo_contas.excluir_imagem(organizacao_id, imagem_id)


def enviar_imagem_de_pergunta(organizacao_id, formulario_id, dados):
    """Guarda a imagem; ela passa a valer quando o formulário for salvo."""
    obter(organizacao_id, formulario_id)
    return contas.salvar_imagem(organizacao_id, dados)


def duplicar(organizacao, formulario_id):
    original = obter(organizacao["id"], formulario_id)
    novo_id = criar(organizacao, tr("Cópia de {titulo}", titulo=original["titulo"])[:200])
    novo = obter(organizacao["id"], novo_id)
    secoes = repo_formularios.secoes(organizacao["id"], formulario_id)
    for s in secoes:
        for p in s["perguntas"]:
            p["id"] = None
            usada = p["config"].pop("imagem", None)  # a cópia ganha a própria imagem
            imagem = usada and repo_contas.imagem_da_organizacao(organizacao["id"], usada)
            if imagem:
                p["config"]["imagem"] = contas.salvar_imagem(organizacao["id"], bytes(imagem["dados"]))
    if _contar_anexos(secoes):
        planos.exigir_recurso(organizacao, "anexos", "Anexos nas respostas")
    dados = {c: original[c] for c in repo_formularios.CAMPOS_EDITAVEIS}
    dados["titulo"] = novo["titulo"]
    dados["encerra_em"] = None
    repo_formularios.atualizar(
        organizacao["id"], novo_id, dados, novo["versao"], tempo.iso(tempo.agora())
    )
    repo_formularios.salvar_estrutura(organizacao["id"], novo_id, secoes)
    if original["imagem_id"]:
        imagem = repo_contas.imagem_da_organizacao(organizacao["id"], original["imagem_id"])
        if imagem:
            copia = contas.salvar_imagem(organizacao["id"], bytes(imagem["dados"]))
            repo_formularios.definir_imagem(organizacao["id"], novo_id, copia)
    return novo_id


def abrir_ou_fechar(organizacao_id, formulario_id, abrir):
    formulario = obter(organizacao_id, formulario_id)
    if abrir:
        secoes = repo_formularios.secoes(organizacao_id, formulario_id)
        if not any(s["perguntas"] for s in secoes):
            raise ErroNegocio("Adicione e salve pelo menos uma pergunta antes de abrir.")
        if formulario["encerra_em"] and formulario["encerra_em"] <= tempo.iso(tempo.agora()):
            raise ErroNegocio("A data de encerramento já passou. Altere-a no editor.")
    repo_formularios.definir_aberto(organizacao_id, formulario_id, abrir)


def trocar_imagem(organizacao_id, formulario_id, dados):
    """`dados` None remove a imagem atual."""
    formulario = obter(organizacao_id, formulario_id)
    nova = contas.salvar_imagem(organizacao_id, dados) if dados else None
    repo_formularios.definir_imagem(organizacao_id, formulario_id, nova)
    if formulario["imagem_id"]:
        repo_contas.excluir_imagem(organizacao_id, formulario["imagem_id"])


def excluir(organizacao_id, formulario_id):
    trocar_imagem(organizacao_id, formulario_id, None)
    imagens = repo_formularios.imagens_das_perguntas(organizacao_id, formulario_id)
    repo_formularios.excluir(organizacao_id, formulario_id)
    _apagar_imagens_sem_uso(organizacao_id, imagens)
