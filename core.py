"""Lógica de negócio do B&L Barbershop: agendamentos, horários, clientes, métricas."""

from __future__ import annotations

import json
import re
from datetime import date, datetime, time, timedelta

from db import (
    DEFAULT_SETTINGS,
    SLOT_STEP_MIN,
    Database,
    agora,
    dia_hoje,
    fmt_hora,
    get_setting,
    iso_now,
    minutos,
    set_setting,
)

STATUS_AGENDAMENTO = ("pendente", "confirmado", "recusado", "cancelado", "concluido")

# Transições permitidas de cada ação de administrador.
_ACOES_ADMIN = {
    "confirmar": ("confirmado", ("pendente",)),
    "recusar": ("recusado", ("pendente", "confirmado")),
    "cancelar": ("cancelado", ("pendente", "confirmado", "recusado")),
    "concluir": ("concluido", ("pendente", "confirmado")),
}

STATUS_CORES = {
    "pendente": "#ffd166",
    "confirmado": "#eff0f0",
    "recusado": "#f97316",
    "cancelado": "#7a7a7a",
    "concluido": "#10b981",
}

NOMES_DIAS = [
    "Segunda-feira",
    "Terça-feira",
    "Quarta-feira",
    "Quinta-feira",
    "Sexta-feira",
    "Sábado",
    "Domingo",
]


def obter_settings(db: Database) -> dict:
    """Configurações efetivas do horário de funcionamento (com defaults)."""
    settings = {chave: get_setting(db, chave, valor) for chave, valor in DEFAULT_SETTINGS.items()}

    dias = settings["dias_funcionamento"]
    if not isinstance(dias, list):
        dias = [dias]
    normais = []
    for d in dias:
        try:
            d = int(d)
            if 0 <= d <= 6:
                normais.append(d)
        except (TypeError, ValueError):
            continue
    settings["dias_funcionamento"] = normais

    for chave_int in (
        "horario_minimo_adiantamento_minutos",
        "limite_futuros_dias",
        "horario_cancelamento_antes_minutos",
    ):
        try:
            settings[chave_int] = int(settings[chave_int] or 0)
        except (TypeError, ValueError):
            settings[chave_int] = 0
    return settings


def dias_ativos(settings: dict) -> set:
    return set(settings["dias_funcionamento"] or [])


def _datas_configuradas(settings: dict, chave: str) -> set:
    out = set()
    for item in settings.get(chave) or []:
        if isinstance(item, dict):
            data = item.get("data")
            if data:
                out.add(str(data))
    return out


def dia_ativo(dia: date, settings: dict) -> bool:
    if dia.weekday() not in dias_ativos(settings):
        return False
    if dia.isoformat() in _datas_configuradas(settings, "feriados"):
        return False
    if dia.isoformat() in _datas_configuradas(settings, "datas_bloqueadas"):
        return False
    return True


def pausas_dia(dia: date, settings: dict) -> list:
    return [
        (minutos(p["inicio"]), minutos(p["fim"]))
        for p in settings.get("pausas") or []
        if isinstance(p, dict) and p.get("inicio") and p.get("fim")
    ]


# --------------------------------------------------------------------------- #
# Barbearia
# --------------------------------------------------------------------------- #


def barbeiros_ativos(db: Database) -> list:
    rows = db.fetch_all("SELECT * FROM barbeiros WHERE ativo=1 ORDER BY ordem, id")
    for b in rows:
        b["fotos"] = json.loads(b.get("foto") or "[]")
        b["servicos"] = [
            r["nome"]
            for r in db.fetch_all(
                """
                SELECT s.nome FROM barbeiros_servicos bs
                JOIN servicos s ON s.id = bs.servico_id
                WHERE bs.barbeiro_id = ?
                ORDER BY s.ordem, s.id
                """,
                (b["id"],),
            )
        ]
    return rows


def barber_faz_servico(db: Database, barber_id: int, servico_id: int) -> bool:
    return (
        db.fetch_one(
            "SELECT 1 AS ok FROM barbeiros_servicos WHERE barbeiro_id=? AND servico_id=?",
            (barber_id, servico_id),
        )
        is not None
    )


