"""Seed: dados reais do site antigo (ClickBarber — B&L Barbershop).

Fonte: ``https://clickbarber.com.br/bl-barbershop`` + API pública
``/api/v1/companies/bl-barbershop`` + ``/barbers`` + ``/services``.

Não são dados fictícios: são os dados reais do site antigo (empresa, barbeiros
e catálogo de serviços com preços e durações).

Execução: ``python seed.py``
"""

from __future__ import annotations

import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

# --------------------------------------------------------------------------- #
# Dados reais do site antigo
# --------------------------------------------------------------------------- #

EMPRESA = {
    "nome": "B&L Barbershop",
    "slug": "bl-barbershop",
    "descricao": (
        "Seja bem vindo a B&L Barbershop, uma barbearia seria para pessoas "
        "exigentes com ótimos profissionais e um atendimento personalizado, "
        "então não perca tempo e já deixe seu horário marcado !!!!"
    ),
    "endereco": "Rua bela sicília 167",
    "cidade": "Araguaína",
    "estado": "TO",
    "telefone": "63992403056",
    "timezone": "America/Sao_Paulo",
    "booking_background_color": "#030303",
    "booking_primary_color": "#eff0f0",
    "min_booking_advance": 15,
}

BARBEIROS = [
    {
        "nome": "Gabriel Marques",
        "foto_url": "https://whatsagenda.s3.sa-east-1.amazonaws.com/barbers/bHjjQDqpBn0bWxW16gqjcWNGmvs3a6sK0ck6IcQH.jpg",
        "foto_local": "img/barbeiros/barber_gabriel.jpg",
    },
    {
        "nome": "Bruno Oliveira",
        "foto_url": "https://whatsagenda.s3.sa-east-1.amazonaws.com/barbers/GC8mHacbXKd13PSSlOVXrd4RVYrtPx4gZ4ontW2U.jpg",
        "foto_local": "img/barbeiros/barber_bruno.jpg",
    },
    {
        "nome": "Pedro Oliveira",
        "foto_url": "https://whatsagenda.s3.sa-east-1.amazonaws.com/barbers/jZeEUPmKCZqnQ2JfgOKPE6vKlt4jVw9837UyCOHe.jpg",
        "foto_local": "img/barbeiros/barber_pedro.jpg",
    },
]

