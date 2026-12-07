"""B&L Barbershop — site público, agenda online e painel administrativo.

Tempo de início: ``python app.py`` (ou ``gunicorn app:app``).
A versão HTTP do produto client-side usa o site antigo como referência;
os dados do estabelecimento, barbeiros, serviços e fotos são os originais.
"""

from __future__ import annotations

import json
import os
import secrets
from datetime import date, timedelta
from functools import wraps
from pathlib import Path

from flask import (
    Flask,
    abort,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from config import (
    ASSINATURA,
    COR_ACENTO,
    COR_BARRA,
    COR_FUNDO,
    COR_MUTED,
    COR_TEXTO_PRIMARIO,
    COR_WHATSAPP,
    DESCRICAO,
    ENDERECO,
    ESTADO,
    CIDADE,
    GOOGLE_MAPS_URL,
    MESES_BR,
    NOME_EST,
    TELEFONE,
    WHATSAPP_LINK,
    digits,
)
from core import (
    STATUS_AGENDAMENTO,
    STATUS_CORES,
    NOMES_DIAS,
    acao_admin,
    agendar,
    barber_faz_servico,
    barbeiros_ativos,
    cancelar_cliente,
    dashboard_stats,
    dias_ativos,
    dia_ativo,
    grafico_agendamentos_por_dia,
    grafico_clientes_mes,
    grafico_status,
    normalizar_config,
    obter_barber,
    obter_servico,
    obter_settings,
    serializar_ag,
    servicos_ativos,
    slots_do_barbeiro,
    validar_config,
    _int,
)
from db import (
    BASE_DIR,
    INSTANCE_DIR,
    connect,
    init_schema,
    iso_now,
    seed_settings,
    set_setting,
    Database,
)
from notifications import notificar_novo_agendamento

def admin_senha_ok(db: Database, senha: str) -> bool:
    """Verifica a senha administrativa contra env + hash seguro no banco."""
    # Padrão `Bruno` (como Ávila Beauty): funciona sem setagem; override por ADMIN_SENHA.
    env = (os.environ.get("ADMIN_SENHA") or "Bruno").strip()
    if env and len(env) >= 4 and secrets.compare_digest(senha, env):
        return True
    row = db.fetch_one("SELECT valor FROM config WHERE chave='admin_senha_hash'")
    if row:
        try:
            return check_password_hash(row["valor"], senha)
        except Exception:
            return False
    return False


def garantir_admin_hash(db: Database):
    """Senha administrativa sempre armazenada com hash seguro (nunca em claro)."""
    env = (os.environ.get("ADMIN_SENHA") or "Bruno").strip()
    if env:
        set_setting(db, "admin_senha_hash", generate_password_hash(env))
        return
    if db.fetch_one("SELECT 1 AS x FROM config WHERE chave='admin_senha_hash'") is None:
        senha = secrets.token_urlsafe(12)
        set_setting(db, "admin_senha_hash", generate_password_hash(senha))
        INSTANCE_DIR.mkdir(parents=True, exist_ok=True)
        (INSTANCE_DIR / "admin_senha.txt").write_text(senha, encoding="utf-8")
        print("=" * 60)
        print("Senha administrativa gerada:", senha)
        print("Guardada em instance/admin_senha.txt. Defina ADMIN_SENHA para fixar.")
        print("=" * 60)


def carregar_segredo() -> str:
    INSTANCE_DIR.mkdir(parents=True, exist_ok=True)
    caminho = INSTANCE_DIR / "secret_key"
    if caminho.exists():
        valor = caminho.read_text(encoding="utf-8").strip()
        if valor:
            return valor
    valor = secrets.token_hex(32)
    caminho.write_text(valor, encoding="utf-8")
    return valor


def iniciar_db():
    db = connect()
    init_schema(db)
    seed_settings(db)
    garantir_admin_hash(db)
    # Seed idempotente dos dados reais do site antigo (não sobrescreve edições).
    try:
        from seed import seed

        seed(db)
    except Exception:
        pass
    return db


INIT_DB = iniciar_db()
INIT_DB.close()

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or carregar_segredo()
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    PERMANENT_SESSION_LIFETIME=timedelta(days=30),
    MAX_CONTENT_LENGTH=10 * 1024 * 1024,
)


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #


def get_db() -> Database:
    if "db" not in g:
        g.db = connect()
    return g.db


@app.teardown_appcontext
def fechar_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def esc(s) -> str:
    import html

    return html.escape(str(s if s is not None else ""), quote=True)


@app.context_processor
def inject_brand():
    return {
        "cor_fundo": COR_FUNDO,
        "cor_texto_primario": COR_TEXTO_PRIMARIO,
        "cor_muted": COR_MUTED,
        "cor_barra": COR_BARRA,
        "cor_acento": COR_ACENTO,
        "cor_whatsapp": COR_WHATSAPP,
    }


def requer_painel(funcao):
    @wraps(funcao)
    def protegida(*args, **kwargs):
        if not session.get("painel_ok"):
            if request.path.startswith("/api/admin"):
                return jsonify({"erro": "Acesso restrito ao painel."}), 401
            return redirect(url_for("painel_login"))
        return funcao(*args, **kwargs)

    return protegida


