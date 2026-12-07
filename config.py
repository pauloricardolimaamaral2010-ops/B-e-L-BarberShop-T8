"""Dados e configurações fixas do B&L Barbershop.

Os dados de identidade foram preservados do site antigo (ClickBarber,
``https://clickbarber.com.br/bl-barbershop``).
"""

from __future__ import annotations

# --- Identidade visual (conservada do site antigo) --------------------------
NOME_EST = "B&L Barbershop"
ASSINATURA = "Barbearia Premium"
DESCRICAO = (
    "Seja bem vindo a B&L Barbershop, uma barbearia seria para pessoas "
    "exigentes com ótimos profissionais e um atendimento personalizado, "
    "então não perca tempo e já deixe seu horário marcado !!!!"
)
ENDERECO = "Rua bela sicília 167"
CIDADE = "Araguaína"
ESTADO = "TO"
TELEFONE = "63992403056"
WHATSAPP_LINK = "https://wa.me/5563992403056"

# --- Cores da identidade (do site antigo) -----------------------------------
COR_FUNDO = "#030303"
COR_TEXTO_PRIMARIO = "#eff0f0"
COR_MUTED = "#8a8a8a"
COR_BARRA = "#eff0f0"
COR_WHATSAPP = "#25D366"
COR_ACENTO = "#10b981"

# --- Tipografia --------------------------------------------------------------
FONTE_CORPO = "Inter, 'Segoe UI', system-ui, sans-serif"
FONTE_TITULOS = "Poppins, Inter, system-ui, sans-serif"

from datetime import timedelta
from urllib.parse import quote

FUSO = timedelta(hours=-3)  # America/Sao_Paulo (Araguaína, TO)

GOOGLE_MAPS_URL = (
    "https://www.google.com/maps/search/?api=1&query="
    + quote(f"{ENDERECO} {CIDADE} {ESTADO}")
)

MESES_BR = [
    "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
]

# --- Conversão de dinheiro ---------------------------------------------------
def format_money(valor) -> str:
    try:
        v = float(valor or 0)
    except (TypeError, ValueError):
        v = 0.0
    s = f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {s}"


def digits(texto) -> str:
    import re

    return re.sub(r"\D", "", str(texto or ""))