def servicos_ativos(db: Database) -> list:
    rows = db.fetch_all("SELECT * FROM servicos WHERE ativo=1 ORDER BY ordem, id")
    for s in rows:
        try:
            s["fotos"] = json.loads(s.get("fotos") or "[]")
        except (ValueError, TypeError):
            s["fotos"] = []
    return rows


def obter_servico(db: Database, servico_id):
    sid = _int(servico_id)
    return db.fetch_one("SELECT * FROM servicos WHERE id=?", (sid,)) if sid else None


def obter_barber(db: Database, barber_id):
    bid = _int(barber_id)
    return db.fetch_one("SELECT * FROM barbeiros WHERE id=?", (bid,)) if bid else None


def _int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


# --------------------------------------------------------------------------- #
# Horários disponíveis
# --------------------------------------------------------------------------- #


def intervalos_ocupados(db: Database, barber_id: int, data_iso: str) -> list:
    """Intervalos ocupados do barbeiro em uma data (exceto agendamentos cancelados)."""
    rows = db.fetch_all(
        """
        SELECT a.hora AS hora, COALESCE(s.duracao_min, 30) AS duracao
        FROM agendamentos a
        LEFT JOIN servicos s ON s.id = a.servico_id
        WHERE a.barbeiro_id = ? AND a.data = ? AND a.status != 'cancelado'
        """,
        (barber_id, data_iso),
    )
    out = []
    for r in rows:
        inicio = minutos(r["hora"])
        out.append((inicio, inicio + int(r["duracao"] or 30)))
    return out


def barber_availability(db: Database, barber_id: int, dia: date):
    """Disponibilidade do barbeiro neste dia (painel admin).

    Retorna ``(ativo, hora_inicio, hora_fim)``. Data específica tem prioridade
    sobre a semanal; sem registro, ``(True, None, None)``.
    """
    iso = dia.isoformat()
    row = db.fetch_one(
        """
        SELECT ativo, hora_inicio, hora_fim FROM barbeiro_disponibilidade
        WHERE barbeiro_id = ? AND data = ? ORDER BY id DESC LIMIT 1
        """,
        (barber_id, iso),
    )
    if row:
        return (bool(row["ativo"]), row["hora_inicio"] or None, row["hora_fim"] or None)
    row = db.fetch_one(
        """
        SELECT ativo, hora_inicio, hora_fim FROM barbeiro_disponibilidade
        WHERE barbeiro_id = ? AND dia_semana = ? AND data IS NULL ORDER BY id DESC LIMIT 1
        """,
        (barber_id, dia.weekday()),
    )
    if row:
        return (bool(row["ativo"]), row["hora_inicio"] or None, row["hora_fim"] or None)
    return (True, None, None)


def slots_do_barbeiro(db: Database, barber: dict, servico: dict, data_iso: str) -> list:
    """Lista de horários do barbeiro para um serviço em uma data.

    Cada slot é ``{"hora": "09:00", "disponivel": bool, "duracao_min": int}``.
    """
    settings = obter_settings(db)
    dia = date.fromisoformat(data_iso)
    if not dia_ativo(dia, settings):
        return []

    # Disponibilidade por barbeiro e por dia (painel admin): se ele vai poder
    # cortar em algum horário ou não. Data específica > semanal > padrão.
    disponivel_barber, hi, hf = barber_availability(db, barber["id"], dia)
    if not disponivel_barber:
        return []

    open_min = minutos(hi or barber.get("hora_entrada") or settings["horario_abertura"])
    close_min = minutos(hf or barber.get("hora_saida") or settings["horario_fechamento"])
    if close_min <= open_min:
        return []

    duracao = int(servico["duracao_min"])
    ocupados = intervalos_ocupados(db, barber["id"], data_iso)
    pausas = pausas_dia(dia, settings)
    min_advance = int(settings["horario_minimo_adiantamento_minutos"] or 0)
    limite = agora() + timedelta(minutes=min_advance)

    slots = []
    t = open_min
    while t + duracao <= close_min:
        fim = t + duracao
        livre = all(fim <= a or t >= b for a, b in ocupados) and all(
            fim <= ps or t >= pe for ps, pe in pausas
        )
        slot_dt = datetime.combine(dia, time(t // 60, t % 60), tzinfo=agora().tzinfo)
        disponivel = livre and slot_dt >= limite
        slots.append({"hora": fmt_hora(t), "disponivel": disponivel, "duracao_min": duracao})
        t += SLOT_STEP_MIN
    return slots


# --------------------------------------------------------------------------- #
# Agendamentos do cliente
# --------------------------------------------------------------------------- #


def _digits(s) -> str:
    return re.sub(r"\D", "", str(s or ""))


def _validar_email(email: str) -> bool:
    return bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email)) if email else True


