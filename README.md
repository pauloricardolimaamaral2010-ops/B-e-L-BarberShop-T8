# B&L Barbershop — Site Público + Agenda Online + Painel Administrativo

Site público premium da barbearia **B&L Barbershop** (Araguaína - TO) com
**painel de agendamento do cliente** e **painel administrativo protegido**,
sobre um banco de dados real e persistente.

Stack: **Python 3 + Flask**, **SQLite** local ou **PostgreSQL** (Render),
templates **Jinja**, CSS/JS sem dependências. Identidade visual, dados,
barbeiros, serviços, preços e fotografias preservados do site antigo
(ClickBarber, `https://clickbarber.com.br/bl-barbershop`).

## Rodar localmente

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
python -m pip install -r requirements.txt

python baixar_imagens.py   # baixa fotos/imagens do site antigo para static/img/
python seed.py             # carrega empresa, barbeiros e serviços (dados reais do site antigo)
python app.py              # http://localhost:5000
```

- Página pública: `http://localhost:5000/`
- Agendar horário: `http://localhost:5000/agenda-publica`
- Painel administrativo: `http://localhost:5000/painel` (login em `/painel/login`)
- Confirmação: `/confirmacao/{id}`
- Saúde: `http://localhost:5000/healthz`

Windows: `iniciar.bat`.

## Banco de dados

- **SQLite (padrão):** `instance/bl-barbershop.db`. Persistente entre
  reinicializações; nada é perdido quando o servidor reinicia.
- **PostgreSQL:** defina `DATABASE_URL`. Requer `psycopg2-binary`.

Esquema (criado automaticamente): `clientes`, `agendamentos`, `servicos`,
`barbeiros`, `barbeiros_servicos`, `config`, `avaliacoes`, `notificacoes`.

## Painel de agendamento do cliente

Qualquer cliente agenda sem login:

1. Escolhe o **serviço** (catálogo com preço e duração).
2. Escolhe o **barbeiro** (barbeiros que realizam o serviço).
3. Escolhe a **data**.
4. Visualiza os **horários disponíveis** (`GET /api/cliente/horarios`).
5. Escolhe o **horário**.
6. Informa **nome, telefone** (e WhatsApp/e-mail opcionais) e **observação**.
7. **Confirma** e recebe **confirmação** (página `/confirmacao/{id}` + notificação
   ao administrador + e-mail/WhatsApp quando configurados).

Regras (garantidas no servidor, não só no visual):

- **Não permite dois clientes no mesmo horário com o mesmo barbeiro.**
- Mostra só horários **realmente disponíveis**.
- **Respeita os horários de funcionamento**, **dias ativos**, **pausas**,
  **feriados** e **datas bloqueadas**.
- **Considera a duração de cada serviço.**
- **Bloqueia horários já ocupados.**
- Mínimo de **15 minutos de antecedência** (configurável).
- **Cancelamento** conforme regras (`horario_cancelamento_antes_minutos`):
  `POST /api/agendar/{id}/cancelar`.
- **Confirmação clara** após o agendamento.
- **Responsivo** para celular, tablet e desktop.

API do cliente: `GET /api/publico/servicos`, `GET /api/publico/barbeiros`,
`GET /api/cliente/horarios`, `POST /api/agendar`, `POST /api/agendar/{id}/cancelar`.

## Painel Administrativo (protegido)

Login em `/painel/login`. Rotas `/painel/*` e `/api/admin/*` exigem sessão.
**Senha do painel: `Bruno`** (definida por `ADMIN_SENHA`; também `render.yaml`).
Senha **não fica no código**; armazenada como **hash seguro**; se `ADMIN_SENHA`
não estiver definida, uma senha aleatória é gerada. Veja "Segurança".

- **Dashboard:** agendamentos do dia, próximos atendimentos, pendentes,
  confirmados, cancelados, clientes, faturamento estimado, gráficos (SVG) e
  estatísticas.
- **Agendamentos:** cliente que agenda entra **confirmado automaticamente** (você não
precisa clicar em aceitar); ver todos (nome/telefone do cliente, serviço, barbeiro,
  data, horário, status); **confirmar**, **recusar**, **cancelar**, **marcar
  como concluído**; filtrar por **data**, **barbeiro** e **status**; criar;
  excluir. `POST /api/admin/agendamentos/{id}/status` com
  `{"status": "confirmar"|"recusar"|"cancelar"|"concluir"}`.
- **Serviços:** adicionar, editar, excluir, alterar preço, definir duração,
  **adicionar fotografias** (upload). `GET/POST/PUT/DELETE /api/admin/servicos`.
- **Barbeiros:** cadastrar, editar, **foto**, horário de trabalho (entrada/
  saída), **serviços realizados**, ativar/desativar, e **disponibilidade por
  barbeiro e por dia** — se ele vai poder cortar em algum horário ou não:
  `Disponibilidade` no painel (`GET/POST /api/admin/barbeiros/{id}/disponibilidade`,
  `POST/DELETE .../disponibilidade/data`): semanal (0=Seg..6=Dom) + datas
  específicas (têm prioridade); `ativo=0` = indisponível; horário opcional.
  `GET/POST/PUT/DELETE /api/admin/barbeiros`.
- **Clientes:** consultar, pesquisar, telefone/e-mail, **histórico de
  agendamentos**. `GET /api/admin/clientes`, `/api/admin/clientes/{id}`.
- **Horários (Configurações):** dias de funcionamento, horário de abertura e
  fechamento, **bloquear datas**, **pausas e intervalos**, **feriados** e
  **folgas**, mínimo de antecedência, limite futuros, janela de cancelamento.
  `GET/POST /api/admin/config`.
- **Notificações:** sino com contagem de não lidas; notificação para o admin
  quando um novo agendamento é realizado; marcar como lida / ler todas.
  `GET /api/admin/notificacoes`.
