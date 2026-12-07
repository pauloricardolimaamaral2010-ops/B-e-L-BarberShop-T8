"""Baixa fotografias e imagens do site antigo (ClickBarber / B&L Barbershop).

Salva em ``static/img/``. Depois, rode ``python seed.py`` para vincular as
imagens baixadas aos registros (serviços e barbeiros).

Execução: ``python baixar_imagens.py``
"""

from __future__ import annotations

import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
OUT = BASE_DIR / "static" / "img"

S3_HOLDING_FAVICON = "https://whatsagenda.s3.sa-east-1.amazonaws.com/holdings/favicon/kw5cPkFlJvtca10zt8coyKSdqASWR5pu5ih9dweV.png"
COMPANY_LOGO_URL = "https://whatsagenda.s3.sa-east-1.amazonaws.com/companies/Q7bWSFuBh19MoR1z6ph1g4e30BSzzUOeCya6SyN6.png"
COMPANY_HEADER_URL = "https://whatsagenda.s3.sa-east-1.amazonaws.com/companies/GwSQ15igk4tVOqw6sSVVN6LQLYBdjgZ3Chq6KNRj.png"

TIMEOUT = 30


def fetch_bytes(url: str):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            data = resp.read()
            if resp.status != 200 or not data:
                return None
            return data
    except Exception as e:
        print("  ! falhou:", url, e)
        return None


def salvar(destino: Path, url: str) -> bool:
    data = fetch_bytes(url)
    if data is None:
        return False
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(data)
    print("  ok:", destino, len(data), "bytes")
    return True


def main() -> None:
    from seed import BARBEIROS, SERVICOS

    print("Download de imagens do site antigo…")

    # Identidade visual
    salvar(OUT / "logo.png", COMPANY_LOGO_URL)
    salvar(OUT / "banner.png", COMPANY_HEADER_URL)
    salvar(OUT / "favicon.png", S3_HOLDING_FAVICON)

    # Barbeiros
    for b in BARBEIROS:
        url = b.get("foto_url")
        if not url:
            continue
        salvar(BASE_DIR / "static" / b["foto_local"], url)

    # Serviços
    for s in SERVICOS:
        url = s.get("imagem_url")
        if not url:
            continue
        ext = url.rsplit(".", 1)[-1].lower() if "." in url else "jpg"
        destino = OUT / "servicos" / f"servico_{s['id']}.{ext}"
        salvar(destino, url)

    print("Concluído.")


if __name__ == "__main__":
    main()