SERVICOS = [
    {"id": 8717, "nome": "Barba", "descricao": "Esse serviço já inclui pezinho do cabelo !!!",
     "preco": 35.0, "duracao_min": 30, "imagem_url": "https://whatsagenda.s3.sa-east-1.amazonaws.com/services/brWR3alnnlkNpDwjbnXikBpQRYlY2TRFJ9HzNBSf.jpg"},
    {"id": 8716, "nome": "Corte", "descricao": "Esse serviço já inclui peteado e lavagem do cabelo com exigência do cliente",
     "preco": 35.0, "duracao_min": 30, "imagem_url": "https://whatsagenda.s3.sa-east-1.amazonaws.com/services/DaD95yeT8dE2sil2n8sl6Tmo5B2wtErQtk37mFCN.jpg"},
    {"id": 8718, "nome": "Corte Kids", "descricao": "Serviço inclui peteado e lavagem de cabelo com exigência do cliente",
     "preco": 35.0, "duracao_min": 30, "imagem_url": "https://whatsagenda.s3.sa-east-1.amazonaws.com/services/WnuzOoe7ocTg4DkrhhGovyd5xP9YxloyxxOSX8mj.jpg"},
    {"id": 8719, "nome": "Pezinho", "descricao": None, "preco": 15.0, "duracao_min": 10,
     "imagem_url": "https://whatsagenda.s3.sa-east-1.amazonaws.com/services/HIlXhiYWUOpAmLAj5O01NXnSZjU8vMH0z2tCGfdR.webp"},
    {"id": 8720, "nome": "Combo Corte+Barba", "descricao": None, "preco": 60.0, "duracao_min": 45,
     "imagem_url": "https://whatsagenda.s3.sa-east-1.amazonaws.com/services/0HqDNc6Kx2UgPAp5CoHbmU5MoGEB1xRSXmmSoL90.jpg"},
    {"id": 8721, "nome": "Alisamento Americano + Hidratação", "descricao": None, "preco": 55.0, "duracao_min": 30,
     "imagem_url": "https://whatsagenda.s3.sa-east-1.amazonaws.com/services/9UgYbYeNH11bCF7HxCH8Mrwnejsf21yHoUBCKiVr.webp"},
    {"id": 8722, "nome": "Corte+Barba+sobrancelha navalhada", "descricao": None, "preco": 75.0, "duracao_min": 60,
     "imagem_url": "https://whatsagenda.s3.sa-east-1.amazonaws.com/services/5oFq6S7v9WFILYZptcDzCA7GYCpMqKnKYJ0xnFRE.jpg"},
    {"id": 8723, "nome": "Corte+Sobrancelha Navalhada", "descricao": None, "preco": 50.0, "duracao_min": 45,
     "imagem_url": "https://whatsagenda.s3.sa-east-1.amazonaws.com/services/zwS7BqJKM8yDJPHVvXPoLwBmxS28RHw8Zj4vjBty.jpg"},
    {"id": 8724, "nome": "depilação de ouvido", "descricao": None, "preco": 20.0, "duracao_min": 15,
     "imagem_url": "https://whatsagenda.s3.sa-east-1.amazonaws.com/services/48J7WoTTDGA1mRDtoW9yghFPeEQnnKmFtFLl1D5d.webp"},
    {"id": 8725, "nome": "Depilação de Nariz", "descricao": None, "preco": 20.0, "duracao_min": 15,
     "imagem_url": "https://whatsagenda.s3.sa-east-1.amazonaws.com/services/py9yLSRvqaXvS522gxwvcw0uUjPuQxTlbmBrpq1V.jpg"},
    {"id": 8726, "nome": "Alisamento Sfera", "descricao": None, "preco": 40.0, "duracao_min": 30,
     "imagem_url": "https://whatsagenda.s3.sa-east-1.amazonaws.com/services/D8vkiI8TRBdCQnn6Y24kwTH9NCMbWl9HyACEGVDL.jpg"},
    {"id": 8731, "nome": "Depilação de ouvido+nariz", "descricao": None, "preco": 35.0, "duracao_min": 30,
     "imagem_url": "https://whatsagenda.s3.sa-east-1.amazonaws.com/services/Th26Z42XZNp0tsn6JiGD3bxSB5pTeE0QSZdauOiT.webp"},
    {"id": 8732, "nome": "Botox Capilar", "descricao": None, "preco": 70.0, "duracao_min": 60,
     "imagem_url": "https://whatsagenda.s3.sa-east-1.amazonaws.com/services/AaHxYhI6XBXblia2upGgoAOSotoUhQbCQmtvS2VV.jpg"},
    {"id": 8733, "nome": "Selagem", "descricao": None, "preco": 70.0, "duracao_min": 60,
     "imagem_url": "https://whatsagenda.s3.sa-east-1.amazonaws.com/services/RaygLd8taGxD0t5jggCVpBZ6pkQ2Gd5lsbuMIOVX.jpg"},
    {"id": 8739, "nome": "Sobrancelha navalhada", "descricao": None, "preco": 15.0, "duracao_min": 10,
     "imagem_url": "https://whatsagenda.s3.sa-east-1.amazonaws.com/services/ELKt4im5X2An5QPAKw4V6WZOHWQRbz5YS6po2FPG.jpg"},
    {"id": 8740, "nome": "Pigmentação cabelo", "descricao": None, "preco": 20.0, "duracao_min": 20,
     "imagem_url": "https://whatsagenda.s3.sa-east-1.amazonaws.com/services/SvZtEP4LpTYgnT453u4uAYtJGrBpHJoauMiNdaqf.jpg"},
    {"id": 8741, "nome": "Pigmentação de barba", "descricao": None, "preco": 20.0, "duracao_min": 15,
     "imagem_url": "https://whatsagenda.s3.sa-east-1.amazonaws.com/services/ksXVcXTHJyQdRBr00IWY18eiv2qGor3EHMKmdfkq.jpg"},
    {"id": 8746, "nome": "Hidratação", "descricao": None, "preco": 15.0, "duracao_min": 10,
     "imagem_url": "https://whatsagenda.s3.sa-east-1.amazonaws.com/services/3WnDgTvVFBXEnZjf5lbd4utAV9iiSylhTYh6TVim.jpg"},
]

