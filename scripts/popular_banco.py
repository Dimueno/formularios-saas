"""Cria o banco e o popula com dados de exemplo.

    python scripts/popular_banco.py           # só se o banco estiver vazio
    python scripts/popular_banco.py --zerar   # apaga o banco SQLite local e recria

As senhas abaixo são públicas e servem apenas para testar na sua máquina.
"""
import random
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from flask import current_app  # noqa: E402
from werkzeug.security import generate_password_hash  # noqa: E402

from app import config, criar_app  # noqa: E402
from app.banco import repo_contas, repo_formularios, repo_planos, repo_respostas  # noqa: E402
from app.banco.conexao import banco  # noqa: E402
from app.servicos import admin, cobranca, contas, formularios, tempo  # noqa: E402
from app.servicos.texto import padronizar_banco  # noqa: E402

SENHA = "Demo@1234"
# Dados fictícios. O CPF é um número de exemplo que passa na validação.
ENDERECO = {"cep": "01001000", "logradouro": "Praça da Sé", "numero": "100", "complemento": "",
            "bairro": "Sé", "cidade": "São Paulo", "uf": "SP"}
PESSOAIS = {"cpf": "11144477735", "telefone": "11999990000", "nascimento": "1990-05-20", **ENDERECO}
ADMIN = "admin@perguntai.test"

ORGANIZACOES = (
    # nome, plano, assina?, usuários (e-mail, nome, perfil)
    ("Escola Horizonte", "profissional", True, [
        ("ana@horizonte.test", "Ana Souza", "dono"),
        ("bruno@horizonte.test", "Bruno Lima", "editor"),
        ("carla@horizonte.test", "Carla Dias", "leitor"),
    ]),
    ("Associação Bairro Vivo", "gratis", False, [("diego@bairrovivo.test", "Diego Rocha", "dono")]),
    ("Café Aurora", "basico", False, [("elisa@aurora.test", "Elisa Nunes", "dono")]),
)

PESQUISA = [
    {"titulo": "Sobre você", "descricao": "Leva menos de 2 minutos.", "perguntas": [
        {"tipo": "curta", "titulo": "Qual é o seu nome?", "config": {}},
        {"tipo": "email", "titulo": "Seu e-mail", "config": {}},
        {"tipo": "multipla", "titulo": "Você já participou de um evento nosso?", "obrigatoria": True,
         "config": {"opcoes": ["Sim", "Não"], "saltos": {"Não": 2}}},
    ]},
    {"titulo": "Sua experiência", "descricao": "", "perguntas": [
        {"tipo": "escala", "titulo": "Que nota você dá ao último evento?", "obrigatoria": True, "config": {}},
        {"tipo": "caixas", "titulo": "Do que mais gostou?",
         "config": {"opcoes": ["Organização", "Conteúdo", "Local", "Pessoas"]}},
        {"tipo": "data", "titulo": "Quando foi?", "config": {}},
    ]},
    {"titulo": "Próximos passos", "descricao": "", "perguntas": [
        {"tipo": "lista", "titulo": "Melhor horário para você", "obrigatoria": True,
         "config": {"opcoes": ["Manhã", "Tarde", "Noite"]}},
        {"tipo": "numero", "titulo": "Quantas pessoas iriam com você?",
         "config": {"minimo": 0, "maximo": 10}},
        {"tipo": "paragrafo", "titulo": "Alguma sugestão?", "config": {}},
    ]},
]


