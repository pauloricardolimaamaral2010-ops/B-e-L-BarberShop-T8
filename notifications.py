"""Notificações do sistema do B&L Barbershop.

1. Painel do admin: registra notificação no banco de dados (sempre funciona).
2. E-mail: via SMTP quando ``MAIL_SMTP_*`` estiverem configurados.
3. WhatsApp: via Twilio quando ``TWILIO_*`` estiverem configurados.

Notificações para o administrador (novo agendamento / cancelamento):
- painel sempre;
- e-mail ao admin se ``ADMIN_EMAIL`` (+ SMTP) estiver configurado;
- WhatsApp ao admin se ``ADMIN_WHATSAPP`` (+ Twilio) estiver configurado.

Confirmação ao cliente: painel + e-mail ao cliente se SMTP + e-mail informado;
WhatsApp ao cliente se Twilio + telefone informado.

Nada é enviado antes de ser configurado: **não há integração simulada**.
"""

from __future__ import annotations

import base64
import logging
import os
import smtplib
import urllib.parse
import urllib.request
from email.message import EmailMessage

from db import Database, agora

log = logging.getLogger("notificacoes")


def criar_notificacao(db: Database, tipo: str, mensagem: str) -> int:
    return db.insert(
        "INSERT INTO notificacoes(tipo, mensagem, lida, criada_em) VALUES(?,?,0,?)",
        (tipo, mensagem, agora().isoformat(timespec="seconds")),
    )


def notificar_novo_agendamento(db: Database, ag: dict, servico_nome: str, barber_nome: str) -> None:
    """Notifica o administrador de um novo agendamento (não notifica o cliente)."""
    try:
        mensagem = (
            f"Novo agendamento: {ag['nome']} — {servico_nome} — "
            f"{ag['data']} {ag['hora']} — {barber_nome}"
        )
        criar_notificacao(db, "agendamento", mensagem)
        log.info("notificação de agendamento registrada: %s", mensagem)
    except Exception as exc:  # pragma: no cover
        log.warning("falha ao registrar notificação: %s", exc)
        return

    # E-mail/WhatsApp ao administrador quando configurados (nunca simulado).
    admin_email = os.environ.get("ADMIN_EMAIL")
    admin_wpp = os.environ.get("ADMIN_WHATSAPP")
    if admin_email:
        enviar_email(db, admin_email, f"Novo agendamento — {servico_nome} — {ag['data']} {ag['hora']}",
                     mensagem, tipo="admin")
    if admin_wpp:
        enviar_whatsapp(db, admin_wpp, mensagem)


def notificar_cliente(db: Database, ag: dict, acao: str) -> None:
    """Confirmação ao cliente por e-mail/WhatsApp quando configurado."""
    if acao != "confirmacao":
        return
    detalhe = f"{ag['nome']} — {ag['servico']} — {ag['data']} {ag['hora']}"
    enviar_email(
        db,
        ag.get("email") or None,
        f"Seu agendamento foi confirmado — {ag['servico']} — {ag['data']} {ag['hora']}",
        "Confirmação de agendamento no B&L Barbershop:\n\n" + detalhe + "\n\nApresente este horário.",
        tipo="confirmacao",
    )
    enviar_whatsapp(
        db,
        ag.get("whatsapp") or ag.get("telefone") or None,
        "*Seu agendamento foi confirmado!*\n" + detalhe + "\n\nApresente este horário.",
    )


def notificar_cancelamento(db: Database, ag: dict) -> None:
    detalhe = f"{ag['nome']} — {ag['servico']} — {ag['data']} {ag['hora']}"
    # admin em painel
    try:
        criar_notificacao(db, "cancelamento", "Agendamento cancelado: " + detalhe)
    except Exception as exc:  # pragma: no cover
        log.warning("falha ao registrar notificação: %s", exc)
    # cliente
    enviar_email(
        db,
        ag.get("email") or None,
        f"Agendamento cancelado — {ag['servico']} — {ag['data']} {ag['hora']}",
        "Seu agendamento foi cancelado no B&L Barbershop:\n\n" + detalhe,
        tipo="cancelamento",
    )
    enviar_whatsapp(
        db,
        ag.get("whatsapp") or ag.get("telefone") or None,
        "*Agendamento cancelado*\n" + detalhe,
    )


# --------------------------------------------------------------------------- #
# E-mail (SMTP real)
# --------------------------------------------------------------------------- #


def enviar_email(db: Database, to: str | None, assunto: str, corpo: str, tipo: str = "") -> bool:
    host = os.environ.get("MAIL_SMTP_HOST")
    if not host or not to:
        return False
    try:
        port = int(os.environ.get("MAIL_SMTP_PORT", "465"))
    except ValueError:
        port = 465
    user = os.environ.get("MAIL_SMTP_USER")
    password = os.environ.get("MAIL_SMTP_PASSWORD")
    from_addr = os.environ.get("MAIL_FROM", "agendamentos@blbarbershop.local")
    msg = EmailMessage()
    msg["From"] = from_addr
    msg["To"] = to
    msg["Subject"] = assunto
    msg.set_content(corpo)
    try:
        import ssl

        context = ssl.create_default_context()
        if port == 587:
            with smtplib.SMTP(host, port, timeout=20) as smtp:
                smtp.starttls(context=context)
                if user and password:
                    smtp.login(user, password)
                smtp.send_message(msg)
        else:
            with smtplib.SMTP_SSL(host, port, timeout=20, context=context) as smtp:
                if user and password:
                    smtp.login(user, password)
                smtp.send_message(msg)
        log.info("e-mail enviado para %s", to)
        return True
    except Exception as exc:
        log.warning("e-mail não enviado para %s: %s", to, exc)
        return False


# --------------------------------------------------------------------------- #
# WhatsApp (Twilio, API real)
# --------------------------------------------------------------------------- #


def _normalize_wpp(to: str | None) -> str | None:
    s = str(to or "").strip()
    if s.lower().startswith("whatsapp:"):
        s = s.split(":", 1)[1].strip()
    d = "".join(ch for ch in s if ch.isdigit())
    if not d:
        return None
    if len(d) in (10, 11):
        d = "55" + d  # número brasileiro local -> E.164
    if not d.startswith("+"):
        d = "+" + d
    return d


def enviar_whatsapp(db: Database, to: str | None, corpo: str) -> bool:
    sid = os.environ.get("TWILIO_ACCOUNT_SID")
    token = os.environ.get("TWILIO_AUTH_TOKEN")
    from_number = os.environ.get("TWILIO_WHATSAPP_FROM")
    numero = _normalize_wpp(to)
    if not sid or not token or not from_number or not numero:
        return False
    url = f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"
    data = urllib.parse.urlencode(
        {
            "To": "whatsapp:" + numero,
            "From": from_number,
            "Body": corpo,
        }
    ).encode()
    auth = base64.b64encode(f"{sid}:{token}".encode()).decode()
    req = urllib.request.Request(url, data=data, headers={"Authorization": f"Basic {auth}"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            ok = resp.status in (200, 201)
        if ok:
            log.info("whatsapp enviado para %s", numero)
        return ok
    except Exception as exc:
        log.warning("whatsapp não enviado para %s: %s", numero, exc)
        return False