# Horário de funcionamento padrão (o site antigo não expõe publicamente;
# ajustável no painel administrativo).
DEFAULT_SETTINGS = {
    "dias_funcionamento": [0, 1, 2, 3, 4, 5],  # Seg..Sáb
    "horario_abertura": "08:00",
    "horario_fechamento": "20:00",
    "horario_minimo_adiantamento_minutos": 15,
}


# --------------------------------------------------------------------------- #
# Seed
# --------------------------------------------------------------------------- #


def seed(db) -> dict:
    from db import iso_now

    resumo = {"servicos_inseridos": 0, "barbeiros_inseridos": 0}

    # Serviços (não sobrescreve o que o admin editou; só insere se faltar)
    for ordem, s in enumerate(SERVICOS):
        ext = (s["imagem_url"].rsplit(".", 1)[-1].lower() if s["imagem_url"] else "jpg")
        foto_local = f"img/servicos/servico_{s['id']}.{ext}"
        destino = BASE_DIR / "static" / foto_local
        fotos = [foto_local] if destino.exists() else []
        existing = db.fetch_one("SELECT id, fotos FROM servicos WHERE nome=?", (s["nome"],))
        if existing:
            # Se já existe e está sem foto, preenche quando o arquivo local existe.
            if not json.loads(existing["fotos"] or "[]") and destino.exists():
                db.execute(
                    "UPDATE servicos SET fotos=? WHERE id=?",
                    (json.dumps(fotos, ensure_ascii=False), existing["id"]),
                )
            continue
        db.insert(
            """
            INSERT INTO servicos(nome, descricao, preco, duracao_min, ativo, ordem, fotos)
            VALUES(?,?,?,?,1,?,?)
            """,
            (
                s["nome"],
                s["descricao"] or "",
                s["preco"],
                s["duracao_min"],
                ordem,
                json.dumps(fotos, ensure_ascii=False),
            ),
        )
        resumo["servicos_inseridos"] += 1

    # Barbeiros
    for ordem, b in enumerate(BARBEIROS):
        existing = db.fetch_one("SELECT id, foto FROM barbeiros WHERE nome=?", (b["nome"],))
        if existing:
            # Se já existe e está sem foto, preenche quando o arquivo local existe.
            if not json.loads(existing["foto"] or "[]") and (BASE_DIR / "static" / b["foto_local"]).exists():
                db.execute(
                    "UPDATE barbeiros SET foto=? WHERE id=?",
                    (json.dumps([b["foto_local"]], ensure_ascii=False), existing["id"]),
                )
            continue
        fotos = []
        if (BASE_DIR / "static" / b["foto_local"]).exists():
            fotos = [b["foto_local"]]
        barber_id = db.insert(
            """
            INSERT INTO barbeiros(nome, descricao, foto, ativo, hora_entrada, hora_saida, ordem, criado_em)
            VALUES(?,?,?,1,'','',?,?)
            """,
            (b["nome"], "", json.dumps(fotos, ensure_ascii=False), ordem, iso_now()),
        )
        # Cada barbeiro realiza todos os serviços (catálogo do site antigo).
        for s in db.fetch_all("SELECT id FROM servicos"):
            db.execute(
                "INSERT INTO barbeiros_servicos(barbeiro_id, servico_id) VALUES(?,?)",
                (barber_id, s["id"]),
            )
        resumo["barbeiros_inseridos"] += 1

    # Configurações (só insere se ainda não existem)
    from db import set_setting

    for chave, valor in DEFAULT_SETTINGS.items():
        if db.fetch_one("SELECT 1 AS x FROM config WHERE chave=?", (chave,)) is None:
            set_setting(db, chave, valor)

    return resumo


def main() -> None:
    from db import connect, init_schema

    db = connect()
    try:
        init_schema(db)
        resumo = seed(db)
        print("Seed OK:", json.dumps(resumo, ensure_ascii=False))
    finally:
        db.close()


if __name__ == "__main__":
    main()