def _formulario(organizacao, titulo, cor, quantas):
    org_id = organizacao["id"]
    formulario_id = formularios.criar(organizacao, titulo)
    atual = formularios.obter(org_id, formulario_id)
    formularios.salvar(organizacao, formulario_id, {
        "titulo": titulo,
        "descricao": "Queremos ouvir a sua opinião para melhorar os próximos encontros.",
        "mensagem_final": "Obrigado por participar!",
        "cor": cor,
        "versao": atual["versao"],
        "secoes": PESQUISA,
    })
    formularios.abrir_ou_fechar(org_id, formulario_id, True)
    perguntas = [p for s in repo_formularios.secoes(org_id, formulario_id) for p in s["perguntas"]]
    nomes = ["Marina", "João", "Paula", "Rafael", "Lúcia", "Tiago", "Beatriz", "Caio"]
    for i in range(quantas):
        nome = random.choice(nomes)
        foi = random.random() < 0.7
        valores = [nome, f"pessoa{i}@exemplo.test", "Sim" if foi else "Não"]
        if foi:
            valores += [str(random.choices([1, 2, 3, 4, 5], [1, 2, 4, 8, 9])[0]),
                        random.sample(["Organização", "Conteúdo", "Local", "Pessoas"], 2),
                        f"2026-11-{random.randint(1, 28):02d}"]
        else:
            valores += [None, None, None]
        valores += [random.choice(["Manhã", "Tarde", "Noite", "Noite"]), str(random.randint(0, 4)),
                    random.choice(["", "Mais atividades práticas.", "Começar um pouco mais tarde."])]
        itens = [(p["id"], v) for p, valor in zip(perguntas, valores) if valor
                 for v in (valor if isinstance(valor, list) else [valor])]
        quando = tempo.agora() - timedelta(hours=random.randint(1, 200))
        repo_planos.consumir_resposta(org_id, tempo.mes_atual(), 10**9)
        repo_respostas.criar(org_id, formulario_id, None, tempo.iso(quando), itens)


def popular():
    """Precisa rodar dentro de um contexto da aplicação."""
    random.seed(7)
    # A carga de exemplo não depende de internet para conferir o CEP.
    current_app.config["BUSCA_CEP"] = lambda _cep: {**ENDERECO, "localidade": ENDERECO["cidade"]}
    admin.garantir_planos_padrao()
    if repo_contas.usuario_por_email(ADMIN):
        return False
    repo_contas.criar_usuario(None, "Admin da Plataforma", ADMIN, generate_password_hash(SENHA),
                              "admin", tempo.iso(tempo.agora()))
    for nome, codigo, assina, pessoas in ORGANIZACOES:
        email, nome_dono, _ = pessoas[0]
        dono_id = contas.cadastrar(nome, nome_dono, email, SENHA, codigo, PESSOAIS)
        organizacao = repo_contas.organizacao(repo_contas.usuario_por_id(dono_id)["organizacao_id"])
        for email, nome_pessoa, perfil in pessoas[1:]:
            usuario_id = repo_contas.criar_usuario(
                organizacao["id"], nome_pessoa, email, generate_password_hash(SENHA), perfil,
                tempo.iso(tempo.agora()))
            repo_contas.salvar_dados_pessoais(usuario_id, PESSOAIS)
        if assina:
            cobranca.assinar(organizacao, repo_planos.plano_por_codigo(codigo)["id"])
        if nome == "Escola Horizonte":
            _formulario(organizacao, "Pesquisa de satisfação", "#4f46e5", 48)
            _formulario(organizacao, "Inscrição na feira de ciências", "#0f766e", 12)
        elif nome == "Associação Bairro Vivo":
            _formulario(organizacao, "Mutirão do bairro", "#b45309", 85)  # perto do limite
        else:
            _formulario(organizacao, "O que achou do nosso café?", "#9f1239", 20)
    padronizar_banco()
    banco().confirmar()
    return True


def main():
    if config.carregar()["AMBIENTE"] == "producao":
        sys.exit("Recusado: não criar contas de demonstração em produção.")
    if "--zerar" in sys.argv:
        url = config.carregar()["BANCO_URL"]
        if not url.startswith("sqlite:///"):
            sys.exit("--zerar só apaga bancos SQLite locais.")
        Path(url.removeprefix("sqlite:///")).unlink(missing_ok=True)
    app = criar_app()
    with app.app_context():
        if not popular():
            print("O banco já tem os dados de exemplo. Use --zerar para recriar.")
            return
    print(f"Pronto! Senha de todas as contas: {SENHA}")
    print(f"  {ADMIN} (administrador da plataforma)")
    for nome, _, _, pessoas in ORGANIZACOES:
        for email, _, perfil in pessoas:
            print(f"  {email} ({perfil}, {nome})")


if __name__ == "__main__":
    main()
