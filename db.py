"""Camada de banco de dados do B&L Barbershop.

Motores suportados:

- SQLite (padrão local): ``instance/bl-barbershop.db``
- PostgreSQL (Render): através da variável ``DATABASE_URL``

Usa placeholders ``?``; para PostgreSQL os ``?`` são convertidos para ``%s``.
"""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
INSTANCE_DIR = BASE_DIR / "instance"
DB_PATH = INSTANCE_DIR / "bl-barbershop.db"
DATABASE_URL = os.environ.get("DATABASE_URL")

FUSO = timezone(timedelta(hours=-3))  # America/Sao_Paulo (Araguaína, TO)

# Passo de horários no painel de agendamento do cliente (minutos).
SLOT_STEP_MIN = 15

# Horário de funcionamento padrão da barbearia (pode ser alterado no painel).
DEFAULT_SETTINGS = {
    # Dias ativos da semana: 0=Seg .. 6=Dom (0..6). Sábado=5, Domingo=6.
    "dias_funcionamento": [0, 1, 2, 3, 4, 5],
    "horario_abertura": "08:00",
    "horario_fechamento": "20:00",
    # Pausas diárias: [{"inicio": "12:00", "fim": "13:00"}]
    "pausas": [],
    # Feriados: [{"data": "2026-12-25", "descricao": "Natal"}]
    "feriados": [],
    # Datas bloqueadas: [{"data": "2027-01-01", "descricao": "Folga"}]
    "datas_bloqueadas": [],
    # Mínimo de antecedência mínima para agendar, em minutos.
    "horario_minimo_adiantamento_minutos": 15,
    # Limite de dias futuros a partir de hoje (0 = sem limite).
    "limite_futuros_dias": 30,
    # Antes de quantos minutos antes do início o cliente pode cancelar
    # (0 = pode cancelar até o horário de início).
    "horario_cancelamento_antes_minutos": 0,
}

SCHEMA_SQLITE = """
CREATE TABLE IF NOT EXISTS config (
    chave TEXT PRIMARY KEY,
    valor TEXT NOT NULL,
    criado_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS clientes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    telefone TEXT NOT NULL DEFAULT '',
    whatsapp TEXT NOT NULL DEFAULT '',
    email TEXT NOT NULL DEFAULT '',
    criado_em TEXT NOT NULL,
    ultimo_status TEXT
);

CREATE TABLE IF NOT EXISTS servicos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL UNIQUE,
    descricao TEXT NOT NULL DEFAULT '',
    preco REAL NOT NULL DEFAULT 0,
    duracao_min INTEGER NOT NULL DEFAULT 30,
    ativo INTEGER NOT NULL DEFAULT 1,
    ordem INTEGER NOT NULL DEFAULT 0,
    fotos TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS barbeiros (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    descricao TEXT NOT NULL DEFAULT '',
    foto TEXT NOT NULL DEFAULT '[]',
    ativo INTEGER NOT NULL DEFAULT 1,
    hora_entrada TEXT NOT NULL DEFAULT '',
    hora_saida TEXT NOT NULL DEFAULT '',
    ordem INTEGER NOT NULL DEFAULT 0,
    criado_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS barbeiros_servicos (
    barbeiro_id INTEGER NOT NULL,
    servico_id INTEGER NOT NULL,
    PRIMARY KEY (barbeiro_id, servico_id)
);

-- Disponibilidade por barbeiro e por dia (painel admin):
--   dia_semana 0=Seg..6=Dom + data NULL  -> semanal
--   data YYYY-MM-DD + dia_semana NULL    -> data específica (tem prioridade)
--   ativo=0 -> barbeiro não pode cortar nesse dia; horas opcionais
CREATE TABLE IF NOT EXISTS barbeiro_disponibilidade (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    barbeiro_id INTEGER NOT NULL,
    dia_semana INTEGER,
    data TEXT,
    ativo INTEGER NOT NULL DEFAULT 1,
    hora_inicio TEXT NOT NULL DEFAULT '',
    hora_fim TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_disp_barber ON barbeiro_disponibilidade (barbeiro_id, dia_semana, data);

CREATE TABLE IF NOT EXISTS agendamentos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cliente_id INTEGER,
    nome TEXT NOT NULL,
    telefone TEXT NOT NULL DEFAULT '',
    whatsapp TEXT NOT NULL DEFAULT '',
    email TEXT NOT NULL DEFAULT '',
    servico_id INTEGER NOT NULL,
    barbeiro_id INTEGER NOT NULL,
    data TEXT NOT NULL,
    hora TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'confirmado',
    observacao TEXT NOT NULL DEFAULT '',
    criado_em TEXT NOT NULL,
    confirmado_em TEXT,
    cancelado_em TEXT,
    concluido_em TEXT
);

CREATE TABLE IF NOT EXISTS avaliacoes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cliente_nome TEXT NOT NULL DEFAULT '',
    estrelas INTEGER NOT NULL DEFAULT 5,
    texto TEXT NOT NULL DEFAULT '',
    ativa INTEGER NOT NULL DEFAULT 1,
    criada_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notificacoes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tipo TEXT NOT NULL DEFAULT 'agendamento',
    mensagem TEXT NOT NULL,
    lida INTEGER NOT NULL DEFAULT 0,
    criada_em TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_ag_barber_data ON agendamentos (barbeiro_id, data, status);
CREATE INDEX IF NOT EXISTS idx_ag_status ON agendamentos (status);
"""