def obter_ou_criar_cliente(db: Database, nome: str, telefone: str, whatsapp: str, email: str) -> dict:
    cliente = None
    if telefone:
        cliente = db.fetch_one("SELECT * FROM clientes WHERE telefone=?", (telefone,))
    if cliente is None and email:
        cliente = db.fetch_one("SELECT * FROM clientes WHERE email=?", (email,))
    if cliente is None:
        cliente_id = db.insert(
            "INSERT INTO clientes(nome, telefone, whatsapp, email, criado_em) VALUES(?,?,?,?,?)",
            (nome, telefone, whatsapp, email, iso_now()),
        )
        return db.fetch_one("SELECT * FROM clientes WHERE id=?", (cliente_id,))

    sets, params = [], []
    if nome and not cliente["nome"]:
        sets.append("nome=?"); params.append(nome)
    if telefone and not cliente["telefone"]:
        sets.append("telefone=?"); params.append(telefone)
    if whatsapp and not cliente["whatsapp"]:
        sets.append("whatsapp=?"); params.append(whatsapp)
    if email and not cliente["email"]:
        sets.append("email=?"); params.append(email)
    if sets:
        db.execute("UPDATE clientes SET " + ", ".join(sets) + " WHERE id=?", (*params, cliente["id"]))
    return cliente


def validar_agendamento(db: Database, payload: dict) -> list:
    """Valida o payload do POST /api/agendar; retorna lista de erros."""
    settings = obter_settings(db)
    errors = []

    nome = str(payload.get("nome", "")).strip()
    telefone = _digits(payload.get("telefone", ""))
    whatsapp = _digits(payload.get("whatsapp") or payload.get("telefone", ""))
    email = str(payload.get("email", "")).strip()
    observacao = str(payload.get("observacao", "")).strip()[:280]

    servico_id = _int(payload.get("servico_id"))
    barber_id = _int(payload.get("barbeiro_id"))
    data = str(payload.get("data", "")).strip()
    hora = str(payload.get("hora", "")).strip()

    servico = obter_servico(db, servico_id)
    if servico is None or not servico["ativo"]:
        errors.append("Escolha um serviço válido.")
    barber = obter_barber(db, barber_id)
    if barber is None or not barber["ativo"]:
        errors.append("Escolha um barbeiro válido.")
    elif servico and not barber_faz_servico(db, barber["id"], servico["id"]):
        errors.append("Esse barbeiro não realiza esse serviço.")

    if len(nome) < 2:
        errors.append("Informe seu nome completo.")
    if len(telefone) not in (10, 11):
        errors.append("Informe um telefone válido (com DDD).")
    if not _validar_email(email):
        errors.append("Informe um e-mail válido.")

    dia = None
    try:
        dia = date.fromisoformat(data)
    except ValueError:
        errors.append("Informe uma data válida.")

    if dia is not None:
        if not dia_ativo(dia, settings):
            errors.append("O dia escolhido não está aberto para agendamentos.")
        else:
            hoje = dia_hoje()
            if dia < hoje:
                errors.append("Data inválida: escolha um dia igual ou posterior ao de hoje.")
            else:
                limite = settings["limite_futuros_dias"]
                if limite and dia > hoje + timedelta(days=limite):
                    errors.append(
                        f"Podemos agendar até {(hoje + timedelta(days=limite)).isoformat()}."
                    )

    if servico and barber and dia is not None:
        slots = slots_do_barbeiro(db, barber, servico, dia.isoformat())
        escolhido = next((s for s in slots if s["hora"] == hora), None)
        if escolhido is None:
            errors.append("Escolha um horário disponível.")
        elif not escolhido["disponivel"]:
            errors.append("Esse horário não está mais disponível. Escolha outro.")
    return errors