def _admin_menu():
    return [
        ("/painel/dashboard", "Dashboard", "📊"),
        ("/painel/agendamentos", "Agendamentos", "📅"),
        ("/painel/servicos", "Serviços", "✂️"),
        ("/painel/barbeiros", "Barbeiros", "✨"),
        ("/painel/clientes", "Clientes", "👥"),
        ("/painel/configuracoes", "Configurações", "⚙️"),
        ("/painel/notificacoes", "Notificações", "🔔"),
    ]


def render_admin(template: str, **data):
    data.setdefault("nome_est", NOME_EST)
    data["menu_items"] = _admin_menu()
    data.setdefault("secao", template.replace("painel_", "").replace(".html", ""))
    return render_template(template, **data)


def svg_barras(dados, largura=560, altura=150, cor="#eff0f0", cor_texto="#8a8a8a"):
    if not dados:
        return (
            f'<svg width="{largura}" height="{altura}" viewBox="0 0 {largura} {altura}" '
            f'xmlns="http://www.w3.org/2000/svg">'
            f'<text x="8" y="{altura // 2 + 4}" fill="{cor_texto}" font-size="10">Sem dados ainda.</text></svg>'
        )
    pad = 3
    larg_barra = max(1, (largura - 10 - (len(dados) - 1) * pad) // max(1, len(dados)))
    escala = max(v for _, v in dados) or 1
    h = max(1, (altura - 40) / max(1, len(dados)))
    out = []
    for i, (etiqueta, valor) in enumerate(dados):
        x = 5 + i * (larg_barra + pad)
        bh = max(valor / escala * (altura - 40), 2)
        by = altura - 22 - bh
        out.append(
            f'<rect x="{x}" y="{by:.1f}" width="{larg_barra}" height="{bh:.1f}" '
            f'rx="3" fill="{cor}" opacity="0.9"/>'
        )
        out.append(
            f'<text x="{x + larg_barra / 2:.1f}" y="{by - 4}" text-anchor="middle" '
            f'font-size="10" fill="{cor_texto}">{valor}</text>'
        )
        out.append(
            f'<text x="{x + larg_barra / 2:.1f}" y="{altura - 32}" text-anchor="middle" '
            f'font-size="9" fill="{cor_texto}">{etiqueta}</text>'
        )
    return (
        f'<svg width="{largura}" height="{altura}" viewBox="0 0 {largura} {altura}" '
        f'xmlns="http://www.w3.org/2000/svg">{"".join(out)}</svg>'
    )


def svg_status(dados, largura=560, altura=95):
    if not dados:
        return (
            f'<svg width="{largura}" height="{altura}" viewBox="0 0 {largura} {altura}" '
            f'xmlns="http://www.w3.org/2000/svg">'
            f'<text x="8" y="{altura // 2 + 4}" fill="#8a8a8a" font-size="10">'
            "Sem agendamentos registrados.</text></svg>"
        )
    escala = max(v for _, v in dados) or 1
    out = []
    y = 14
    h = max(18, (altura - 26) / max(1, len(dados)))
    for status, valor in dados:
        cor = STATUS_CORES.get(status, "#7a7a7a")
        out.append(
            f'<text x="8" y="{y + 9}" fill="#eff0f0" font-size="11">{esc(status)}: {valor}</text>'
        )
        out.append(
            f'<rect x="8" y="{y}" width="{max(valor / escala * 420, 2):.1f}" height="8" rx="4" '
            f'fill="{cor}" opacity="0.9"/>'
        )
        y += h
    return (
        f'<svg width="{largura}" height="{altura}" viewBox="0 0 {largura} {altura}" '
        f'xmlns="http://www.w3.org/2000/svg">{"".join(out)}</svg>'
    )


def svg_clientes_mes(dados, largura=560, altura=110):
    if not dados:
        return (
            f'<svg width="{largura}" height="{altura}" viewBox="0 0 {largura} {altura}" '
            f'xmlns="http://www.w3.org/2000/svg">'
            f'<text x="8" y="{altura // 2 + 4}" fill="#8a8a8a" font-size="10">Sem clientes.</text></svg>'
        )
    pad = 3
    larg_barra = max(1, (largura - 10 - (len(dados) - 1) * pad) // max(1, len(dados)))
    escala = max(v for _, v in dados) or 1
    out = []
    for i, (mes, valor) in enumerate(dados):
        x = 5 + i * (larg_barra + pad)
        bh = max(valor / escala * 70, 2)
        by = altura - 30 - bh
        out.append(f'<rect x="{x}" y="{by:.1f}" width="{larg_barra}" height="{bh:.1f}" rx="3" fill="#eff0f0" opacity="0.9"/>')
        out.append(f'<text x="{x + larg_barra / 2:.1f}" y="{by - 4}" text-anchor="middle" font-size="9" fill="#8a8a8a">{valor}</text>')
        out.append(f'<text x="{x + larg_barra / 2:.1f}" y="{altura - 10}" text-anchor="middle" font-size="9" fill="#8a8a8a">{mes}</text>')
    return (
        f'<svg width="{largura}" height="{altura}" viewBox="0 0 {largura} {altura}" '
        f'xmlns="http://www.w3.org/2000/svg">{"".join(out)}</svg>'
    )


@app.template_filter("moeda")
def filtro_moeda(valor):
    from config import format_money

    return format_money(valor)


# --------------------------------------------------------------------------- #
# Páginas públicas
# --------------------------------------------------------------------------- #


def obter_index_dados(db):
    settings = obter_settings(db)
    tabela = []
    for d in range(7):
        ativo = d in dias_ativos(settings)
        tabela.append(
            {
                "dia": NOMES_DIAS[d],
                "ativo": ativo,
                "abertura": settings["horario_abertura"],
                "fechamento": settings["horario_fechamento"],
                "status": "Aberto" if ativo else "Fechado",
            }
        )
    ativos = dias_ativos(settings)
    horario_txt = (
        f"{NOMES_DIAS[min(ativos)]} a {NOMES_DIAS[max(ativos)]} · "
        f"{settings['horario_abertura']} – {settings['horario_fechamento']}"
        if ativos
        else "Fechado"
    )
    galeria = [f for b in barbeiros_ativos(db) for f in b["fotos"]]
    for s in servicos_ativos(db):
        galeria.extend(s["fotos"])
    avaliacoes = db.fetch_all(
        "SELECT * FROM avaliacoes WHERE ativa=1 ORDER BY criada_em DESC, id DESC LIMIT 8"
    )
    return {
        "nome_est": NOME_EST,
        "assinatura": ASSINATURA,
        "descricao": DESCRICAO,
        "endereco": ENDERECO,
        "cidade": CIDADE,
        "estado": ESTADO,
        "telefone": TELEFONE,
        "whatsapp_link": WHATSAPP_LINK,
        "google_maps_url": GOOGLE_MAPS_URL,
        "servicos": servicos_ativos(db),
        "barbeiros": barbeiros_ativos(db),
        "tabela_horarios": tabela,
        "horario_txt": horario_txt,
        "galeria": galeria[:30],
        "avaliacoes": avaliacoes,
    }


@app.get("/")
def index():
    return render_template("index.html", **obter_index_dados(get_db()))


@app.get("/agenda-publica")
def agenda_publica():
    return render_template("agenda_publica.html", nome_est=NOME_EST)


@app.get("/confirmacao/<int:ag_id>")
def pagina_confirmacao(ag_id):
    db = get_db()
    ag = db.fetch_one("SELECT * FROM agendamentos WHERE id=?", (ag_id,))
    if not ag:
        abort(404)
    ag = serializar_ag(db, ag)
    try:
        ano = int(ag["data"][:4])
        mes = int(ag["data"][5:7]) - 1
        dia = ag["data"][8:10]
        ag["data_txt"] = f"{int(dia):02d} de {MESES_BR[mes]} de {ano}"
    except (ValueError, IndexError):
        ag["data_txt"] = ag["data"]
    return render_template("confirmacao.html", **obter_index_dados(db), ag=ag)


@app.get("/healthz")
def healthz():
    db = get_db()
    db.fetch_one("SELECT 1")
    return jsonify({"status": "ok", "banco_de_dados": db.engine})


# --------------------------------------------------------------------------- #
# API pública (cliente do painel de agendamento)
# --------------------------------------------------------------------------- #


@app.get("/api/publico/servicos")
def api_publico_servicos():
    from core import servicos_ativos

    return jsonify({"itens": servicos_ativos(get_db())})


@app.get("/api/publico/barbeiros")
def api_publico_barbeiros():
    db = get_db()
    barbers = barbeiros_ativos(db)
    servico_id = _int(request.args.get("servico_id"))
    if servico_id:
        barbers = [b for b in barbers if barber_faz_servico(db, b["id"], servico_id)]
    return jsonify({"itens": barbers})


@app.get("/api/cliente/horarios")
def api_cliente_horarios():
    db = get_db()
    servico = obter_servico(db, _int(request.args.get("servico_id")))
    barber = obter_barber(db, _int(request.args.get("barber_id") or request.args.get("barbeiro_id")))
    data = str(request.args.get("data", "")).strip()
    if not servico or not barber:
        return jsonify({"erro": "Dados inválidos."}), 400
    fechado = True
    slots = []
    if data:
        try:
            fechado = not dia_ativo(date.fromisoformat(data), obter_settings(db))
        except ValueError:
            fechado = True
        if not fechado:
            slots = slots_do_barbeiro(db, barber, servico, data)
    return jsonify({"data": data, "fechado": fechado, "horarios": slots})


@app.post("/api/agendar")
def api_agendar():
    db = get_db()
    payload = request.get_json(silent=True) or {}
    ag, erros = agendar(db, payload)
    if erros:
        return jsonify({"ok": False, "erros": erros}), 400
    return jsonify(
        {"ok": True, "mensagem": "Agendamento confirmado!", "agendamento": serializar_ag(db, ag)}
    ), 201


@app.post("/api/agendar/<int:ag_id>/cancelar")
def api_agendar_cancelar(ag_id):
    db = get_db()
    ok, mensagem = cancelar_cliente(db, ag_id)
    if not ok:
        return jsonify({"ok": False, "erro": mensagem}), 400
    ag = db.fetch_one("SELECT * FROM agendamentos WHERE id=?", (ag_id,))
    return jsonify({"ok": True, "mensagem": mensagem, "agendamento": serializar_ag(db, ag)})


# --------------------------------------------------------------------------- #
# Painel e API administrativa
# --------------------------------------------------------------------------- #


@app.get("/painel")
@requer_painel
def painel_index():
    return redirect(url_for("painel_dashboard"))


@app.get("/painel/login")
def painel_login():
    return render_template("login.html", nome_est=NOME_EST, erro=None)


@app.get("/painel/entrar")
def painel_entrar_get():
    # `/painel/entrar` é POST-only; abrir no navegador redireciona ao login.
    return redirect(url_for("painel_login"))


@app.post("/painel/entrar")
def painel_entrar():
    senha = str(request.form.get("senha", "")).strip()
    if len(senha) < 4 or not admin_senha_ok(get_db(), senha):
        return (
            render_template("login.html", nome_est=NOME_EST, erro="Senha incorreta. Tente novamente."),
            401,
        )
    session.permanent = True
    session["painel_ok"] = True
    return redirect(url_for("painel_dashboard"))


@app.post("/painel/sair")
@app.get("/painel/sair")
@requer_painel
def painel_sair():
    session.clear()
    return redirect(url_for("painel_login"))


@app.get("/painel/dashboard")
@requer_painel
def painel_dashboard():
    db = get_db()
    stats = dashboard_stats(db, obter_settings(db))
    return render_admin(
        "painel_dashboard.html",
        stats=stats,
        svg_agendamentos_dias=svg_barras(grafico_agendamentos_por_dia(db), largura=560, altura=150),
        svg_status=svg_status(grafico_status(db)),
        svg_clientes_mes=svg_clientes_mes(grafico_clientes_mes(db), largura=560, altura=110),
    )


@app.get("/painel/agendamentos")
@requer_painel
def painel_agendamentos():
    return render_admin("painel_agendamentos.html")


@app.get("/painel/servicos")
@requer_painel
def painel_servicos():
    return render_admin("painel_servicos.html")


@app.get("/painel/barbeiros")
@requer_painel
def painel_barbeiros():
    db = get_db()
    servicos = db.fetch_all("SELECT * FROM servicos WHERE ativo=1 ORDER BY ordem, id")
    return render_admin("painel_barbeiros.html", servicos=servicos)


@app.get("/painel/clientes")
@requer_painel
def painel_clientes():
    return render_admin("painel_clientes.html")


@app.get("/painel/configuracoes")
@requer_painel
def painel_configuracoes():
    return render_admin("painel_configuracoes.html", config=obter_settings(get_db()))


@app.get("/painel/notificacoes")
@requer_painel
def painel_notificacoes():
    return render_admin("painel_notificacoes.html")


# -- Agendamentos (admin) --------------------------------------------------- #


@app.get("/api/admin/agendamentos")
@requer_painel
def api_admin_agendamentos():
    db = get_db()
    status = request.args.get("status", "").strip()
    barber_id = request.args.get("barbeiro", "").strip()
    data_inicio = request.args.get("data_inicio", "").strip()
    data_fim = request.args.get("data_fim", "").strip()
    q = request.args.get("q", "").strip()

    sql = "SELECT * FROM agendamentos WHERE 1=1"
    params = []
    if status:
        sql += " AND status=?"
        params.append(status)
    if barber_id and barber_id != "-1":
        try:
            sql += " AND barbeiro_id=?"
            params.append(int(barber_id))
        except ValueError:
            pass
    if data_inicio:
        sql += " AND data >= ?"
        params.append(data_inicio)
    if data_fim:
        sql += " AND data <= ?"
        params.append(data_fim)
    if q:
        sql += " AND nome LIKE ?"
        params.append(f"%{q}%")
    sql += " ORDER BY data DESC, hora DESC LIMIT 500"
    itens = [serializar_ag(db, r) for r in db.fetch_all(sql, params)]
    return jsonify(
        {
            "itens": itens,
            "total": len(itens),
            "filtros": {
                "status": status,
                "barbeiro": barber_id,
                "data_inicio": data_inicio,
                "data_fim": data_fim,
                "q": q,
            },
        }
    )


@app.get("/api/admin/agendamentos/<int:ag_id>")
@requer_painel
def api_admin_agendamento_detalhe(ag_id):
    ag = get_db().fetch_one("SELECT * FROM agendamentos WHERE id=?", (ag_id,))
    if not ag:
        abort(404)
    return jsonify({"agendamento": serializar_ag(get_db(), ag)})


@app.post("/api/admin/agendamentos")
@requer_painel
def api_admin_agendamentos_criar():
    db = get_db()
    payload = request.get_json(silent=True) or {}
    servico = obter_servico(db, _int(payload.get("servico_id")))
    barber = obter_barber(db, _int(payload.get("barbeiro_id")))
    if not servico or not barber:
        return jsonify({"ok": False, "erro": "Serviço ou barbeiro inválido."}), 400
    if not barber_faz_servico(db, barber["id"], servico["id"]):
        return jsonify({"ok": False, "erro": "Esse barbeiro não realiza esse serviço."}), 400

    nome = str(payload.get("nome", "")).strip()
    telefone = digits(payload.get("telefone"))
    whatsapp = digits(payload.get("whatsapp"))
    email = str(payload.get("email", "")).strip()
    if not nome:
        return jsonify({"ok": False, "erro": "Informe o nome do cliente."}), 400
    if len(telefone) not in (10, 11):
        return jsonify({"ok": False, "erro": "Informe um telefone válido."}), 400

    data = str(payload.get("data", "")).strip()
    hora = str(payload.get("hora", "")).strip()
    try:
        d = date.fromisoformat(data)
    except ValueError:
        return jsonify({"ok": False, "erro": "Informe uma data válida."}), 400

    slots = slots_do_barbeiro(db, barber, servico, data)
    escolhido = next((s for s in slots if s["hora"] == hora), None)
    if not escolhido or not escolhido["disponivel"]:
        return jsonify({"ok": False, "erro": "Horário inválido ou já ocupado."}), 400

    status = str(payload.get("status", "confirmado")).strip().lower() or "confirmado"
    if status not in STATUS_AGENDAMENTO:
        status = "confirmado"

    cliente_id = None
    if telefone:
        existing = db.fetch_one("SELECT id FROM clientes WHERE telefone=?", (telefone,))
        if existing:
            cliente_id = existing["id"]
        else:
            cliente_id = db.insert(
                "INSERT INTO clientes(nome, telefone, whatsapp, email, criado_em) VALUES(?,?,?,?,?)",
                (nome, telefone, whatsapp, email, iso_now()),
            )

    ag_id = db.insert(
        """
        INSERT INTO agendamentos(cliente_id, nome, telefone, whatsapp, email,
                                 servico_id, barbeiro_id, data, hora, status,
                                 observacao, criado_em)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            cliente_id,
            nome,
            telefone,
            whatsapp,
            email,
            servico["id"],
            barber["id"],
            d.isoformat(),
            hora,
            status,
            str(payload.get("observacao", "")).strip()[:280],
            iso_now(),
        ),
    )
    ag = db.fetch_one("SELECT * FROM agendamentos WHERE id=?", (ag_id,))
    if status == "confirmado":
        db.execute("UPDATE agendamentos SET confirmado_em=? WHERE id=?", (iso_now(), ag_id))
    notificar_novo_agendamento(db, ag, servico["nome"], barber["nome"])
    return jsonify(
        {"ok": True, "id": ag_id, "agendamento": serializar_ag(db, db.fetch_one("SELECT * FROM agendamentos WHERE id=?", (ag_id,)))}
    )


@app.post("/api/admin/agendamentos/<int:ag_id>/status")
@requer_painel
def api_admin_agendamento_status(ag_id):
    db = get_db()
    payload = request.get_json(silent=True) or {}
    acao = str(payload.get("status", "")).strip().lower()
    ok, mensagem = acao_admin(db, ag_id, acao)
    ag = db.fetch_one("SELECT * FROM agendamentos WHERE id=?", (ag_id,))
    return jsonify(
        {
            "ok": ok,
            "mensagem": mensagem,
            "agendamento": serializar_ag(db, ag) if ag else None,
        }
    )


@app.delete("/api/admin/agendamentos/<int:ag_id>")
@requer_painel
def api_admin_agendamento_excluir(ag_id):
    db = get_db()
    db.execute("DELETE FROM agendamentos WHERE id=?", (ag_id,))
    return jsonify({"ok": True})


# -- Serviços (admin) -------------------------------------------------------- #


@app.get("/api/admin/servicos")
@requer_painel
def api_admin_servicos():
    return jsonify({"itens": get_db().fetch_all("SELECT * FROM servicos ORDER BY ordem, id")})


@app.post("/api/admin/servicos")
@requer_painel
def api_admin_servico_criar():
    db = get_db()
    payload = request.get_json(silent=True) or {}
    nome = str(payload.get("nome", "")).strip()
    if not nome:
        return jsonify({"ok": False, "erro": "Informe o nome do serviço."}), 400
    if db.fetch_one("SELECT 1 AS x FROM servicos WHERE nome=?", (nome,)):
        return jsonify({"ok": False, "erro": "Já existe um serviço com esse nome."}), 400
    try:
        preco = float(payload.get("preco") or 0)
    except (TypeError, ValueError):
        preco = 0.0
    duracao = int(payload.get("duracao_min") or 30)
    if duracao < 5:
        return jsonify({"ok": False, "erro": "A duração mínima é de 5 minutos."}), 400
    try:
        ordem = int(payload.get("ordem") or 0)
    except (TypeError, ValueError):
        ordem = 0
    ativo = 1 if payload.get("ativo", True) else 0
    serv_id = db.insert(
        "INSERT INTO servicos(nome, descricao, preco, duracao_min, ativo, ordem, fotos) VALUES(?,?,?,?,?,?,?)",
        (
            nome,
            str(payload.get("descricao", "")).strip(),
            preco,
            duracao,
            ativo,
            ordem,
            "[]",
        ),
    )
    return jsonify({"ok": True, "id": serv_id})


@app.put("/api/admin/servicos/<int:serv_id>")
@requer_painel
def api_admin_servico_atualizar(serv_id):
    db = get_db()
    payload = request.get_json(silent=True) or {}
    nome = str(payload.get("nome", "")).strip()
    if not nome:
        return jsonify({"ok": False, "erro": "Informe o nome do serviço."}), 400
    dup = db.fetch_one("SELECT 1 AS x FROM servicos WHERE id<>? AND nome=?", (serv_id, nome))
    if dup:
        return jsonify({"ok": False, "erro": "Já existe um serviço com esse nome."}), 400
    try:
        preco = float(payload.get("preco") or 0)
    except (TypeError, ValueError):
        preco = 0.0
    duracao = int(payload.get("duracao_min") or 30)
    if duracao < 5:
        return jsonify({"ok": False, "erro": "A duração mínima é de 5 minutos."}), 400
    ativo = 1 if payload.get("ativo", True) else 0
    db.execute(
        "UPDATE servicos SET nome=?, descricao=?, preco=?, duracao_min=?, ativo=? WHERE id=?",
        (nome, str(payload.get("descricao", "")).strip(), preco, duracao, ativo, serv_id),
    )
    return jsonify({"ok": True})


@app.delete("/api/admin/servicos/<int:serv_id>")
@requer_painel
def api_admin_servico_excluir(serv_id):
    db = get_db()
    if db.fetch_one("SELECT 1 AS x FROM agendamentos WHERE servico_id=? LIMIT 1", (serv_id,)):
        return jsonify({"ok": False, "erro": "Não é possível excluir um serviço com agendamentos."}), 400
    db.execute("DELETE FROM servicos WHERE id=?", (serv_id,))
    return jsonify({"ok": True})


@app.post("/api/admin/servicos/<int:serv_id>/fotos")
@requer_painel
def api_admin_servico_fotos(serv_id):
    db = get_db()
    if not db.fetch_one("SELECT 1 AS x FROM servicos WHERE id=?", (serv_id,)):
        abort(404)
    arquivos = []
    for f in request.files.getlist("arquivos"):
        if f is None or not f.filename:
            continue
        arquivos.append(salvar_upload(f, "servicos", f"servico_{serv_id}"))
    db.execute(
        "UPDATE servicos SET fotos=? WHERE id=?",
        (json.dumps(arquivos, ensure_ascii=False), serv_id),
    )
    return jsonify({"ok": True, "arquivos": arquivos})


# -- Barbeiros (admin) ------------------------------------------------------- #


@app.get("/api/admin/barbeiros")
@requer_painel
def api_admin_barbeiros():
    db = get_db()
    itens = []
    for b in db.fetch_all("SELECT * FROM barbeiros ORDER BY ordem, id"):
        b = dict(b)
        b["servico_ids"] = [
            r["servico_id"]
            for r in db.fetch_all(
                "SELECT servico_id FROM barbeiros_servicos WHERE barbeiro_id=?", (b["id"],)
            )
        ]
        itens.append(b)
    return jsonify({"itens": itens})


@app.post("/api/admin/barbeiros")
@requer_painel
def api_admin_barber_criar():
    db = get_db()
    payload = request.get_json(silent=True) or {}
    nome = str(payload.get("nome", "")).strip()
    if not nome:
        return jsonify({"ok": False, "erro": "Informe o nome do barbeiro."}), 400
    try:
        ativo = 1 if payload.get("ativo", True) else 0
        ordem = int(payload.get("ordem") or 0)
    except (TypeError, ValueError):
        ativo, ordem = 1, 0
    barber_id = db.insert(
        """
        INSERT INTO barbeiros(nome, descricao, foto, ativo, hora_entrada, hora_saida, ordem, criado_em)
        VALUES(?,?,?,?,?,?,?,?)
        """,
        (
            nome,
            str(payload.get("descricao", "")).strip(),
            "[]",
            ativo,
            str(payload.get("hora_entrada", "") or "").strip(),
            str(payload.get("hora_saida", "") or "").strip(),
            ordem,
            iso_now(),
        ),
    )
    for sid in payload.get("servico_ids") or []:
        db.execute(
            "INSERT INTO barbeiros_servicos(barbeiro_id, servico_id) VALUES(?,?)",
            (barber_id, int(sid)),
        )
    return jsonify({"ok": True, "id": barber_id})


@app.put("/api/admin/barbeiros/<int:barber_id>")
@requer_painel
def api_admin_barber_atualizar(barber_id):
    db = get_db()
    if not db.fetch_one("SELECT 1 AS x FROM barbeiros WHERE id=?", (barber_id,)):
        abort(404)
    payload = request.get_json(silent=True) or {}
    nome = str(payload.get("nome", "")).strip()
    if not nome:
        return jsonify({"ok": False, "erro": "Informe o nome do barbeiro."}), 400
    try:
        ativo = 1 if payload.get("ativo", True) else 0
    except (TypeError, ValueError):
        ativo = 1
    sets = ["nome=?", "descricao=?", "ativo=?", "hora_entrada=?", "hora_saida=?"]
    params = [
        nome,
        str(payload.get("descricao", "")).strip(),
        ativo,
        str(payload.get("hora_entrada", "") or "").strip(),
        str(payload.get("hora_saida", "") or "").strip(),
    ]
    if "ordem" in payload:  # não resetar a ordem quando não for enviada
        try:
            sets.append("ordem=?")
            params.append(int(payload.get("ordem") or 0))
        except (TypeError, ValueError):
            pass
    params.append(barber_id)
    db.execute("UPDATE barbeiros SET " + ", ".join(sets) + " WHERE id=?", params)
    db.execute("DELETE FROM barbeiros_servicos WHERE barbeiro_id=?", (barber_id,))
    for sid in payload.get("servico_ids") or []:
        db.execute(
            "INSERT INTO barbeiros_servicos(barbeiro_id, servico_id) VALUES(?,?)",
            (barber_id, int(sid)),
        )
    return jsonify({"ok": True})


@app.delete("/api/admin/barbeiros/<int:barber_id>")
@requer_painel
def api_admin_barber_excluir(barber_id):
    db = get_db()
    if db.fetch_one("SELECT 1 AS x FROM agendamentos WHERE barbeiro_id=? LIMIT 1", (barber_id,)):
        return jsonify({"ok": False, "erro": "Não é possível excluir um barbeiro com agendamentos."}), 400
    db.execute("DELETE FROM barbeiros_servicos WHERE barbeiro_id=?", (barber_id,))
    db.execute("DELETE FROM barbeiros WHERE id=?", (barber_id,))
    return jsonify({"ok": True})


@app.post("/api/admin/barbeiros/<int:barber_id>/fotos")
@requer_painel
def api_admin_barber_fotos(barber_id):
    db = get_db()
    if not db.fetch_one("SELECT 1 AS x FROM barbeiros WHERE id=?", (barber_id,)):
        abort(404)
    arquivos = [
        salvar_upload(f, "barbeiros", f"barber_{barber_id}")
        for f in request.files.getlist("arquivos")
        if f is not None and f.filename
    ]
    db.execute(
        "UPDATE barbeiros SET foto=? WHERE id=?",
        (json.dumps(arquivos, ensure_ascii=False), barber_id),
    )
    return jsonify({"ok": True, "arquivos": arquivos})


# -- Disponibilidade por barbeiro e por dia (admin) --------------------------- #


@app.get("/api/admin/barbeiros/<int:barber_id>/disponibilidade")
@requer_painel
def api_admin_barber_disponibilidade_get(barber_id):
    db = get_db()
    if not db.fetch_one("SELECT 1 AS x FROM barbeiros WHERE id=?", (barber_id,)):
        abort(404)
    semanal = db.fetch_all(
        """
        SELECT dia_semana, ativo, hora_inicio, hora_fim FROM barbeiro_disponibilidade
        WHERE barbeiro_id=? AND data IS NULL ORDER BY dia_semana
        """,
        (barber_id,),
    )
    especificas = db.fetch_all(
        """
        SELECT data, ativo, hora_inicio, hora_fim FROM barbeiro_disponibilidade
        WHERE barbeiro_id=? AND data IS NOT NULL ORDER BY data
        """,
        (barber_id,),
    )
    return jsonify({"semanal": semanal, "especificas": especificas})


@app.post("/api/admin/barbeiros/<int:barber_id>/disponibilidade")
@requer_painel
def api_admin_barber_disponibilidade_set(barber_id):
    """Substitui a disponibilidade semanal do barbeiro."""
    db = get_db()
    if not db.fetch_one("SELECT 1 AS x FROM barbeiros WHERE id=?", (barber_id,)):
        abort(404)
    payload = request.get_json(silent=True) or {}
    semanal = payload.get("semanal") or []
    db.execute("DELETE FROM barbeiro_disponibilidade WHERE barbeiro_id=? AND data IS NULL", (barber_id,))
    for s in semanal:
        try:
            ds = int(s.get("dia_semana"))
        except (TypeError, ValueError):
            continue
        if not 0 <= ds <= 6:
            continue
        db.execute(
            """
            INSERT INTO barbeiro_disponibilidade(barbeiro_id, dia_semana, data, ativo, hora_inicio, hora_fim)
            VALUES(?,?,NULL,?,?,?)
            """,
            (
                barber_id,
                ds,
                1 if s.get("ativo", True) else 0,
                str(s.get("hora_inicio", "") or "").strip(),
                str(s.get("hora_fim", "") or "").strip(),
            ),
        )
    return jsonify({"ok": True})


@app.post("/api/admin/barbeiros/<int:barber_id>/disponibilidade/data")
@requer_painel
def api_admin_barber_disponibilidade_data(barber_id):
    """Cadastra/atualiza disponibilidade de uma data específica para o barbeiro."""
    db = get_db()
    if not db.fetch_one("SELECT 1 AS x FROM barbeiros WHERE id=?", (barber_id,)):
        abort(404)
    payload = request.get_json(silent=True) or {}
    data = str(payload.get("data", "")).strip()
    try:
        date.fromisoformat(data)
    except ValueError:
        return jsonify({"ok": False, "erro": "Data inválida."}), 400
    db.execute("DELETE FROM barbeiro_disponibilidade WHERE barbeiro_id=? AND data=?", (barber_id, data))
    db.execute(
        """
        INSERT INTO barbeiro_disponibilidade(barbeiro_id, dia_semana, data, ativo, hora_inicio, hora_fim)
        VALUES(?,NULL,?,?,?,?)
        """,
        (
            barber_id,
            data,
            1 if payload.get("ativo", True) else 0,
            str(payload.get("hora_inicio", "") or "").strip(),
            str(payload.get("hora_fim", "") or "").strip(),
        ),
    )
    return jsonify({"ok": True})


@app.delete("/api/admin/barbeiros/<int:barber_id>/disponibilidade/data")
@requer_painel
def api_admin_barber_disponibilidade_data_del(barber_id):
    data = str(request.args.get("data", "")).strip()
    if not data:
        payload = request.get_json(silent=True) or {}
        data = str(payload.get("data", "")).strip()
    get_db().execute(
        "DELETE FROM barbeiro_disponibilidade WHERE barbeiro_id=? AND data=?", (barber_id, data)
    )
    return jsonify({"ok": True})


# -- Clientes (admin) -------------------------------------------------------- #


@app.get("/api/admin/clientes")
@requer_painel
def api_admin_clientes():
    db = get_db()
    q = str(request.args.get("q", "")).strip()
    sql = "SELECT * FROM clientes"
    params = []
    if q:
        sql += " WHERE (nome LIKE ? OR telefone LIKE ? OR whatsapp LIKE ? OR email LIKE ?)"
        params = [f"%{q}%"] * 4
    sql += " ORDER BY criado_em DESC, id DESC LIMIT 500"
    itens = db.fetch_all(sql, params)
    for c in itens:
        c["ultimo"] = db.fetch_one(
            "SELECT data, hora, status FROM agendamentos WHERE cliente_id=? "
            "ORDER BY data DESC, hora DESC LIMIT 1",
            (c["id"],),
        )
    return jsonify({"itens": itens, "total": len(itens)})


@app.get("/api/admin/clientes/<int:cliente_id>")
@requer_painel
def api_admin_cliente_detalhe(cliente_id):
    db = get_db()
    cliente = db.fetch_one("SELECT * FROM clientes WHERE id=?", (cliente_id,))
    if not cliente:
        abort(404)
    ags = [
        serializar_ag(db, a)
        for a in db.fetch_all(
            "SELECT * FROM agendamentos WHERE cliente_id=? ORDER BY data DESC, hora DESC LIMIT 100",
            (cliente_id,),
        )
    ]
    return jsonify({"cliente": cliente, "agendamentos": ags, "total": len(ags)})


@app.post("/api/admin/clientes")
@requer_painel
def api_admin_cliente_criar():
    db = get_db()
    payload = request.get_json(silent=True) or {}
    nome = str(payload.get("nome", "")).strip()
    if not nome:
        return jsonify({"ok": False, "erro": "Informe o nome do cliente."}), 400
    cliente_id = db.insert(
        "INSERT INTO clientes(nome, telefone, whatsapp, email, criado_em) VALUES(?,?,?,?,?)",
        (
            nome,
            str(payload.get("telefone", "")).strip(),
            str(payload.get("whatsapp", "")).strip(),
            str(payload.get("email", "")).strip(),
            iso_now(),
        ),
    )
    return jsonify({"ok": True, "id": cliente_id})


@app.put("/api/admin/clientes/<int:cliente_id>")
@requer_painel
def api_admin_cliente_atualizar(cliente_id):
    db = get_db()
    if not db.fetch_one("SELECT 1 AS x FROM clientes WHERE id=?", (cliente_id,)):
        abort(404)
    payload = request.get_json(silent=True) or {}
    db.execute(
        "UPDATE clientes SET nome=?, telefone=?, whatsapp=?, email=? WHERE id=?",
        (
            str(payload.get("nome", "")).strip(),
            str(payload.get("telefone", "")).strip(),
            str(payload.get("whatsapp", "")).strip(),
            str(payload.get("email", "")).strip(),
            cliente_id,
        ),
    )
    return jsonify({"ok": True})


# -- Configurações (admin) -------------------------------------------------- #


@app.get("/api/admin/config")
@requer_painel
def api_admin_config():
    return jsonify({"config": obter_settings(get_db())})


@app.post("/api/admin/config")
@requer_painel
def api_admin_config_atualizar():
    db = get_db()
    config = obter_settings(db)
    payload = request.get_json(silent=True) or {}
    for chave in config:
        if chave in payload:
            config[chave] = payload[chave]
    erros = validar_config(config)
    if erros:
        return jsonify({"ok": False, "erros": erros}), 400
    config = normalizar_config(config)
    for chave, valor in config.items():
        set_setting(db, chave, valor)
    return jsonify({"ok": True, "config": obter_settings(db)})


# -- Notificações (admin) ---------------------------------------------------- #


@app.get("/api/admin/notificacoes")
@requer_painel
def api_admin_notificacoes():
    db = get_db()
    itens = db.fetch_all(
        "SELECT * FROM notificacoes ORDER BY criada_em DESC, id DESC LIMIT 100"
    )
    nao_lidas = db.fetch_one("SELECT COUNT(*) AS c FROM notificacoes WHERE lida=0")["c"]
    return jsonify({"itens": itens, "nao_lidas": nao_lidas, "total": len(itens)})


@app.post("/api/admin/notificacoes/<int:nid>/ler")
@requer_painel
def api_admin_notificacao_ler(nid):
    get_db().execute("UPDATE notificacoes SET lida=1 WHERE id=?", (nid,))
    return jsonify({"ok": True})


@app.post("/api/admin/notificacoes/marcar-todas-lidas")
@requer_painel
def api_admin_notificacoes_marcar_todas():
    get_db().execute("UPDATE notificacoes SET lida=1")
    return jsonify({"ok": True, "nao_lidas": 0})


# --------------------------------------------------------------------------- #
# Upload de arquivos
# --------------------------------------------------------------------------- #


def salvar_upload(arquivo, subpasta: str, prefixo: str) -> str:
    ext = Path(secure_filename(arquivo.filename or "")).suffix.lower() or ".jpg"
    dest_dir = BASE_DIR / "static" / "img" / subpasta
    dest_dir.mkdir(parents=True, exist_ok=True)
    n = 0
    while True:
        nome = f"{prefixo}_{n}{ext}"
        if not (dest_dir / nome).exists():
            break
        n += 1
    dest = dest_dir / nome
    arquivo.save(dest)
    return f"img/{subpasta}/{nome}"


# --------------------------------------------------------------------------- #
# Execução local
# --------------------------------------------------------------------------- #

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(
        host="0.0.0.0",
        port=port,
        debug=os.environ.get("FLASK_DEBUG") == "1",
        threaded=True,
    )