SCHEMA_PG = SCHEMA_SQLITE.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "SERIAL PRIMARY KEY")


class Database:
    """Conexão abstrata que esconde SQLite e PostgreSQL."""

    def __init__(self, engine: str, conn):
        self.engine = engine
        self.conn = conn

    def execute(self, sql: str, params=()):
        if self.engine == "postgres":
            sql = sql.replace("?", "%s")
            cur = self.conn.cursor()
            cur.execute(sql, params)
            return cur
        cur = self.conn.execute(sql, params)
        first = sql.lstrip()[:6].upper()
        if first in ("INSERT", "UPDATE", "DELETE", "REPLAC"):
            self.conn.commit()
        return cur

    def insert(self, sql: str, params=()):
        if self.engine == "postgres":
            sql = sql.replace("?", "%s").rstrip().rstrip(";")
            cur = self.conn.cursor()
            cur.execute(sql + " RETURNING id", params)
            row = cur.fetchone()
            return row["id"] if row else None
        cur = self.conn.execute(sql, params)
        self.conn.commit()
        return cur.lastrowid

    def fetch_all(self, sql: str, params=()):
        cur = self.execute(sql, params)
        return [dict(r) for r in cur.fetchall()]

    def fetch_one(self, sql: str, params=()):
        cur = self.execute(sql, params)
        row = cur.fetchone()
        return dict(row) if row is not None else None

    def commit(self):
        self.conn.commit()

    def close(self):
        self.conn.close()


def connect() -> Database:
    if DATABASE_URL:
        import psycopg2
        from psycopg2.extras import RealDictCursor

        # RealDictCursor: linhas como dict (dict(row) / row["col"] funcionam,
        # como no SQLite). Corrige incompatibilidades do driver PostgreSQL.
        conn = psycopg2.connect(DATABASE_URL, cursor_factory=RealDictCursor)
        conn.autocommit = True
        return Database("postgres", conn)
    INSTANCE_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return Database("sqlite", conn)


def init_schema(db: Database):
    sql = SCHEMA_PG if db.engine == "postgres" else SCHEMA_SQLITE
    # remove comentários `--` linha-a-linha (não quebram no `;`)
    sql = "\n".join(l for l in sql.split("\n") if not l.lstrip().startswith("--"))
    statements = [s.strip() for s in sql.split(";") if s.strip()]
    for stmt in statements:
        db.execute(stmt)
    db.commit()


def commit(db: Database):
    db.conn.commit()


def seed_settings(db: Database):
    """Insere os padrões dos horários se não existirem ainda."""
    for chave, padrao in DEFAULT_SETTINGS.items():
        if db.fetch_one("SELECT 1 AS x FROM config WHERE chave=?", (chave,)) is None:
            set_setting(db, chave, padrao)


def get_setting(db: Database, chave: str, padrao=None):
    row = db.fetch_one("SELECT valor FROM config WHERE chave=?", (chave,))
    if not row:
        return padrao
    valor = row["valor"]
    if valor[:1] in ("[", "{"):
        try:
            return json.loads(valor)
        except ValueError:
            return valor
    return valor


def set_setting(db: Database, chave: str, valor):
    if isinstance(valor, (dict, list)):
        valor = json.dumps(valor, ensure_ascii=False)
    if valor is None:
        valor = ""
    valor = str(valor)
    db.execute(
        """
        INSERT INTO config(chave, valor, criado_em) VALUES(?, ?, ?)
        ON CONFLICT(chave) DO UPDATE SET valor=excluded.valor
        """,
        (chave, valor, agora().isoformat(timespec="seconds")),
    )


def agora() -> datetime:
    return datetime.now(FUSO)


def dia_hoje():
    from datetime import date

    return agora().date()


def iso_now() -> str:
    return agora().isoformat(timespec="seconds")


def minutos(hora: str) -> int:
    h, m = str(hora).split(":")
    return int(h) * 60 + int(m)


def fmt_hora(valor: int) -> str:
    return f"{valor // 60:02d}:{valor % 60:02d}"
