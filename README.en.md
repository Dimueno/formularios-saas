[![Português](https://img.shields.io/badge/Ler_em-Português-009C3B?style=flat)](README.md)

# 📝 Perguntaí — multi-tenant online forms (SaaS)

![Home page](docs/img/01-inicio.png)

## Context

A Google Forms / SurveyMonkey style platform for companies, schools and associations. Each organisation signs up, picks a plan, builds forms, shares a link and follows the answers, without seeing anyone else's data. The interface is available in Portuguese and English; the code is in Portuguese.

**Technologies:** Python · Flask · SQLite (PostgreSQL-ready) · responsive HTML/CSS · vanilla JavaScript · pytest

**Current limits:** payment is simulated, and PostgreSQL and SMTP e-mail have not been tested against a real server yet.

## Live demo

There is no online version yet: the system needs a server with Python and a database. To try it, run it on your computer (see **How to use**).

## Test accounts

Local address: http://127.0.0.1:5000 · Password for all accounts: `Demo@1234`

> These are public passwords for demo accounts with fictitious data, created by the sample script. Do not use them in production.

| Login | Role | Organisation |
|---|---|---|
| admin@perguntai.test | platform administrator | — |
| ana@horizonte.test | owner | Escola Horizonte (Professional) |
| bruno@horizonte.test | editor | Escola Horizonte |
| carla@horizonte.test | viewer | Escola Horizonte |
| diego@bairrovivo.test | owner | Associação Bairro Vivo (Free, near the limit) |
| elisa@aurora.test | owner | Café Aurora (Basic trial) |

## How to use

### 1. Install and run

Requires Python 3.10 or newer (developed with 3.12).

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

Open http://127.0.0.1:5000. To reset the sample data: `python scripts/popular_banco.py --zerar`.

### 2. Sign in or create an account

Use one of the test accounts or create an organisation. Sign-up validates CPF (Brazilian tax ID), phone, e-mail, birth date and password, and fills in the address from the postal code.

![Login](docs/img/02-login.png)

![Sign-up](docs/img/03-cadastro.png)

### 3. Check the dashboard

![Dashboard](docs/img/04-painel.png)

### 4. Build a form

Click **Edit**, create sections, add questions with the button for each type and drag to reorder.

![Editor](docs/img/05-editor.png)

![Question types](docs/img/06-tipos-de-pergunta.png)

### 5. Share the link

Copy the public link from the dashboard. Respondents do not need an account.

<img src="docs/img/07-formulario-celular.png" alt="Form on a phone" width="260">

### 6. See the answers

Charts, individual answers, CSV and Excel export.

![Reports](docs/img/08-relatorios.png)

### 7. Plan, profile and administration

![Plan and billing](docs/img/09-plano.png)

![My profile](docs/img/10-perfil.png)

![Platform administration](docs/img/11-admin.png)

There is also a dark mode and an English version:

![Dark mode in English](docs/img/12-painel-escuro-en.png)

## Features

- **Multi-tenant:** each organisation only sees its own data, with tests that prove it.
- **Team:** owner (plan and team), editor (forms) and viewer (answers only) roles, with e-mail invites.
- **Editor:** drag and drop, sections and skip logic, validation, colour and header image.
- **Public link:** no account needed, optional single response per person and closing date.
- **Reports:** bar and pie charts, individual answers, CSV and Excel, e-mail notification.
- **Plans:** limits, free trial, monthly or yearly billing by card or PIX, subscriptions and invoices, with simulated payment and an interface to plug in a provider.
- **Sign-up:** name, CPF, phone, e-mail, birth date and address, with validation and postal code lookup (ViaCEP).
- **Password:** at least 8 characters with a letter, a number and a special character; show button; change in **My profile** and recovery by e-mail link (valid for 1 hour, single use).
- **Question types:** short and long answer, multiple choice and checkboxes (with an "Other" option), dropdown, scale, date, number, validated CPF, e-mail and phone, address filled from the postal code, and file attachment. Each question can have an image.
- **Attachments** (Professional plan): PDF, PNG, JPG, WEBP, Word or Excel, up to 5 MB per file and 10 MB per response. Only users of the organisation can download. There is no total storage limit yet.
- **Writing standard:** typed data is stored in upper case, e-mail in lower case and CPF as 000.000.000-00 (passwords are not changed). To convert an old database: `python scripts/padronizar_dados.py`.
- **Interface:** sidebar, dark mode and English version (content written by organisations is not translated).
- **Administration:** organisations, plans, subscriptions, usage, monthly revenue and account blocking.

## Initial plans

The administrator can change all of this on the **Plans** screen.

| | Free | Basic | Professional |
|---|---|---|---|
| Monthly price | R$ 0 | R$ 29.90 | R$ 79.90 |
| Yearly price (10 months) | — | R$ 299.00 | R$ 799.00 |
| Forms | 3 | 20 | 200 |
| Responses per month | 100 | 1,000 | 10,000 |
| Platform branding in footer | yes | no | no |
| Excel, e-mail notification and own logo | no | yes | yes |
| File attachments | no | no | yes |
| Free trial | — | 14 days | 14 days |

Rules: a warning appears from 80% of a limit and 3 days before the trial ends. Over the limit, new forms or responses are blocked and **nothing is deleted**. Deleting responses does not give the monthly quota back.

## Payment

- **Yearly:** costs 10 monthly fees (2 months free) and lasts 365 days.
- **Card:** approved immediately in the simulator. No card data is asked or stored; with a real provider it is typed on the provider's page.
- **PIX:** creates a fake code and the plan is only released after "Simulate PIX payment". Meanwhile the current plan stays active.
- **Changing plan or cycle:** takes effect immediately, with no pro-rata refund.

## Architecture

```
app/
  rotas/      HTTP: receives, calls the service, returns the page
  servicos/   business rules, no SQL
  banco/      all the SQL
  templates/  static/
  idioma.py  traducoes.py   # the Portuguese text is the translation key
```

Every table with customer data has `organizacao_id`, and dashboard queries filter by it. The exceptions are the public link (found by a random token) and the administrator panel, which reads numbers and account data, never answers.

## Tests

```bash
pytest
```

135 tests cover tenant isolation, permissions, limits and subscriptions, validation, skip logic, closing, export, CSRF and login rate limit.

Without SMTP configured, e-mails (invites, password recovery and notifications) are written to `instance/emails/`. To read them: `python scripts/ver_emails.py`.

## Security and LGPD (Brazilian GDPR)

- Hashed passwords, CSRF on every POST, login rate limit and an invisible anti-bot field.
- CSP and anti-iframe headers; user text always escaped; protection against formulas in CSV/Excel.
- Images checked by file content, 1 MB limit.
- Privacy notice on the public form; deletion of answers and of the account with all data.
- The respondent's IP is not stored with the answer.

## Production

1. In `.env`: `AMBIENTE=producao`, `CHAVE_SECRETA`, `BANCO_URL=postgresql://...`, `URL_BASE`, SMTP and `PROXIES`.
2. `pip install "psycopg[binary]" gunicorn` and `gunicorn "app:criar_app()"` (on Windows: `waitress-serve --call app:criar_app`).
3. `python scripts/criar_admin.py` creates the platform administrator.
4. Publish behind HTTPS.

**Real billing:** create a class that inherits from `MeioPagamento` in `app/servicos/cobranca.py` and connect the provider's webhook to `registrar_pagamento` / `registrar_falha`.

## What is still missing to become a product

- A real payment provider. The simulator has no automatic renewal: 7 days after the period ends, the organisation goes back to the Free plan.
- PIX QR code (today there is only the copy-and-paste code) and pro-rata amounts when changing plans.
- Testing with PostgreSQL and a real SMTP server (the code is ready, but only SQLite was tested).
- E-mail confirmation at sign-up.
- Encryption of personal data, a total storage limit and virus scanning of attachments.
- Database migrations (today tables are created if they do not exist).
- Background e-mail sending and a per-IP submission limit on the public form.
- "One response per person" uses cookie, IP and browser: identical devices on the same network may be confused, and it can be bypassed by switching networks.

## Developer

Developed by **Fernando Cruz**.

### Developer contact
[![WhatsApp](https://img.shields.io/badge/WhatsApp-25D366?style=flat&logo=whatsapp&logoColor=white)](https://wa.me/5531999791000)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-0A66C2?style=flat&logo=linkedin&logoColor=white)](https://linkedin.com/in/nanndocruz)
[![Gmail](https://img.shields.io/badge/Gmail-EA4335?style=flat&logo=gmail&logoColor=white)](mailto:fernandocruzreis@gmail.com)
[![GitHub](https://img.shields.io/badge/GitHub-181717?style=flat&logo=github&logoColor=white)](https://github.com/Dimueno)

---
© 2026 Fernando Cruz · [GitHub](https://github.com/Dimueno)