def agendar(db: Database, payload: dict):
    """Valida e cria o agendamento. Retorna (agendamento_ou_None, erros)."""
    errors = validar_agendamento(db, payload)
    if errors:
        return None, errors

    servico = obter_servico(db, _int(payload.get("servico_id")))
    barber = obter_barber(db, _int(payload.get("barbeiro_id")))
    dia = date.fromisoformat(str(payload.get("data", "")))
    cliente = obter_ou_criar_cliente(
        db,
        str(payload.get("nome", "")).strip(),
        _digits(payload.get("telefone", "")),
        _digits(payload.get("whatsapp") or payload.get("telefone", "")),
        str(payload.get("email", "")).strip(),
    )
    ag_id = db.insert(
        """
        INSERT INTO agendamentos(cliente_id, nome, telefone, whatsapp, email,
                                 servico_id, barbeiro_id, data, hora, status, observacao, criado_em, confirmado_em)
        VALUES(?,?,?,?,?,?,?,?,?, 'confirmado', ?, ?, ?)
        """,
        (
            cliente["id"],
            str(payload.get("nome", "")).strip(),
            _digits(payload.get("telefone", "")),
            _digits(payload.get("whatsapp") or payload.get("telefone", "")),
            str(payload.get("email", "")).strip(),
            servico["id"],
            barber["id"],
            dia.isoformat(),
            str(payload.get("hora", "")).strip(),
            str(payload.get("observacao", "")).strip()[:280],
            iso_now(),
            iso_now(),
        ),
    )
    ag = db.fetch_one("SELECT * FROM agendamentos WHERE id=?", (ag_id,))
    db.execute("UPDATE clientes SET ultimo_status='confirmado' WHERE id=?", (cliente["id"],))

    # Notificações: painel do admin, e-mail/WhatsApp do cliente quando configurado.
    from notifications import notificar_cliente, notificar_novo_agendamento

    notificar_novo_agendamento(db, ag, servico["nome"], barber["nome"])
    notificar_cliente(db, serializar_ag(db, ag), "confirmacao")
    return ag, []


def cancelar_cliente(db: Database, ag_id: int):
    """Cancela um agendamento pelo cliente (usado também pelo painel do cliente)."""
    settings = obter_settings(db)
    ag = db.fetch_one("SELECT * FROM agendamentos WHERE id=?", (ag_id,))
    if not ag:
        return False, "Agendamento não encontrado."
    if ag["status"] in ("cancelado", "concluido"):
        return False, "Este agendamento já está cancelado ou concluído."

    inicio = datetime.combine(date.fromisoformat(ag["data"]), time.fromisoformat(ag["hora"]), tzinfo=agora().tzinfo)
    if inicio <= agora():
        return False, "Não é mais possível cancelar: a data e o horário já passaram."
    deadline = int(settings["horario_cancelamento_antes_minutos"] or 0)
    if deadline and inicio <= agora() + timedelta(minutes=deadline):
        return False, f"Não é mais possível cancelar: é preciso cancelar pelo menos {deadline} minutos antes do início."

    db.execute("UPDATE agendamentos SET status='cancelado', cancelado_em=? WHERE id=?", (iso_now(), ag_id))
    from notifications import notificar_cancelamento

    notificar_cancelamento(db, serializar_ag(db, ag))
    return True, "Agendamento cancelado com sucesso."


