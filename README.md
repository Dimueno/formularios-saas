[![English](https://img.shields.io/badge/Read_in-English-009C3B?style=flat)](README.en.md)

# 📝 Perguntaí — formulários online em modelo SaaS

![Página inicial](docs/img/01-inicio.png)

## Contexto

Plataforma de formulários no estilo do Google Forms e do SurveyMonkey, para empresas, escolas e associações. Cada organização cria a sua conta, escolhe um plano, monta formulários, compartilha um link e acompanha as respostas, sem enxergar os dados das outras.

**Tecnologias:** Python · Flask · SQLite (preparado para PostgreSQL) · HTML/CSS responsivo · JavaScript puro · pytest

**Limites atuais:** o pagamento é simulado, e PostgreSQL e envio de e-mail por SMTP ainda não foram testados com servidor real.

## Teste online

Ainda não há versão online: o sistema precisa de um servidor com Python e banco de dados. Para testar, rode no seu computador (veja **Como usar**).

## Acessos para teste

Endereço local: http://127.0.0.1:5000 · Senha de todas as contas: `Demo@1234`

> São senhas públicas, de contas de demonstração com dados fictícios, criadas pelo script de exemplo. Não use em produção.

| Login | Perfil | Organização |
|---|---|---|
| admin@perguntai.test | administrador da plataforma | — |
| ana@horizonte.test | dono | Escola Horizonte (Profissional) |
| bruno@horizonte.test | editor | Escola Horizonte |
| carla@horizonte.test | leitor | Escola Horizonte |
| diego@bairrovivo.test | dono | Associação Bairro Vivo (Grátis, perto do limite) |
| elisa@aurora.test | dono | Café Aurora (teste do Básico) |

## Como usar

### 1. Instalar e rodar

Requer Python 3.10 ou mais novo (desenvolvido com 3.12).

```bash
git clone https://github.com/Dimueno/formularios-saas.git
cd formularios-saas
python -m venv .venv
.venv\Scripts\activate          # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env          # Linux/macOS: cp
python scripts/popular_banco.py
python run.py
```

Abra http://127.0.0.1:5000. Para recomeçar os dados de exemplo: `python scripts/popular_banco.py --zerar`.

### 2. Entrar ou criar a conta

Entre com uma das contas de teste ou crie uma organização. O cadastro valida CPF, telefone, e-mail, data de nascimento e senha, e preenche o endereço pelo CEP.

![Login](docs/img/02-login.png)

![Cadastro](docs/img/03-cadastro.png)

### 3. Acompanhar o painel

![Painel](docs/img/04-painel.png)

### 4. Montar o formulário

Em **Editar**, crie seções, acrescente perguntas pelos botões de cada tipo e arraste para reordenar.

![Editor](docs/img/05-editor.png)

![Tipos de pergunta](docs/img/06-tipos-de-pergunta.png)

### 5. Compartilhar o link

Copie o link público do painel. Quem responde não precisa de conta.

<img src="docs/img/07-formulario-celular.png" alt="Formulário no celular" width="260">

### 6. Ver as respostas

Gráficos, respostas individuais e exportação para CSV e Excel.

![Relatórios](docs/img/08-relatorios.png)

### 7. Plano, perfil e administração

![Plano e cobrança](docs/img/09-plano.png)

![Meu perfil](docs/img/10-perfil.png)

![Administração da plataforma](docs/img/11-admin.png)

Há também modo escuro e versão em inglês:

![Modo escuro em inglês](docs/img/12-painel-escuro-en.png)

## O que faz

- **Multi-cliente:** cada organização só enxerga os próprios dados, com testes que provam isso.
- **Equipe:** perfis de dono (plano e equipe), editor (formulários) e leitor (só respostas), com convite por e-mail.
- **Editor:** arrastar e soltar, seções e salto conforme a resposta, validações, cor e imagem de topo.
- **Link público:** sem conta, com uma resposta por pessoa e data de encerramento opcionais.
- **Relatórios:** gráficos de barras e pizza, respostas individuais, CSV e Excel, aviso por e-mail.
- **Planos:** limites, teste grátis, cobrança mensal ou anual por cartão ou PIX, assinaturas e faturas, com pagamento simulado e interface para integrar um provedor.
- **Cadastro:** nome, CPF, telefone, e-mail, nascimento e endereço, com validação e preenchimento pelo CEP (ViaCEP).
- **Senha:** mínimo de 8 caracteres com letra, número e caractere especial; botão para mostrar; troca em **Meu perfil** e recuperação por link de e-mail (vale 1 hora, uso único).
- **Tipos de pergunta:** resposta curta e longa, múltipla escolha e caixas de seleção (com opção "Outra"), lista, escala, data, número, CPF, e-mail e telefone validados, endereço preenchido pelo CEP e anexo. Cada pergunta pode ter uma imagem.
- **Anexos** (plano Profissional): PDF, PNG, JPG, WEBP, Word ou Excel, até 5 MB por arquivo e 10 MB por resposta. Só usuários da organização baixam. Ainda não há limite total de armazenamento.
- **Padrão de escrita:** os dados digitados são gravados em caixa alta, o e-mail em minúsculas e o CPF como 000.000.000-00 (senhas não são alteradas). Para converter um banco antigo: `python scripts/padronizar_dados.py`.
- **Interface:** menu lateral, modo escuro e versão em inglês (o conteúdo criado pelas organizações não é traduzido).
- **Administração:** organizações, planos, assinaturas, uso, receita do mês e bloqueio de conta.

## Planos iniciais

O administrador pode alterar tudo isto na tela **Planos**.

| | Grátis | Básico | Profissional |
|---|---|---|---|
| Preço mensal | R$ 0 | R$ 29,90 | R$ 79,90 |
| Preço anual (10 mensalidades) | — | R$ 299,00 | R$ 799,00 |
| Formulários | 3 | 20 | 200 |
| Respostas por mês | 100 | 1.000 | 10.000 |
| Marca da plataforma no rodapé | sim | não | não |
| Excel, aviso por e-mail e logo próprio | não | sim | sim |
| Anexos nas respostas | não | não | sim |
| Teste grátis | — | 14 dias | 14 dias |

Regras: há aviso a partir de 80% do limite e 3 dias antes do fim do teste. Passando do limite, novos formulários ou respostas são bloqueados e **nada é apagado**. Apagar respostas não devolve a cota do mês.

## Pagamento

- **Anual:** custa 10 mensalidades (2 meses grátis) e vale 365 dias.
- **Cartão:** no simulador é aprovado na hora. Nenhum dado de cartão é pedido nem guardado; na integração real ele é digitado na página do provedor.
- **PIX:** gera um código fictício e o plano só é liberado depois de "Simular pagamento do PIX". Enquanto isso, o plano atual continua valendo.
- **Troca de plano ou ciclo:** vale na hora e não há devolução proporcional do período já pago.

## Arquitetura

```
app/
  rotas/      HTTP: recebe, chama o serviço, devolve a página
  servicos/   regras de negócio, sem SQL
  banco/      todo o SQL
  templates/  static/
  idioma.py  traducoes.py   # o texto em português é a chave da tradução
```

Toda tabela com dado de cliente tem `organizacao_id`, e as consultas do painel filtram por ele. As exceções são o link público (localizado por um token aleatório) e o painel do administrador, que lê números e cadastro, nunca respostas.

## Testes

```bash
pytest
```

São 135 testes.

Cobrem isolamento entre clientes, permissões, limites e assinaturas, validação, saltos, encerramento, exportação, CSRF e limite de login.

Sem SMTP configurado, os e-mails (convite, recuperação de senha e avisos) são gravados em `instance/emails/`. Para ler: `python scripts/ver_emails.py`.

## Segurança e LGPD

- Senhas com hash, CSRF em todo POST, limite de tentativas de login e campo invisível anti-robô.
- Cabeçalhos CSP e anti-iframe; texto do usuário sempre escapado; proteção contra fórmula em CSV/Excel.
- Imagens conferidas pelo conteúdo do arquivo, com limite de 1 MB.
- Aviso de privacidade no formulário público, exclusão de respostas e da conta com todos os dados.
- O IP de quem responde não é gravado junto da resposta.

## Produção

1. No `.env`: `AMBIENTE=producao`, `CHAVE_SECRETA`, `BANCO_URL=postgresql://...`, `URL_BASE`, SMTP e `PROXIES`.
2. `pip install "psycopg[binary]" gunicorn` e `gunicorn "app:criar_app()"` (no Windows: `waitress-serve --call app:criar_app`).
3. `python scripts/criar_admin.py` cria o administrador da plataforma.
4. Publique atrás de HTTPS.

**Cobrança real:** crie uma classe que herde de `MeioPagamento` em `app/servicos/cobranca.py` e ligue o webhook do provedor a `registrar_pagamento` / `registrar_falha`.

## O que ainda falta para virar produto

- Integrar um meio de pagamento real. No simulador não há renovação automática: 7 dias depois do fim do período (mensal ou anual), a organização volta ao plano Grátis.
- QR Code do PIX (hoje só há o "copia e cola") e valor proporcional na troca de plano.
- Testar com PostgreSQL e com um servidor SMTP real (o código está preparado, mas só o SQLite foi testado).
- Confirmação de e-mail no cadastro.
- Criptografia dos dados pessoais, limite total de armazenamento e verificação de vírus nos anexos.
- Migrações de banco (hoje as tabelas são criadas se não existirem).
- Envio de e-mail em segundo plano e limite de envios por IP no formulário público.
- "Uma resposta por pessoa" usa cookie, IP e navegador: aparelhos iguais na mesma rede podem ser confundidos, e dá para contornar trocando de rede.

## Desenvolvedor

Projeto desenvolvido por **Fernando Cruz**.

### Contato do desenvolvedor
[![WhatsApp](https://img.shields.io/badge/WhatsApp-25D366?style=flat&logo=whatsapp&logoColor=white)](https://wa.me/5531999791000)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-0A66C2?style=flat&logo=linkedin&logoColor=white)](https://linkedin.com/in/nanndocruz)
[![Gmail](https://img.shields.io/badge/Gmail-EA4335?style=flat&logo=gmail&logoColor=white)](mailto:fernandocruzreis@gmail.com)
[![GitHub](https://img.shields.io/badge/GitHub-181717?style=flat&logo=github&logoColor=white)](https://github.com/Dimueno)

---
© 2026 Fernando Cruz · [GitHub](https://github.com/Dimueno)
