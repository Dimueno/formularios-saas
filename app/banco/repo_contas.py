"""Organizações, usuários, convites, imagens e tentativas de acesso."""
from .conexao import banco


# --- organizações ---------------------------------------------------------
def criar_organizacao(nome, plano_teste_id, teste_ate, criada_em):
    return banco().inserir(
        "INSERT INTO organizacoes (nome, plano_teste_id, teste_ate, criada_em) VALUES (?,?,?,?)",
        (nome, plano_teste_id, teste_ate, criada_em),
    )


def organizacao(organizacao_id):
    return banco().um("SELECT * FROM organizacoes WHERE id = ?", (organizacao_id,))


def definir_logo(organizacao_id, imagem_id):
    banco().executar(
        "UPDATE organizacoes SET logo_imagem_id = ? WHERE id = ?", (imagem_id, organizacao_id)
    )


def excluir_organizacao(organizacao_id):
    # As chaves estrangeiras com ON DELETE CASCADE apagam todo o resto.
    banco().executar("DELETE FROM organizacoes WHERE id = ?", (organizacao_id,))


# --- usuários -------------------------------------------------------------
def criar_usuario(organizacao_id, nome, email, senha_hash, perfil, criado_em):
    return banco().inserir(
        "INSERT INTO usuarios (organizacao_id, nome, email, senha_hash, perfil, criado_em) "
        "VALUES (?,?,?,?,?,?)",
        (organizacao_id, nome, email, senha_hash, perfil, criado_em),
    )


def usuario_por_email(email):
    return banco().um("SELECT * FROM usuarios WHERE email = ?", (email,))


def usuario_por_id(usuario_id):
    return banco().um("SELECT * FROM usuarios WHERE id = ?", (usuario_id,))


def usuario_da_organizacao(organizacao_id, usuario_id):
    return banco().um(
        "SELECT * FROM usuarios WHERE organizacao_id = ? AND id = ?", (organizacao_id, usuario_id)
    )


def usuarios(organizacao_id):
    return banco().todos(
        "SELECT id, nome, email, perfil FROM usuarios WHERE organizacao_id = ? ORDER BY nome",
        (organizacao_id,),
    )


def alterar_perfil(organizacao_id, usuario_id, perfil):
    banco().executar(
        "UPDATE usuarios SET perfil = ? WHERE organizacao_id = ? AND id = ?",
        (perfil, organizacao_id, usuario_id),
    )


def remover_usuario(organizacao_id, usuario_id):
    banco().executar(
        "DELETE FROM usuarios WHERE organizacao_id = ? AND id = ?", (organizacao_id, usuario_id)
    )


# --- convites -------------------------------------------------------------
def criar_convite(organizacao_id, email, perfil, token_hash, expira_em, criado_em):
    banco().executar(
        "DELETE FROM convites WHERE organizacao_id = ? AND email = ?", (organizacao_id, email)
    )
    banco().executar(
        "INSERT INTO convites (organizacao_id, email, perfil, token_hash, expira_em, criado_em) "
        "VALUES (?,?,?,?,?,?)",
        (organizacao_id, email, perfil, token_hash, expira_em, criado_em),
    )


def convite_por_token(token_hash):
    return banco().um(
        "SELECT c.*, o.nome AS organizacao_nome FROM convites c "
        "JOIN organizacoes o ON o.id = c.organizacao_id WHERE c.token_hash = ?",
        (token_hash,),
    )


def convites(organizacao_id):
    return banco().todos(
        "SELECT * FROM convites WHERE organizacao_id = ? ORDER BY criado_em DESC", (organizacao_id,)
    )


def remover_convite(organizacao_id, convite_id):
    banco().executar(
        "DELETE FROM convites WHERE organizacao_id = ? AND id = ?", (organizacao_id, convite_id)
    )


# --- imagens --------------------------------------------------------------
def criar_imagem(organizacao_id, token, tipo, dados):
    return banco().inserir(
        "INSERT INTO imagens (organizacao_id, token, tipo, dados) VALUES (?,?,?,?)",
        (organizacao_id, token, tipo, dados),
    )


def imagem_por_token(token):
    return banco().um("SELECT tipo, dados FROM imagens WHERE token = ?", (token,))


def imagem_da_organizacao(organizacao_id, imagem_id):
    return banco().um(
        "SELECT * FROM imagens WHERE organizacao_id = ? AND id = ?", (organizacao_id, imagem_id)
    )


def excluir_imagem(organizacao_id, imagem_id):
    banco().executar(
        "DELETE FROM imagens WHERE organizacao_id = ? AND id = ?", (organizacao_id, imagem_id)
    )


# --- limite de tentativas -------------------------------------------------
def contar_tentativas(chave, desde):
    return banco().um(
        "SELECT COUNT(*) AS n FROM tentativas WHERE chave = ? AND quando >= ?", (chave, desde)
    )["n"]


def registrar_tentativa(chave, quando, descartar_antes_de):
    banco().executar("DELETE FROM tentativas WHERE quando < ?", (descartar_antes_de,))
    banco().executar("INSERT INTO tentativas (chave, quando) VALUES (?,?)", (chave, quando))


def limpar_tentativas(chave):
    banco().executar("DELETE FROM tentativas WHERE chave = ?", (chave,))


# --- dados pessoais (cada pessoa só acessa os próprios) --------------------
def dados_pessoais(usuario_id):
    return banco().um("SELECT * FROM dados_pessoais WHERE usuario_id = ?", (usuario_id,))


def salvar_dados_pessoais(usuario_id, dados):
    campos = list(dados)
    banco().executar("DELETE FROM dados_pessoais WHERE usuario_id = ?", (usuario_id,))
    banco().executar(
        f"INSERT INTO dados_pessoais (usuario_id, {', '.join(campos)}) "
        f"VALUES (?, {', '.join('?' * len(campos))})",
        [usuario_id] + [dados[c] for c in campos],
    )


def alterar_nome(usuario_id, nome):
    banco().executar("UPDATE usuarios SET nome = ? WHERE id = ?", (nome, usuario_id))


# --- senha ----------------------------------------------------------------
def alterar_senha(usuario_id, senha_hash):
    banco().executar("UPDATE usuarios SET senha_hash = ? WHERE id = ?", (senha_hash, usuario_id))


def criar_redefinicao(usuario_id, token_hash, expira_em):
    banco().executar(
        "INSERT INTO redefinicoes (usuario_id, token_hash, expira_em) VALUES (?,?,?)",
        (usuario_id, token_hash, expira_em),
    )


def apagar_redefinicoes(usuario_id):
    banco().executar("DELETE FROM redefinicoes WHERE usuario_id = ?", (usuario_id,))


def usuario_por_redefinicao(token_hash, agora):
    return banco().um(
        "SELECT u.* FROM redefinicoes r JOIN usuarios u ON u.id = r.usuario_id "
        "WHERE r.token_hash = ? AND r.expira_em >= ?",
        (token_hash, agora),
    )


def limpar_tentativas_de_login(email):
    banco().executar(
        "DELETE FROM tentativas WHERE chave LIKE ?", (f"login:%:{email}",)
    )