def acao_admin(db: Database, ag_id: int, acao: str):
    """Ações de confirmar/recusar/cancelar/concluir pelo painel administrativo."""
    ag = db.fetch_one("SELECT * FROM agendamentos WHERE id=?", (ag_id,))
    if not ag:
        return False, "Agendamento não encontrado."

    msgs = {
        "confirmar": ("confirmado", "Agendamento confirmado."),
        "recusar": ("recusado", "Agendamento recusado."),
        "cancelar": ("cancelado", "Agendamento cancelado."),
        "concluir": ("concluido", "Agendamento marcado como concluído."),
    }
    entry = _ACOES_ADMIN.get(acao)
    if entry is None:
        return False, "Ação inválida."
    new_status, allowed_from = entry
    if ag["status"] not in allowed_from:
        return False, msgs[acao][1] + " (não é possível aplicar agora.)"
    ts_col = {"confirmado": "confirmado_em", "cancelado": "cancelado_em", "concluido": "concluido_em"}.get(new_status)
    if ts_col:
        db.execute(f"UPDATE agendamentos SET status=?, {ts_col}=? WHERE id=?", (new_status, iso_now(), ag_id))
    else:
        db.execute("UPDATE agendamentos SET status=? WHERE id=?", (new_status, ag_id))
    return True, msgs[acao][1]


# --------------------------------------------------------------------------- #
# Métricas e gráficos
# --------------------------------------------------------------------------- #


def _soma_faturamento(db: Database, where: str, params) -> float:
    row = db.fetch_one(
        f"""
        SELECT COALESCE(SUM(s.preco), 0) AS v
        FROM agendamentos a JOIN servicos s ON s.id = a.servico_id
        WHERE a.status IN ('confirmado', 'pendente') AND {where}
        """,
        params,
    )
    try:
        return float(row["v"] or 0)
    except (TypeError, ValueError):
        return 0.0


def dashboard_stats(db: Database, settings: dict) -> dict:
    ags = db.fetch_all("SELECT * FROM agendamentos")
    hoje_iso = dia_hoje().isoformat()
    fim_semana = (dia_hoje() + timedelta(days=6)).isoformat()

    proximos = [a for a in ags if a["status"] != "cancelado" and a["data"] >= hoje_iso]
    proximos = sorted(proximos, key=lambda a: (a["data"], a["hora"]))[:5]

    return {
        "agendamentos_hoje": sum(1 for a in ags if a["data"] == hoje_iso and a["status"] != "cancelado"),
        "proximos": len(proximos),
        "proximos_lista": [serializar_ag(db, a) for a in proximos],
        "pendentes": sum(1 for a in ags if a["status"] == "pendente"),
        "confirmados": sum(1 for a in ags if a["status"] == "confirmado"),
        "recusados": sum(1 for a in ags if a["status"] == "recusado"),
        "cancelados": sum(1 for a in ags if a["status"] == "cancelado"),
        "concluidos": sum(1 for a in ags if a["status"] == "concluido"),
        "clientes_total": db.fetch_one("SELECT COUNT(*) AS c FROM clientes")["c"],
        "faturamento_estimado_hoje": round(_soma_faturamento(db, "a.data = ?", (hoje_iso,)), 2),
        "faturamento_semana": round(
            _soma_faturamento(db, "a.data BETWEEN ? AND ?", (hoje_iso, fim_semana)), 2
        ),
        "barbeiros_ativos": db.fetch_one("SELECT COUNT(*) AS c FROM barbeiros WHERE ativo=1")["c"],
        "total_agendamentos": len(ags),
    }


def grafico_agendamentos_por_dia(db: Database, dias: int = 7) -> list:
    hoje = dia_hoje()
    out = []
    for i in range(dias - 1, -1, -1):
        d = (hoje - timedelta(days=i)).isoformat()
        c = db.fetch_one(
            "SELECT COUNT(*) AS c FROM agendamentos WHERE data = ? AND status != 'cancelado'", (d,)
        )["c"]
        out.append((d, c))
    return out


