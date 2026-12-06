"""Backend unificado de Carsystem MVP Local (FastAPI + SQLite)."""

from __future__ import annotations

import csv
import os
import sqlite3
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = BASE_DIR / "carsystem.db"
DEFAULT_CSV_PATH = BASE_DIR / "csv" / "inventario.csv"


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def get_db_path() -> Path:
    """Devuelve la ruta configurada para SQLite (permite aislar pruebas)."""
    env_path = os.getenv("CARSYSTEM_DB_PATH")
    return Path(env_path) if env_path else DEFAULT_DB_PATH


@contextmanager
def get_connection(db_path: str | Path | None = None) -> Iterator[sqlite3.Connection]:
    """Abre una conexión SQLite parametrizada con row_factory tipo diccionario."""
    target = Path(db_path) if db_path is not None else get_db_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: str | Path | None = None) -> None:
    """Crea las tablas principales de Carsystem si no existen."""
    with get_connection(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS repuestos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                referencia TEXT NOT NULL UNIQUE,
                nombre TEXT NOT NULL,
                marca_vehiculo TEXT NOT NULL,
                modelo_vehiculo TEXT NOT NULL,
                anio_desde INTEGER NOT NULL,
                anio_hasta INTEGER NOT NULL,
                stock INTEGER NOT NULL CHECK (stock >= 0),
                precio_particular REAL NOT NULL CHECK (precio_particular >= 0),
                precio_taller REAL NOT NULL CHECK (precio_taller >= 0),
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS solicitudes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL,
                telefono TEXT NOT NULL,
                email TEXT NOT NULL,
                tipo_cliente TEXT NOT NULL CHECK (tipo_cliente IN ('particular', 'taller')),
                referencia_repuesto TEXT,
                repuesto_solicitado TEXT NOT NULL,
                marca_vehiculo TEXT NOT NULL,
                modelo_vehiculo TEXT NOT NULL,
                anio_vehiculo INTEGER NOT NULL,
                cantidad INTEGER NOT NULL CHECK (cantidad > 0),
                notas TEXT NOT NULL DEFAULT '',
                ley_1581_aceptada INTEGER NOT NULL CHECK (ley_1581_aceptada = 1),
                ley_1581_fecha TEXT NOT NULL,
                estado TEXT NOT NULL DEFAULT 'pendiente'
                    CHECK (estado IN ('pendiente', 'contactado', 'confirmada', 'cancelada')),
                respuesta_ia TEXT NOT NULL,
                make_estado TEXT NOT NULL DEFAULT 'omitido',
                created_at TEXT NOT NULL
            )
            """
        )


def seed_inventory_from_csv(
    csv_path: str | Path = DEFAULT_CSV_PATH,
    db_path: str | Path | None = None,
) -> int:
    """Carga repuestos desde CSV de forma idempotente sin sobrescribir existentes."""
    source = Path(csv_path)
    if not source.is_absolute():
        source = BASE_DIR / source
    if not source.exists():
        return 0

    now = _utc_now_iso()
    inserted = 0
    with source.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        with get_connection(db_path) as conn:
            for row in reader:
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO repuestos (
                        referencia, nombre, marca_vehiculo, modelo_vehiculo,
                        anio_desde, anio_hasta, stock, precio_particular,
                        precio_taller, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        row["referencia"].strip(),
                        row["nombre"].strip(),
                        row["marca_vehiculo"].strip(),
                        row["modelo_vehiculo"].strip(),
                        int(row["anio_desde"]),
                        int(row["anio_hasta"]),
                        int(row["stock"]),
                        float(row["precio_particular"]),
                        float(row["precio_taller"]),
                        now,
                    ),
                )
                inserted += cur.rowcount
    return inserted


def create_app() -> FastAPI:
    """Construye la aplicación FastAPI con controles de seguridad y rutas."""

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        init_db()
        seed_inventory_from_csv(DEFAULT_CSV_PATH)
        yield

    application = FastAPI(
        title="Carsystem MVP Local",
        version="1.0.0",
        lifespan=lifespan,
    )

    @application.middleware("http")
    async def security_headers_middleware(request: Request, call_next):
        try:
            response = await call_next(request)
        except Exception:
            response = JSONResponse(
                status_code=500,
                content={"detail": "Error interno del servidor."},
            )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    @application.get("/health")
    def health() -> dict[str, object]:
        init_db()
        with get_connection() as conn:
            row = conn.execute("SELECT COUNT(*) AS total FROM repuestos").fetchone()
        return {"status": "ok", "repuestos_count": int(row["total"])}

    return application


app = create_app()