- **Responsivo** para celular.

## Notificações

- **Agendamento do cliente não precisa de "aceitar":** quando um cliente agenda,
  ele já entra como **confirmado** automaticamente (e você recebe a notificação).
- **Notificação para o administrador** quando um novo agendamento é realizado e
  quando um agendamento é cancelado: sempre no painel (sino + `/painel/notificacoes`).
- **E-mail ao admin** se `ADMIN_EMAIL` + SMTP estiverem configurados.
- **WhatsApp ao admin** se `ADMIN_WHATSAPP` + Twilio estiverem configurados.
- **E-mail (SMTP real, só se configurado):** `MAIL_SMTP_HOST`, `MAIL_SMTP_PORT`,
  `MAIL_SMTP_USER`, `MAIL_SMTP_PASSWORD`, `MAIL_FROM`. Cliente recebe confirmação
  quando tiver e-mail. Se não configurado, nada é enviado (**não há integração
  simulada**).
- **WhatsApp (Twilio real, só se configurado):** `TWILIO_ACCOUNT_SID`,
  `TWILIO_AUTH_TOKEN`, `TWILIO_WHATSAPP_FROM`. Se não configurado, nada é
  enviado.

## Segurança

- Login administrativo protegido (`ADMIN_SENHA`).
- **Senhas armazenadas com hash seguro** (Werkzeug `generate_password_hash`;
  usado para senhas criadas no app; a senha do admin vem de variável de
  ambiente — **nunca hardcoded em produção**).
- Proteção das rotas administrativas (`/painel/*`, `/api/admin/*`).
- Validação de formulários no servidor.
- **Proteção contra agendamentos duplicados** (revalidação do horário antes de
  inserir; um cliente não pode marcar 2x o mesmo horário com o mesmo barbeiro).
- Cookies `HttpOnly`, `SameSite=Lax`, sessão protegida por `SECRET_KEY`.
- **Variáveis de ambiente** para segredos (`SECRET_KEY`, `ADMIN_SENHA`,
  `DATABASE_URL`, SMTP/Twilio). `instance/` (banco + chave gerada) não vai
  para o repositório.

## Variáveis de ambiente

| Variável | Obrigatória | Padrão | Descrição |
|---|---|---|---|
| `PORT` | Render define | `5000` | Porta HTTP |
| `SECRET_KEY` | **produção** | gerada em `instance/secret_key` | Sessão/assinatura |
| `ADMIN_SENHA` | **produção** | `Bruno` (veja abaixo) | Senha do painel — **senha atual: `Bruno`**; armazenada com **hash seguro**; env = fixa — **troque em produção!** |
| `DATABASE_URL` | produção | — | PostgreSQL; vazio = SQLite local |
| `FLASK_DEBUG` | — | `0` | `1` para debug |
| `MAIL_SMTP_HOST/PORT/USER/PASSWORD/FROM` | opcional | — | e-mail real via SMTP |
| `TWILIO_ACCOUNT_SID/AUTH_TOKEN/WHATSAPP_FROM` | opcional | — | WhatsApp real via Twilio |
| `ADMIN_EMAIL` | opcional | — | e-mail ao admin em novo agendamento/cancelamento |
| `ADMIN_WHATSAPP` | opcional | — | WhatsApp ao admin (ex.: `63999999999`, `+55...`, `whatsapp:+55...`) |

## Publicar no GitHub + Render

1. `git init`, `git add .`, `git commit -m "B&L Barbershop"`, envie para um repo
   no GitHub. **Não** commitar `instance/`, `.venv/`, `*.db`.
2. **Render → Blueprints → New Blueprint Instance** → selecione o repositório →
   **Apply** (usa `render.yaml`).
3. Defina `ADMIN_SENHA` com uma senha forte; `SECRET_KEY` é gerada; `DATABASE_URL`
   é ligada ao PostgreSQL `BlBarbershopDB`. As chaves do SMTP/Twilio são
   opcionais.
4. **Comando de produção:** `gunicorn app:app
   --bind 0.0.0.0:$PORT`.
5. Site fica público na internet, funcionando com seu computador desligado.

Se preferir **não** usar o blueprint: crie um serviço **Web → Python**,
`buildCommand: pip install -r requirements.txt`, `startCommand: gunicorn
app:app --bind 0.0.0.0:$PORT`, adicione um PostgreSQL e aponte `DATABASE_URL`,
e defina `SECRET_KEY`/`ADMIN_SENHA`. `GET /healthz` para health check.
O app cria o schema, **semeia os dados reais** e usa `DATABASE_URL` quando
presente; **não exige disco local persistente** nem computador ligado.

## Verificação do fluxo completo

Antes de finalizar, o fluxo é testado ponta a ponta:

1. **Cliente** chama `POST /api/agendar`.
2. **Salva no banco** (`agendamentos` + `clientes`).
3. **Admin** recebe **notificação** e vê o agendamento em
   `/painel/agendamentos` (`GET /api/admin/agendamentos`).
4. **Admin** consegue confirmar/recusar/cancelar/marcar como concluído
   (`POST /api/admin/agendamentos/{id}/status`).

## Estrutura

```
app.py              # Flask: rotas públicas, API cliente, painel/admin, uploads
core.py             # lógica de negócio: horários, agendamentos, clientes, métricas
db.py               # banco: SQLite/PostgreSQL, schema, configurações
notifications.py    # notificações: painel + e-mail SMTP + WhatsApp Twilio
seed.py             # dados reais do site antigo
baixar_imagens.py   # download das fotos/imagens do site antigo
config.py           # identidade visual e dados fixos
templates/          # página pública + wizard + painel admin
static/css|js|img   # estilos, scripts, imagens baixadas
```