def grafico_status(db: Database) -> list:
    rows = db.fetch_all("SELECT status, COUNT(*) AS c FROM agendamentos GROUP BY status")
    return [(r["status"], r["c"]) for r in rows]


def grafico_clientes_mes(db: Database) -> list:
    contar = {}
    for r in db.fetch_all("SELECT criado_em FROM clientes ORDER BY criado_em DESC LIMIT 200"):
        mes = str(r["criado_em"])[:7]
        contar[mes] = contar.get(mes, 0) + 1
    return sorted(contar.items(), reverse=True)[:6]


def serializar_ag(db: Database, ag: dict) -> dict:
    servico = db.fetch_one("SELECT nome, preco FROM servicos WHERE id=?", (ag["servico_id"],))
    barber = db.fetch_one("SELECT nome FROM barbeiros WHERE id=?", (ag["barbeiro_id"],))
    cliente = (
        db.fetch_one("SELECT nome FROM clientes WHERE id=?", (ag["cliente_id"],)) if ag.get("cliente_id") else None
    )
    return {
        "id": ag["id"],
        "cliente_id": ag.get("cliente_id"),
        "nome": ag["nome"],
        "telefone": ag["telefone"],
        "whatsapp": ag["whatsapp"],
        "email": ag.get("email", ""),
        "servico": servico["nome"] if servico else "",
        "preco": float(servico["preco"]) if servico else 0.0,
        "barbeiro": barber["nome"] if barber else "",
        "data": ag["data"],
        "hora": ag["hora"],
        "status": ag["status"],
        "observacao": ag.get("observacao", ""),
        "criado_em": ag["criado_em"],
        "confirmado_em": ag.get("confirmado_em"),
        "cliente": cliente["nome"] if cliente else "",
    }


def validar_config(config: dict) -> list:
    """Valida as configurações de horário editadas no painel do admin."""
    erros = []
    for d in config.get("dias_funcionamento") or []:
        if not isinstance(d, int) or not 0 <= d <= 6:
            erros.append("Dias da semana inválidos (0=Seg .. 6=Dom).")
            break
    for chave_hora in ("horario_abertura", "horario_fechamento"):
        if not re.fullmatch(r"\d{1,2}:\d{2}", str(config.get(chave_hora) or "")):
            erros.append(f"Formato de horário inválido: {chave_hora}.")
    for p in config.get("pausas") or []:
        if not p.get("inicio") or not p.get("fim"):
            erros.append("As pausas precisam de um início e um fim.")
    for f in config.get("feriados") or []:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(f.get("data") or "")):
            erros.append("Feriados precisam de data válida (YYYY-MM-DD).")
    for f in config.get("datas_bloqueadas") or []:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(f.get("data") or "")):
            erros.append("Datas bloqueadas precisam de data válida (YYYY-MM-DD).")
    for chave_int in (
        "horario_minimo_adiantamento_minutos",
        "limite_futuros_dias",
        "horario_cancelamento_antes_minutos",
    ):
        try:
            if int(config.get(chave_int) or 0) < 0:
                erros.append(f"{chave_int} não pode ser negativo.")
        except (TypeError, ValueError):
            erros.append(f"{chave_int} precisa ser um número inteiro.")
    return erros


def normalizar_config(config: dict) -> dict:
    out = dict(config)
    out["dias_funcionamento"] = sorted({int(d) for d in out.get("dias_funcionamento") or []})
    out["pausas"] = [p for p in out.get("pausas") or [] if p.get("inicio") and p.get("fim")]
    out["feriados"] = [f for f in out.get("feriados") or [] if f.get("data")]
    out["datas_bloqueadas"] = [f for f in out.get("datas_bloqueadas") or [] if f.get("data")]
    for chave_int in (
        "horario_minimo_adiantamento_minutos",
        "limite_futuros_dias",
        "horario_cancelamento_antes_minutos",
    ):
        try:
            out[chave_int] = int(out.get(chave_int) or 0)
        except (TypeError, ValueError):
            out[chave_int] = 0
    return out
