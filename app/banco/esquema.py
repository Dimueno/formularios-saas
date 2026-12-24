"""Tabelas. Toda tabela com dado de cliente carrega organizacao_id.

Datas são texto ISO em UTC e booleanos são 0/1, para funcionar igual nos dois bancos.
"""

# Colunas criadas depois da primeira versão: são acrescentadas a bancos já existentes.
COLUNAS_NOVAS = (
    ("assinaturas", "ciclo", "TEXT NOT NULL DEFAULT 'mensal'"),
    ("assinaturas", "forma", "TEXT NOT NULL DEFAULT 'cartao'"),
    ("faturas", "codigo_pix", "TEXT"),
    ("planos", "anexos", "INTEGER NOT NULL DEFAULT 0"),
)

ESQUEMA = """
CREATE TABLE IF NOT EXISTS planos (
    id {ID},
    codigo TEXT NOT NULL UNIQUE,
    nome TEXT NOT NULL,
    preco_centavos INTEGER NOT NULL DEFAULT 0,
    max_formularios INTEGER NOT NULL,
    max_respostas_mes INTEGER NOT NULL,
    marca_plataforma INTEGER NOT NULL DEFAULT 1,
    exporta_excel INTEGER NOT NULL DEFAULT 0,
    aviso_email INTEGER NOT NULL DEFAULT 0,
    logo_proprio INTEGER NOT NULL DEFAULT 0,
    dias_teste INTEGER NOT NULL DEFAULT 0,
    ativo INTEGER NOT NULL DEFAULT 1,
    anexos INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS organizacoes (
    id {ID},
    nome TEXT NOT NULL,
    plano_teste_id INTEGER REFERENCES planos(id),
    teste_ate TEXT,
    logo_imagem_id INTEGER,
    bloqueada INTEGER NOT NULL DEFAULT 0,
    criada_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS usuarios (
    id {ID},
    organizacao_id INTEGER REFERENCES organizacoes(id) ON DELETE CASCADE,
    nome TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    senha_hash TEXT NOT NULL,
    perfil TEXT NOT NULL,
    criado_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS dados_pessoais (
    usuario_id INTEGER PRIMARY KEY REFERENCES usuarios(id) ON DELETE CASCADE,
    cpf TEXT NOT NULL,
    telefone TEXT NOT NULL,
    nascimento TEXT NOT NULL,
    cep TEXT NOT NULL,
    logradouro TEXT NOT NULL,
    numero TEXT NOT NULL,
    complemento TEXT NOT NULL DEFAULT '',
    bairro TEXT NOT NULL,
    cidade TEXT NOT NULL,
    uf TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS redefinicoes (
    id {ID},
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    token_hash TEXT NOT NULL UNIQUE,
    expira_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS convites (
    id {ID},
    organizacao_id INTEGER NOT NULL REFERENCES organizacoes(id) ON DELETE CASCADE,
    email TEXT NOT NULL,
    perfil TEXT NOT NULL,
    token_hash TEXT NOT NULL UNIQUE,
    expira_em TEXT NOT NULL,
    criado_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tentativas (
    id {ID},
    chave TEXT NOT NULL,
    quando TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_tentativas ON tentativas(chave, quando);

CREATE TABLE IF NOT EXISTS imagens (
    id {ID},
    organizacao_id INTEGER NOT NULL REFERENCES organizacoes(id) ON DELETE CASCADE,
    token TEXT NOT NULL UNIQUE,
    tipo TEXT NOT NULL,
    dados {BINARIO} NOT NULL
);

CREATE TABLE IF NOT EXISTS formularios (
    id {ID},
    organizacao_id INTEGER NOT NULL REFERENCES organizacoes(id) ON DELETE CASCADE,
    token TEXT NOT NULL UNIQUE,
    titulo TEXT NOT NULL,
    descricao TEXT NOT NULL DEFAULT '',
    aberto INTEGER NOT NULL DEFAULT 0,
    encerra_em TEXT,
    uma_resposta INTEGER NOT NULL DEFAULT 0,
    avisar_email INTEGER NOT NULL DEFAULT 0,
    mensagem_final TEXT NOT NULL DEFAULT '',
    cor TEXT NOT NULL DEFAULT '#4f46e5',
    imagem_id INTEGER,
    versao INTEGER NOT NULL DEFAULT 1,
    criado_em TEXT NOT NULL,
    atualizado_em TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_formularios_org ON formularios(organizacao_id);

CREATE TABLE IF NOT EXISTS secoes (
    id {ID},
    organizacao_id INTEGER NOT NULL REFERENCES organizacoes(id) ON DELETE CASCADE,
    formulario_id INTEGER NOT NULL REFERENCES formularios(id) ON DELETE CASCADE,
    posicao INTEGER NOT NULL,
    titulo TEXT NOT NULL DEFAULT '',
    descricao TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS perguntas (
    id {ID},
    organizacao_id INTEGER NOT NULL REFERENCES organizacoes(id) ON DELETE CASCADE,
    formulario_id INTEGER NOT NULL REFERENCES formularios(id) ON DELETE CASCADE,
    secao_id INTEGER NOT NULL REFERENCES secoes(id) ON DELETE CASCADE,
    posicao INTEGER NOT NULL,
    tipo TEXT NOT NULL,
    titulo TEXT NOT NULL,
    obrigatoria INTEGER NOT NULL DEFAULT 0,
    config TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS respostas (
    id {ID},
    organizacao_id INTEGER NOT NULL REFERENCES organizacoes(id) ON DELETE CASCADE,
    formulario_id INTEGER NOT NULL REFERENCES formularios(id) ON DELETE CASCADE,
    respondente TEXT,
    criada_em TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_respostas ON respostas(organizacao_id, formulario_id);
CREATE UNIQUE INDEX IF NOT EXISTS ux_respondente ON respostas(formulario_id, respondente);

CREATE TABLE IF NOT EXISTS itens_resposta (
    id {ID},
    organizacao_id INTEGER NOT NULL REFERENCES organizacoes(id) ON DELETE CASCADE,
    resposta_id INTEGER NOT NULL REFERENCES respostas(id) ON DELETE CASCADE,
    pergunta_id INTEGER NOT NULL REFERENCES perguntas(id) ON DELETE CASCADE,
    valor TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_itens ON itens_resposta(resposta_id);

CREATE TABLE IF NOT EXISTS anexos (
    id {ID},
    organizacao_id INTEGER NOT NULL REFERENCES organizacoes(id) ON DELETE CASCADE,
    formulario_id INTEGER NOT NULL REFERENCES formularios(id) ON DELETE CASCADE,
    resposta_id INTEGER NOT NULL REFERENCES respostas(id) ON DELETE CASCADE,
    pergunta_id INTEGER NOT NULL REFERENCES perguntas(id) ON DELETE CASCADE,
    nome TEXT NOT NULL,
    tipo TEXT NOT NULL,
    dados {BINARIO} NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_anexos ON anexos(organizacao_id, formulario_id);

CREATE TABLE IF NOT EXISTS uso_mensal (
    organizacao_id INTEGER NOT NULL REFERENCES organizacoes(id) ON DELETE CASCADE,
    mes TEXT NOT NULL,
    respostas INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (organizacao_id, mes)
);

CREATE TABLE IF NOT EXISTS assinaturas (
    id {ID},
    organizacao_id INTEGER NOT NULL REFERENCES organizacoes(id) ON DELETE CASCADE,
    plano_id INTEGER NOT NULL REFERENCES planos(id),
    status TEXT NOT NULL,
    id_externo TEXT NOT NULL,
    ciclo TEXT NOT NULL DEFAULT 'mensal',
    forma TEXT NOT NULL DEFAULT 'cartao',
    periodo_fim TEXT NOT NULL,
    criada_em TEXT NOT NULL,
    cancelada_em TEXT
);

CREATE TABLE IF NOT EXISTS faturas (
    id {ID},
    organizacao_id INTEGER NOT NULL REFERENCES organizacoes(id) ON DELETE CASCADE,
    assinatura_id INTEGER NOT NULL REFERENCES assinaturas(id) ON DELETE CASCADE,
    valor_centavos INTEGER NOT NULL,
    status TEXT NOT NULL,
    criada_em TEXT NOT NULL,
    paga_em TEXT,
    codigo_pix TEXT
)
"""
