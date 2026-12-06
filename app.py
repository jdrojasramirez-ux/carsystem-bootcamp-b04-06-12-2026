"""Backend unificado de Carsystem MVP Local (FastAPI + SQLite)."""

from __future__ import annotations

import csv
import hashlib
import hmac
import io
import os
import secrets
import sqlite3
import statistics
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager, contextmanager
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Literal

import httpx
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, status
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field, field_validator

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = BASE_DIR / "carsystem.db"
DEFAULT_CSV_PATH = BASE_DIR / "csv" / "inventario.csv"
DEFAULT_BACKUP_DIR = BASE_DIR / "backups"
STAFF_COOKIE_NAME = "carsystem_staff"
STAFF_SESSION_TTL_SECONDS = 8 * 3600
_EPHEMERAL_SESSION_SECRET = secrets.token_hex(32)
PBKDF2_ITERATIONS = 120_000


def hash_password(password: str, salt: str | None = None) -> str:
    """Genera hash PBKDF2-HMAC-SHA256 con sal aleatoria (nunca guarda texto plano)."""
    salt_hex = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt_hex.encode("utf-8"),
        PBKDF2_ITERATIONS,
    ).hex()
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt_hex}${dk}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verifica una contrasena contra su hash PBKDF2 en tiempo constante."""
    try:
        algo, iter_str, salt_hex, expected_dk = stored_hash.split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt_hex.encode("utf-8"),
            int(iter_str),
        ).hex()
        return hmac.compare_digest(dk, expected_dk)
    except Exception:
        return False


def get_backup_dir() -> Path:
    env_dir = os.getenv("CARSYSTEM_BACKUP_DIR")
    return Path(env_dir) if env_dir else DEFAULT_BACKUP_DIR


def create_sqlite_backup(
    db_path: str | Path | None = None,
    backup_dir: str | Path | None = None,
) -> Path:
    """Crea un respaldo consistente en caliente usando sqlite3.Connection.backup()."""
    source_path = Path(db_path) if db_path is not None else get_db_path()
    target_dir = Path(backup_dir) if backup_dir is not None else get_backup_dir()
    target_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    dest_path = target_dir / f"carsystem_backup_{stamp}.db"
    src_conn = sqlite3.connect(str(source_path))
    dst_conn = sqlite3.connect(str(dest_path))
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()
    return dest_path


def restore_sqlite_backup(
    backup_path: str | Path,
    db_path: str | Path | None = None,
) -> None:
    """Restaura un respaldo SQLite hacia la base de datos activa."""
    source = Path(backup_path)
    if not source.exists():
        raise FileNotFoundError(f"Respaldo no encontrado: {source}")
    target = Path(db_path) if db_path is not None else get_db_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    src_conn = sqlite3.connect(str(source))
    dst_conn = sqlite3.connect(str(target))
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()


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
                created_at TEXT NOT NULL,
                canal TEXT NOT NULL DEFAULT 'web',
                codigo_campana TEXT NOT NULL DEFAULT '',
                es_automatica INTEGER NOT NULL DEFAULT 0,
                vigencia_horas INTEGER NOT NULL DEFAULT 48,
                respondida_at TEXT NOT NULL DEFAULT '',
                tiempo_respuesta_seg INTEGER NOT NULL DEFAULT 1,
                urgencia TEXT NOT NULL DEFAULT 'normal',
                motivo_cierre TEXT NOT NULL DEFAULT '',
                stock_descontado INTEGER NOT NULL DEFAULT 0,
                recuperada_recordatorio INTEGER NOT NULL DEFAULT 0,
                venta_cruzada INTEGER NOT NULL DEFAULT 0,
                version_recordatorio TEXT NOT NULL DEFAULT 'ninguna'
            )
            """
        )
        # Migracion segura para bases carsystem.db creadas previamente
        existing_cols = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(solicitudes)").fetchall()
        }
        migrations = [
            ("canal", "TEXT NOT NULL DEFAULT 'web'"),
            ("codigo_campana", "TEXT NOT NULL DEFAULT ''"),
            ("es_automatica", "INTEGER NOT NULL DEFAULT 0"),
            ("vigencia_horas", "INTEGER NOT NULL DEFAULT 48"),
            ("respondida_at", "TEXT NOT NULL DEFAULT ''"),
            ("tiempo_respuesta_seg", "INTEGER NOT NULL DEFAULT 1"),
            ("urgencia", "TEXT NOT NULL DEFAULT 'normal'"),
            ("motivo_cierre", "TEXT NOT NULL DEFAULT ''"),
            ("stock_descontado", "INTEGER NOT NULL DEFAULT 0"),
            ("recuperada_recordatorio", "INTEGER NOT NULL DEFAULT 0"),
            ("venta_cruzada", "INTEGER NOT NULL DEFAULT 0"),
            ("version_recordatorio", "TEXT NOT NULL DEFAULT 'ninguna'"),
        ]
        for col_name, col_def in migrations:
            if col_name not in existing_cols:
                conn.execute(f"ALTER TABLE solicitudes ADD COLUMN {col_name} {col_def}")

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS campanas (
                codigo TEXT PRIMARY KEY,
                nombre TEXT NOT NULL,
                canal TEXT NOT NULL,
                inversion_cop REAL NOT NULL CHECK (inversion_cop > 0),
                umbral_roas REAL NOT NULL DEFAULT 2.0
            )
            """
        )
        default_campanas = [
            ("WA-CMP01", "WhatsApp Campana Principal", "whatsapp", 150000.0, 2.5),
            ("IG-LANZ01", "Lanzamiento Nueva Imagen", "instagram", 200000.0, 2.0),
            ("WEB-ORG01", "Trafico Web Directo", "web", 50000.0, 3.0),
        ]
        for camp in default_campanas:
            conn.execute(
                """
                INSERT OR IGNORE INTO campanas (codigo, nombre, canal, inversion_cop, umbral_roas)
                VALUES (?, ?, ?, ?, ?)
                """,
                camp,
            )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS usuarios (
                username TEXT PRIMARY KEY,
                rol TEXT NOT NULL CHECK (rol IN ('asesor', 'gerencia')),
                password_hash TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        now = _utc_now_iso()
        default_users = [
            ("gerencia", "gerencia", _get_staff_password()),
            ("asesor", "asesor", _get_asesor_password()),
        ]
        for uname, role, raw_pwd in default_users:
            existing_user = conn.execute(
                "SELECT password_hash FROM usuarios WHERE username = ?", (uname,)
            ).fetchone()
            if existing_user is None or not verify_password(raw_pwd, existing_user["password_hash"]):
                conn.execute(
                    """
                    INSERT INTO usuarios (username, rol, password_hash, updated_at)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(username) DO UPDATE SET
                        rol = excluded.rol,
                        password_hash = excluded.password_hash,
                        updated_at = excluded.updated_at
                    """,
                    (uname, role, hash_password(raw_pwd), now),
                )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS auditoria (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                usuario TEXT NOT NULL,
                rol TEXT NOT NULL,
                accion TEXT NOT NULL,
                entidad TEXT NOT NULL,
                entidad_id TEXT NOT NULL,
                detalle TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            )
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS base_conocimiento (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                categoria TEXT NOT NULL,
                pregunta TEXT NOT NULL UNIQUE,
                respuesta TEXT NOT NULL
            )
            """
        )
        default_pqr = [
            ("Envios", "Cuanto tarda el envio en Medellin y Area Metropolitana?", "Entregas en el mismo dia habil para pedidos confirmados antes de las 3:00 p.m."),
            ("Envios", "Hacen envios nacionales a otras ciudades de Colombia?", "Si, despachamos por transportadora aliada con entrega de 24 a 72 horas habiles."),
            ("Garantia", "Que garantia tienen los repuestos de Carsystem?", "Todos los repuestos cuentan con garantia de 3 a 6 meses por defectos de fabrica."),
            ("Devoluciones", "Como solicito un cambio o devolucion?", "Tienes 5 dias habiles con empaque original y factura para cambio o nota credito."),
            ("Pagos", "Que medios de pago aceptan?", "Transferencia bancaria, PSE, tarjeta debito/credito y credito a 30 dias para talleres aliados."),
            ("Talleres", "Como accedo a tarifa preferencial para talleres?", "Selecciona tipo de cliente Taller en el formulario; aplicamos 10% de descuento base respetando margen minimo."),
            ("Compatibilidad", "Como verifico si un repuesto sirve para mi vehiculo?", "Indica marca, linea y anio exacto; nuestro catalogo valida compatibilidad por referencia."),
            ("Cotizacion", "Cual es la vigencia de una cotizacion automatica?", "Toda cotizacion automatica con existencias tiene vigencia de 48 horas calendario."),
            ("Stock", "Que pasa si el repuesto no tiene existencias inmediatas?", "Un asesor recibe alerta con prioridad y confirma tiempo de importacion o proveedor."),
            ("Datos", "Como protegen mis datos personales (Ley 1581)?", "Solo tratamos tus datos con autorizacion expresa y registro de fecha/hora; puedes solicitar baja en cualquier momento."),
            ("Promociones", "Cual es la vigencia de la oferta de inauguracion?", "La oferta de inauguracion (5% adicional) aplica hasta el 31 de diciembre de 2026 respetando margen minimo."),
            ("Soporte", "En que horario atiende el equipo de asesores?", "Lunes a sabado de 8:00 a.m. a 6:00 p.m.; las pre-cotizaciones automaticas operan 24/7."),
        ]
        for cat, preg, resp in default_pqr:
            conn.execute(
                """
                INSERT OR IGNORE INTO base_conocimiento (categoria, pregunta, respuesta)
                VALUES (?, ?, ?)
                """,
                (cat, preg, resp),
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


class InMemoryRateLimiter:
    """Limitador de peticiones en memoria por ventana deslizante."""

    def __init__(self, max_requests: int, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        bucket = self._hits[key]
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            return False
        bucket.append(now)
        return True


class SolicitudCreate(BaseModel):
    nombre: str = Field(..., min_length=2, max_length=120)
    telefono: str = Field(..., min_length=5, max_length=40)
    email: str = Field(..., min_length=5, max_length=160)
    tipo_cliente: Literal["particular", "taller"] = "particular"
    canal: Literal["web", "whatsapp", "telefono", "presencial", "instagram"] = "web"
    codigo_campana: str | None = Field(default=None, max_length=40)
    referencia_repuesto: str | None = Field(default=None, max_length=40)
    repuesto_solicitado: str = Field(..., min_length=2, max_length=160)
    marca_vehiculo: str = Field(..., min_length=2, max_length=80)
    modelo_vehiculo: str = Field(..., min_length=1, max_length=80)
    anio_vehiculo: int = Field(..., ge=1950, le=2035)
    cantidad: int = Field(..., gt=0, le=1000)
    notas: str = Field(default="", max_length=1000)
    ley_1581_aceptada: bool

    @field_validator("nombre", "telefono", "repuesto_solicitado", "marca_vehiculo", "modelo_vehiculo")
    @classmethod
    def _strip_required(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El campo no puede estar vacio.")
        return cleaned

    @field_validator("email")
    @classmethod
    def _validate_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if "@" not in cleaned or "." not in cleaned.split("@")[-1]:
            raise ValueError("Correo electronico invalido.")
        return cleaned

    @field_validator("referencia_repuesto", "codigo_campana")
    @classmethod
    def _strip_optional_ref(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().upper()
        return cleaned or None

    @field_validator("notas")
    @classmethod
    def _strip_notas(cls, value: str) -> str:
        return value.strip()


def _is_placeholder_secret(value: str) -> bool:
    upper = value.strip().upper()
    if not upper:
        return True
    return any(
        upper.startswith(prefix)
        for prefix in ("PEGA_AQUI", "TU_CLAVE", "YOUR_", "REPLACE_", "CAMBIAR")
    )


def _format_cop(amount: float) -> str:
    return f"${amount:,.0f} COP".replace(",", ".")


OFERTA_INAUGURACION_HASTA = date(2026, 12, 31)
MARGEN_MINIMO_RATIO = 0.80  # Piso: 80% del precio particular (margen minimo garantizado)


def calcular_precio_cotizacion(
    repuesto: dict[str, Any],
    tipo_cliente: str,
    cantidad: int,
    aplicar_oferta: bool = False,
    fecha: date | None = None,
) -> dict[str, Any]:
    """Regla E-Commerce de precio por segmento, oferta de inauguracion y margen minimo."""
    hoy = fecha or datetime.now(timezone.utc).date()
    precio_part = float(repuesto["precio_particular"])
    precio_base = (
        float(repuesto["precio_taller"])
        if tipo_cliente == "taller"
        else precio_part
    )
    piso_margen = round(precio_part * MARGEN_MINIMO_RATIO, 2)

    precio_calc = precio_base
    if tipo_cliente == "taller" and cantidad >= 5:
        precio_calc = precio_calc * 0.97  # 3% volumen taller

    oferta_aplicada = False
    if aplicar_oferta and hoy <= OFERTA_INAUGURACION_HASTA:
        precio_calc = precio_calc * 0.95  # 5% oferta de inauguracion
        oferta_aplicada = True

    precio_final = round(max(precio_calc, piso_margen), 2)
    return {
        "precio_unitario": precio_final,
        "subtotal": round(precio_final * cantidad, 2),
        "oferta_aplicada": oferta_aplicada,
        "margen_respetado": precio_final >= piso_margen,
        "vigencia_oferta_hasta": OFERTA_INAUGURACION_HASTA.isoformat(),
    }


def _build_deterministic_quote(
    solicitud: dict[str, Any],
    repuesto: dict[str, Any] | None,
) -> str:
    nombre = solicitud["nombre"]
    cantidad = int(solicitud["cantidad"])
    tipo = solicitud["tipo_cliente"]
    vehiculo = f"{solicitud['marca_vehiculo']} {solicitud['modelo_vehiculo']} {solicitud['anio_vehiculo']}"

    if repuesto is not None:
        precio_unit = (
            float(repuesto["precio_taller"])
            if tipo == "taller"
            else float(repuesto["precio_particular"])
        )
        subtotal = precio_unit * cantidad
        stock = int(repuesto["stock"])
        if stock >= cantidad:
            disp_msg = f"Disponibilidad inmediata ({stock} unidades en inventario)."
        elif stock > 0:
            disp_msg = f"Stock parcial ({stock} unidades disponibles; saldo bajo pedido)."
        else:
            disp_msg = "Sin stock inmediato; gestionaremos pedido con proveedor."
        return (
            f"Hola {nombre}, recibimos tu solicitud para {vehiculo}. "
            f"Referencia {repuesto['referencia']} ({repuesto['nombre']}), tarifa {tipo}: "
            f"{_format_cop(precio_unit)} c/u x {cantidad} = {_format_cop(subtotal)}. "
            f"{disp_msg} Un asesor de Carsystem confirmara tiempos de entrega."
        )

    return (
        f"Hola {nombre}, recibimos tu solicitud de {solicitud['repuesto_solicitado']} "
        f"(x{cantidad}) para {vehiculo}. No encontramos coincidencia exacta en el catalogo "
        f"inmediato; un asesor de Carsystem validara disponibilidad y precio con proveedor."
    )


def generate_quote_reply(
    solicitud: dict[str, Any],
    repuesto: dict[str, Any] | None,
) -> str:
    """Genera borrador de pre-cotizacion con Gemini API o fallback deterministico local."""
    fallback = _build_deterministic_quote(solicitud, repuesto)
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if _is_placeholder_secret(api_key):
        return fallback

    prompt = (
        "Redacta una pre-cotizacion breve, profesional y en espanol de Colombia para un cliente "
        "de Carsystem (repuestos automotrices). Usa exactamente estos datos reales sin inventar "
        "precios ni stock:\n"
        f"- Cliente: {solicitud['nombre']} ({solicitud['tipo_cliente']})\n"
        f"- Vehiculo: {solicitud['marca_vehiculo']} {solicitud['modelo_vehiculo']} {solicitud['anio_vehiculo']}\n"
        f"- Repuesto solicitado: {solicitud['repuesto_solicitado']} x {solicitud['cantidad']}\n"
        f"- Base calculada: {fallback}\n"
        "Responde en maximo 3 frases claras."
    )

    try:
        response = httpx.post(
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent",
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": api_key,
            },
            json={"contents": [{"parts": [{"text": prompt}]}]},
            timeout=6.0,
        )
        if response.status_code != 200:
            return fallback
        data = response.json()
        text = (
            data.get("candidates", [{}])[0]
            .get("content", {})
            .get("parts", [{}])[0]
            .get("text", "")
            .strip()
        )
        return text or fallback
    except Exception:
        return fallback


def notify_make_webhook(payload: dict[str, Any]) -> str:
    """Envia notificacion no bloqueante a Make; devuelve 'enviado', 'omitido' o 'error_local'."""
    webhook_url = os.getenv("MAKE_WEBHOOK_URL", "").strip()
    if (
        not webhook_url
        or _is_placeholder_secret(webhook_url)
        or "tu_webhook" in webhook_url.lower()
    ):
        return "omitido"
    try:
        response = httpx.post(webhook_url, json=payload, timeout=4.0)
        return "enviado" if 200 <= response.status_code < 300 else "error_local"
    except Exception:
        return "error_local"


def _client_ip(request: Request) -> str:
    return request.client.host if request.client and request.client.host else "local"


class StaffLogin(BaseModel):
    username: str = Field(default="gerencia", min_length=2, max_length=60)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("username")
    @classmethod
    def _clean_username(cls, value: str) -> str:
        return value.strip().lower()


class SolicitudEstadoUpdate(BaseModel):
    estado: Literal["pendiente", "contactado", "confirmada", "cancelada"]
    motivo_cierre: str | None = Field(default=None, max_length=240)
    recuperada_recordatorio: bool | None = None
    venta_cruzada: bool | None = None
    version_recordatorio: Literal["A", "B", "ninguna"] | None = None


class RepuestoCreate(BaseModel):
    referencia: str = Field(..., min_length=2, max_length=40)
    nombre: str = Field(..., min_length=2, max_length=160)
    marca_vehiculo: str = Field(..., min_length=2, max_length=80)
    modelo_vehiculo: str = Field(..., min_length=1, max_length=80)
    anio_desde: int = Field(..., ge=1950, le=2035)
    anio_hasta: int = Field(..., ge=1950, le=2035)
    stock: int = Field(..., ge=0, le=100000)
    precio_particular: float = Field(..., ge=0)
    precio_taller: float = Field(..., ge=0)

    @field_validator("referencia")
    @classmethod
    def _clean_ref(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if not cleaned:
            raise ValueError("Referencia requerida.")
        return cleaned

    @field_validator("nombre", "marca_vehiculo", "modelo_vehiculo")
    @classmethod
    def _clean_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Campo requerido.")
        return cleaned


class RepuestoUpdate(BaseModel):
    nombre: str | None = Field(default=None, min_length=2, max_length=160)
    marca_vehiculo: str | None = Field(default=None, min_length=2, max_length=80)
    modelo_vehiculo: str | None = Field(default=None, min_length=1, max_length=80)
    anio_desde: int | None = Field(default=None, ge=1950, le=2035)
    anio_hasta: int | None = Field(default=None, ge=1950, le=2035)
    stock: int | None = Field(default=None, ge=0, le=100000)
    precio_particular: float | None = Field(default=None, ge=0)
    precio_taller: float | None = Field(default=None, ge=0)


def _get_staff_password() -> str:
    return os.getenv("STAFF_PASSWORD", "").strip() or "carsystem2026"


def _get_asesor_password() -> str:
    return os.getenv("ASESOR_PASSWORD", "").strip() or "asesor2026"


def _get_session_secret() -> bytes:
    configured = os.getenv("STAFF_SESSION_SECRET", "").strip()
    secret = configured if configured and not _is_placeholder_secret(configured) else _EPHEMERAL_SESSION_SECRET
    return secret.encode("utf-8")


def _sign_staff_token(username: str, rol: str, exp_ts: int) -> str:
    payload = f"{username}|{rol}|{exp_ts}"
    sig = hmac.new(_get_session_secret(), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{payload}|{sig}"


def _verify_staff_token(token: str | None) -> dict[str, str] | None:
    if not token:
        return None
    parts = token.split("|")
    if len(parts) != 4:
        return None
    username, rol, exp_str, _sig = parts
    if rol not in ("asesor", "gerencia"):
        return None
    try:
        exp_ts = int(exp_str)
    except ValueError:
        return None
    if exp_ts < int(time.time()):
        return None
    expected = _sign_staff_token(username, rol, exp_ts)
    if not hmac.compare_digest(token, expected):
        return None
    return {"username": username, "rol": rol}


def require_staff(request: Request) -> dict[str, str]:
    token = request.cookies.get(STAFF_COOKIE_NAME)
    user = _verify_staff_token(token)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No autorizado. Inicia sesion como Staff.",
        )
    return user


def require_gerencia(user: dict[str, str] = Depends(require_staff)) -> dict[str, str]:
    if user["rol"] != "gerencia":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Accion restringida: solo gerencia puede ejecutar esta operacion.",
        )
    return user


def log_audit(
    conn: sqlite3.Connection,
    user: dict[str, str],
    accion: str,
    entidad: str,
    entidad_id: str | int,
    detalle: str = "",
) -> None:
    """Registra usuario, rol, accion y fecha/hora UTC de cada cambio."""
    conn.execute(
        """
        INSERT INTO auditoria (usuario, rol, accion, entidad, entidad_id, detalle, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            user["username"],
            user["rol"],
            accion,
            entidad,
            str(entidad_id),
            detalle,
            _utc_now_iso(),
        ),
    )


def _classify_urgency(es_automatica: int, tipo_cliente: str, notas: str) -> str:
    if es_automatica == 1:
        return "normal"
    lowered = notas.lower()
    if tipo_cliente == "taller" or any(
        kw in lowered for kw in ("urgente", "varado", "hoy", "inmediato", "emergencia")
    ):
        return "alta"
    return "media"


def compute_kpis() -> dict[str, Any]:
    """Calcula los 9 indicadores de guia-avanzado.pdf con linea base y metas."""
    with get_connection() as conn:
        solicitudes = [
            dict(r) for r in conn.execute("SELECT * FROM solicitudes").fetchall()
        ]
        repuestos = [
            dict(r) for r in conn.execute("SELECT * FROM repuestos").fetchall()
        ]
        campanas = [
            dict(r)
            for r in conn.execute("SELECT * FROM campanas ORDER BY codigo ASC").fetchall()
        ]

    inv_by_ref = {item["referencia"].upper(): item for item in repuestos}

    total_sol = len(solicitudes)
    pendientes = sum(1 for s in solicitudes if s["estado"] == "pendiente")
    contactadas = sum(1 for s in solicitudes if s["estado"] == "contactado")
    confirmadas = sum(1 for s in solicitudes if s["estado"] == "confirmada")
    canceladas = sum(1 for s in solicitudes if s["estado"] == "cancelada")
    con_1581 = sum(1 for s in solicitudes if int(s["ley_1581_aceptada"]) == 1)

    tiempos = [
        int(s.get("tiempo_respuesta_seg") or 1)
        for s in solicitudes
    ]
    mediana_seg = round(float(statistics.median(tiempos)), 1) if tiempos else 0.0

    automaticas = sum(1 for s in solicitudes if int(s.get("es_automatica") or 0) == 1)
    con_canal = sum(1 for s in solicitudes if (s.get("canal") or "").strip())
    recuperadas = sum(
        1 for s in solicitudes if int(s.get("recuperada_recordatorio") or 0) == 1
    )
    ventas_cruzadas = sum(
        1 for s in solicitudes if int(s.get("venta_cruzada") or 0) == 1
    )

    tasa_conv = round((confirmadas / total_sol) * 100.0, 1) if total_sol > 0 else 0.0
    cumplimiento_1581 = (
        round((con_1581 / total_sol) * 100.0, 1) if total_sol > 0 else 100.0
    )
    respuestas_auto_pct = (
        round((automaticas / total_sol) * 100.0, 1) if total_sol > 0 else 0.0
    )
    con_canal_pct = (
        round((con_canal / total_sol) * 100.0, 1) if total_sol > 0 else 100.0
    )

    # 7. Conversion por segmento
    conversion_por_segmento: dict[str, dict[str, Any]] = {}
    for seg in ("particular", "taller"):
        seg_items = [s for s in solicitudes if s["tipo_cliente"] == seg]
        seg_conf = sum(1 for s in seg_items if s["estado"] == "confirmada")
        seg_pct = round((seg_conf / len(seg_items)) * 100.0, 1) if seg_items else 0.0
        conversion_por_segmento[seg] = {
            "total": len(seg_items),
            "confirmadas": seg_conf,
            "tasa_pct": seg_pct,
        }

    # 8. ROAS por campana
    roas_por_campana: list[dict[str, Any]] = []
    for camp in campanas:
        code = camp["codigo"].upper()
        camp_sols = [
            s for s in solicitudes if (s.get("codigo_campana") or "").upper() == code
        ]
        camp_conf = [s for s in camp_sols if s["estado"] == "confirmada"]
        ingresos = 0.0
        for s in camp_conf:
            ref_key = (s.get("referencia_repuesto") or "").upper()
            rep = inv_by_ref.get(ref_key)
            if rep:
                unit = (
                    float(rep["precio_taller"])
                    if s["tipo_cliente"] == "taller"
                    else float(rep["precio_particular"])
                )
                ingresos += unit * int(s["cantidad"])
        inversion = float(camp["inversion_cop"])
        roas = round(ingresos / inversion, 2) if inversion > 0 else 0.0
        roas_por_campana.append(
            {
                "codigo": camp["codigo"],
                "nombre": camp["nombre"],
                "canal": camp["canal"],
                "inversion_cop": int(round(inversion)),
                "umbral_roas": float(camp["umbral_roas"]),
                "solicitudes": len(camp_sols),
                "confirmadas": len(camp_conf),
                "ingresos_confirmados_cop": int(round(ingresos)),
                "roas": roas,
                "alerta_roas": len(camp_sols) > 0 and roas < float(camp["umbral_roas"]),
            }
        )

    # 9. Conversion por version A/B del recordatorio
    ab_stats: dict[str, Any] = {}
    for ver in ("A", "B"):
        ver_items = [
            s for s in solicitudes if (s.get("version_recordatorio") or "") == ver
        ]
        ver_conf = sum(1 for s in ver_items if s["estado"] == "confirmada")
        ver_pct = round((ver_conf / len(ver_items)) * 100.0, 1) if ver_items else 0.0
        ab_stats[ver] = {
            "total": len(ver_items),
            "confirmadas": ver_conf,
            "tasa_pct": ver_pct,
        }
    if ab_stats["A"]["tasa_pct"] > ab_stats["B"]["tasa_pct"]:
        ab_stats["ganadora"] = "A"
    elif ab_stats["B"]["tasa_pct"] > ab_stats["A"]["tasa_pct"]:
        ab_stats["ganadora"] = "B"
    else:
        ab_stats["ganadora"] = "empate"

    total_skus = len(repuestos)
    sin_stock = sum(1 for r in repuestos if int(r["stock"]) == 0)
    stock_bajo = sum(1 for r in repuestos if 0 < int(r["stock"]) <= 5)
    valor_inv = sum(int(r["stock"]) * float(r["precio_particular"]) for r in repuestos)

    return {
        "total_solicitudes": total_sol,
        "pendientes": pendientes,
        "contactadas": contactadas,
        "confirmadas": confirmadas,
        "canceladas": canceladas,
        "mediana_tiempo_respuesta_seg": mediana_seg,
        "respuestas_automaticas_pct": respuestas_auto_pct,
        "tasa_conversion_pct": tasa_conv,
        "cotizaciones_con_canal_pct": con_canal_pct,
        "recuperadas_recordatorio": recuperadas,
        "ventas_cruzadas": ventas_cruzadas,
        "conversion_por_segmento": conversion_por_segmento,
        "roas_por_campana": roas_por_campana,
        "conversion_ab": ab_stats,
        "cumplimiento_ley_1581_pct": cumplimiento_1581,
        "total_skus": total_skus,
        "skus_sin_stock": sin_stock,
        "skus_stock_bajo": stock_bajo,
        "valor_inventario_cop": round(valor_inv, 2),
        "linea_base": {
            "tiempo_respuesta_min": 240,
            "respuestas_automaticas_pct": 0.0,
            "tasa_conversion_pct": 45.8,
            "cumplimiento_ley_1581_pct": 0.0,
            "visibilidad_inventario_tiempo_real": False,
        },
        "metas": {
            "tiempo_respuesta_min": 1,
            "respuestas_automaticas_pct": 80.0,
            "tasa_conversion_pct": 50.0,
            "cotizaciones_con_canal_pct": 100.0,
            "cumplimiento_ley_1581_pct": 100.0,
            "skus_sin_stock_max": 0,
        },
    }


def create_app() -> FastAPI:
    """Construye la aplicación FastAPI con controles de seguridad y rutas."""
    solicitudes_limiter = InMemoryRateLimiter(max_requests=20, window_seconds=60)
    login_limiter = InMemoryRateLimiter(max_requests=10, window_seconds=60)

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

    @application.get("/", response_class=FileResponse)
    def serve_index() -> FileResponse:
        index_path = BASE_DIR / "index.html"
        if not index_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Interfaz index.html no encontrada.",
            )
        return FileResponse(index_path, media_type="text/html; charset=utf-8")

    @application.get("/health")
    def health() -> dict[str, object]:
        init_db()
        with get_connection() as conn:
            row = conn.execute("SELECT COUNT(*) AS total FROM repuestos").fetchone()
        return {"status": "ok", "repuestos_count": int(row["total"])}

    @application.get("/api/catalogo")
    def get_catalogo(
        q: str | None = Query(default=None, max_length=100),
        marca: str | None = Query(default=None, max_length=80),
        disponible: bool | None = Query(default=None),
    ) -> dict[str, Any]:
        clauses: list[str] = []
        params: list[Any] = []
        if q and q.strip():
            pattern = f"%{q.strip()}%"
            clauses.append(
                "(referencia LIKE ? OR nombre LIKE ? OR marca_vehiculo LIKE ? OR modelo_vehiculo LIKE ?)"
            )
            params.extend([pattern, pattern, pattern, pattern])
        if marca and marca.strip():
            clauses.append("marca_vehiculo LIKE ?")
            params.append(f"%{marca.strip()}%")
        if disponible is True:
            clauses.append("stock > 0")
        elif disponible is False:
            clauses.append("stock = 0")

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        query = f"SELECT * FROM repuestos {where_sql} ORDER BY referencia ASC"
        with get_connection() as conn:
            rows = conn.execute(query, params).fetchall()
        items = [dict(row) for row in rows]
        return {"items": items, "total": len(items)}

    @application.post("/api/solicitudes", status_code=status.HTTP_201_CREATED)
    def create_solicitud(payload: SolicitudCreate, request: Request) -> dict[str, Any]:
        started_at = time.perf_counter()
        if not solicitudes_limiter.allow(_client_ip(request)):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Demasiadas solicitudes. Intenta nuevamente en un minuto.",
            )

        if not payload.ley_1581_aceptada:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Debes aceptar la autorizacion de tratamiento de datos personales (Ley 1581).",
            )

        with get_connection() as conn:
            repuesto_row = None
            if payload.referencia_repuesto:
                repuesto_row = conn.execute(
                    "SELECT * FROM repuestos WHERE UPPER(referencia) = UPPER(?)",
                    (payload.referencia_repuesto,),
                ).fetchone()
            if repuesto_row is None:
                repuesto_row = conn.execute(
                    "SELECT * FROM repuestos WHERE LOWER(nombre) LIKE LOWER(?) ORDER BY stock DESC LIMIT 1",
                    (f"%{payload.repuesto_solicitado}%",),
                ).fetchone()

        repuesto_dict = dict(repuesto_row) if repuesto_row is not None else None
        es_automatica = (
            1
            if (
                repuesto_dict is not None
                and int(repuesto_dict["stock"]) >= payload.cantidad
            )
            else 0
        )
        vigencia_horas = 48
        urgencia = _classify_urgency(es_automatica, payload.tipo_cliente, payload.notas)

        solicitud_data = payload.model_dump()
        respuesta_ia = generate_quote_reply(solicitud_data, repuesto_dict)
        now = _utc_now_iso()
        elapsed_seg = max(1, int(round(time.perf_counter() - started_at)))

        with get_connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO solicitudes (
                    nombre, telefono, email, tipo_cliente, referencia_repuesto,
                    repuesto_solicitado, marca_vehiculo, modelo_vehiculo, anio_vehiculo,
                    cantidad, notas, ley_1581_aceptada, ley_1581_fecha,
                    estado, respuesta_ia, make_estado, created_at,
                    canal, codigo_campana, es_automatica, vigencia_horas,
                    respondida_at, tiempo_respuesta_seg, urgencia
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, 'pendiente', ?, 'omitido', ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.nombre,
                    payload.telefono,
                    payload.email,
                    payload.tipo_cliente,
                    repuesto_dict["referencia"] if repuesto_dict else payload.referencia_repuesto,
                    payload.repuesto_solicitado,
                    payload.marca_vehiculo,
                    payload.modelo_vehiculo,
                    payload.anio_vehiculo,
                    payload.cantidad,
                    payload.notas,
                    now,
                    respuesta_ia,
                    now,
                    payload.canal,
                    payload.codigo_campana or "",
                    es_automatica,
                    vigencia_horas,
                    now,
                    elapsed_seg,
                    urgencia,
                ),
            )
            solicitud_id = int(cur.lastrowid)

        make_estado = notify_make_webhook(
            {
                "evento": "nueva_solicitud",
                "solicitud_id": solicitud_id,
                "nombre": payload.nombre,
                "tipo_cliente": payload.tipo_cliente,
                "canal": payload.canal,
                "codigo_campana": payload.codigo_campana or "",
                "es_automatica": bool(es_automatica),
                "urgencia": urgencia,
                "referencia_repuesto": (
                    repuesto_dict["referencia"] if repuesto_dict else payload.referencia_repuesto
                ),
                "repuesto_solicitado": payload.repuesto_solicitado,
                "cantidad": payload.cantidad,
                "created_at": now,
            }
        )

        if make_estado != "omitido":
            with get_connection() as conn:
                conn.execute(
                    "UPDATE solicitudes SET make_estado = ? WHERE id = ?",
                    (make_estado, solicitud_id),
                )

        with get_connection() as conn:
            created = conn.execute(
                "SELECT * FROM solicitudes WHERE id = ?", (solicitud_id,)
            ).fetchone()
        return dict(created)

    @application.post("/api/staff/login")
    def staff_login(
        payload: StaffLogin, request: Request, response: Response
    ) -> dict[str, Any]:
        if not login_limiter.allow(_client_ip(request)):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Demasiados intentos de ingreso. Espera un minuto.",
            )
        with get_connection() as conn:
            user_row = conn.execute(
                "SELECT username, rol, password_hash FROM usuarios WHERE username = ?",
                (payload.username,),
            ).fetchone()
        if user_row is None or not verify_password(payload.password, user_row["password_hash"]):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Credenciales invalidas.",
            )
        exp_ts = int(time.time()) + STAFF_SESSION_TTL_SECONDS
        token = _sign_staff_token(user_row["username"], user_row["rol"], exp_ts)
        response.set_cookie(
            key=STAFF_COOKIE_NAME,
            value=token,
            httponly=True,
            samesite="lax",
            max_age=STAFF_SESSION_TTL_SECONDS,
            path="/",
        )
        return {
            "authenticated": True,
            "username": user_row["username"],
            "rol": user_row["rol"],
        }

    @application.get("/api/staff/me")
    def staff_me(user: dict[str, str] = Depends(require_staff)) -> dict[str, str]:
        return user

    @application.post("/api/staff/logout")
    def staff_logout(response: Response) -> dict[str, Any]:
        response.delete_cookie(key=STAFF_COOKIE_NAME, path="/")
        return {"authenticated": False}

    @application.get("/api/staff/solicitudes", dependencies=[Depends(require_staff)])
    def staff_list_solicitudes(
        estado: str | None = Query(default=None, max_length=20),
    ) -> dict[str, Any]:
        with get_connection() as conn:
            if estado and estado.strip():
                rows = conn.execute(
                    "SELECT * FROM solicitudes WHERE estado = ? ORDER BY id DESC",
                    (estado.strip(),),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM solicitudes ORDER BY id DESC"
                ).fetchall()
        items = [dict(row) for row in rows]
        return {"items": items, "total": len(items)}

    @application.patch("/api/staff/solicitudes/{solicitud_id}")
    def staff_update_solicitud(
        solicitud_id: int,
        payload: SolicitudEstadoUpdate,
        user: dict[str, str] = Depends(require_staff),
    ) -> dict[str, Any]:
        with get_connection() as conn:
            existing = conn.execute(
                "SELECT * FROM solicitudes WHERE id = ?", (solicitud_id,)
            ).fetchone()
            if existing is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Solicitud no encontrada.",
                )

            set_clauses = ["estado = ?"]
            params: list[Any] = [payload.estado]

            if payload.motivo_cierre is not None:
                set_clauses.append("motivo_cierre = ?")
                params.append(payload.motivo_cierre.strip())
            if payload.recuperada_recordatorio is not None:
                set_clauses.append("recuperada_recordatorio = ?")
                params.append(1 if payload.recuperada_recordatorio else 0)
            if payload.venta_cruzada is not None:
                set_clauses.append("venta_cruzada = ?")
                params.append(1 if payload.venta_cruzada else 0)
            if payload.version_recordatorio is not None:
                set_clauses.append("version_recordatorio = ?")
                params.append(payload.version_recordatorio)

            # Descontar stock una sola vez al confirmar venta
            if (
                payload.estado == "confirmada"
                and int(existing["stock_descontado"] or 0) == 0
                and existing["referencia_repuesto"]
            ):
                conn.execute(
                    """
                    UPDATE repuestos
                    SET stock = MAX(0, stock - ?), updated_at = ?
                    WHERE UPPER(referencia) = UPPER(?)
                    """,
                    (
                        int(existing["cantidad"]),
                        _utc_now_iso(),
                        existing["referencia_repuesto"],
                    ),
                )
                set_clauses.append("stock_descontado = 1")

            params.append(solicitud_id)
            conn.execute(
                f"UPDATE solicitudes SET {', '.join(set_clauses)} WHERE id = ?",
                params,
            )
            log_audit(
                conn,
                user,
                "actualizar_solicitud",
                "solicitudes",
                solicitud_id,
                f"estado={payload.estado}; motivo={payload.motivo_cierre or ''}",
            )
            row = conn.execute(
                "SELECT * FROM solicitudes WHERE id = ?", (solicitud_id,)
            ).fetchone()
        return dict(row)

    @application.post(
        "/api/staff/inventario",
        status_code=status.HTTP_201_CREATED,
    )
    def staff_create_repuesto(
        payload: RepuestoCreate,
        user: dict[str, str] = Depends(require_gerencia),
    ) -> dict[str, Any]:
        now = _utc_now_iso()
        try:
            with get_connection() as conn:
                cur = conn.execute(
                    """
                    INSERT INTO repuestos (
                        referencia, nombre, marca_vehiculo, modelo_vehiculo,
                        anio_desde, anio_hasta, stock, precio_particular,
                        precio_taller, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        payload.referencia,
                        payload.nombre,
                        payload.marca_vehiculo,
                        payload.modelo_vehiculo,
                        payload.anio_desde,
                        payload.anio_hasta,
                        payload.stock,
                        payload.precio_particular,
                        payload.precio_taller,
                        now,
                    ),
                )
                repuesto_id = int(cur.lastrowid)
                log_audit(
                    conn,
                    user,
                    "crear_repuesto",
                    "repuestos",
                    repuesto_id,
                    f"referencia={payload.referencia}; stock={payload.stock}",
                )
                row = conn.execute(
                    "SELECT * FROM repuestos WHERE id = ?", (repuesto_id,)
                ).fetchone()
        except sqlite3.IntegrityError:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Ya existe un repuesto con esa referencia.",
            )
        return dict(row)

    @application.patch("/api/staff/inventario/{repuesto_id}")
    def staff_update_repuesto(
        repuesto_id: int,
        payload: RepuestoUpdate,
        user: dict[str, str] = Depends(require_staff),
    ) -> dict[str, Any]:
        updates = payload.model_dump(exclude_none=True)
        if not updates:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No se enviaron campos para actualizar.",
            )
        # Regla de seguridad (guia-avanzado): solo gerencia puede cambiar precios
        if user["rol"] != "gerencia" and (
            "precio_particular" in updates or "precio_taller" in updates
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Solo gerencia puede modificar precios del inventario.",
            )
        allowed_cols = {
            "nombre",
            "marca_vehiculo",
            "modelo_vehiculo",
            "anio_desde",
            "anio_hasta",
            "stock",
            "precio_particular",
            "precio_taller",
        }
        set_clauses: list[str] = []
        params: list[Any] = []
        for col, val in updates.items():
            if col in allowed_cols:
                set_clauses.append(f"{col} = ?")
                params.append(val.strip() if isinstance(val, str) else val)
        set_clauses.append("updated_at = ?")
        params.append(_utc_now_iso())
        params.append(repuesto_id)

        with get_connection() as conn:
            cur = conn.execute(
                f"UPDATE repuestos SET {', '.join(set_clauses)} WHERE id = ?",
                params,
            )
            if cur.rowcount == 0:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Repuesto no encontrado.",
                )
            log_audit(
                conn,
                user,
                "actualizar_repuesto",
                "repuestos",
                repuesto_id,
                ", ".join(f"{k}={v}" for k, v in updates.items()),
            )
            row = conn.execute(
                "SELECT * FROM repuestos WHERE id = ?", (repuesto_id,)
            ).fetchone()
        return dict(row)

    @application.get("/api/staff/auditoria")
    def staff_list_auditoria(
        limit: int = Query(default=50, ge=1, le=200),
        _user: dict[str, str] = Depends(require_staff),
    ) -> dict[str, Any]:
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM auditoria ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        items = [dict(r) for r in rows]
        return {"items": items, "total": len(items)}

    @application.post("/api/staff/backup", status_code=status.HTTP_201_CREATED)
    def staff_create_backup(
        user: dict[str, str] = Depends(require_gerencia),
    ) -> dict[str, Any]:
        backup_path = create_sqlite_backup()
        with get_connection() as conn:
            log_audit(
                conn,
                user,
                "respaldo_sqlite",
                "sistema",
                backup_path.name,
                f"Respaldo generado en {backup_path.name}",
            )
        return {
            "status": "ok",
            "backup_file": backup_path.name,
            "backup_path": str(backup_path),
            "created_at": _utc_now_iso(),
        }

    @application.get("/api/kpis")
    def get_kpis() -> dict[str, Any]:
        return compute_kpis()

    @application.get("/api/pqr")
    def get_pqr(q: str | None = Query(default=None, max_length=100)) -> dict[str, Any]:
        with get_connection() as conn:
            if q and q.strip():
                pattern = f"%{q.strip()}%"
                rows = conn.execute(
                    "SELECT * FROM base_conocimiento WHERE pregunta LIKE ? OR respuesta LIKE ? OR categoria LIKE ? ORDER BY id ASC",
                    (pattern, pattern, pattern),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM base_conocimiento ORDER BY id ASC"
                ).fetchall()
        items = [dict(r) for r in rows]
        return {"items": items, "total": len(items)}

    @application.get("/api/staff/rfm")
    def staff_get_rfm(
        _user: dict[str, str] = Depends(require_gerencia),
    ) -> dict[str, Any]:
        """Cartera RFM exclusiva de gerencia + alertas de punto de reorden (INV-01)."""
        with get_connection() as conn:
            solicitudes = [
                dict(r) for r in conn.execute("SELECT * FROM solicitudes").fetchall()
            ]
            repuestos = [
                dict(r) for r in conn.execute("SELECT * FROM repuestos").fetchall()
            ]

        inv_by_ref = {r["referencia"].upper(): r for r in repuestos}
        clientes: dict[str, dict[str, Any]] = {}
        for s in solicitudes:
            key = s["email"].lower()
            entry = clientes.setdefault(
                key,
                {
                    "email": key,
                    "nombre": s["nombre"],
                    "tipo_cliente": s["tipo_cliente"],
                    "frecuencia": 0,
                    "confirmadas": 0,
                    "valor_cop": 0.0,
                },
            )
            entry["frecuencia"] += 1
            if s["estado"] == "confirmada":
                entry["confirmadas"] += 1
                rep = inv_by_ref.get((s.get("referencia_repuesto") or "").upper())
                if rep:
                    unit = (
                        float(rep["precio_taller"])
                        if s["tipo_cliente"] == "taller"
                        else float(rep["precio_particular"])
                    )
                    entry["valor_cop"] += unit * int(s["cantidad"])

        segmentos = {
            "Campeones": {"clientes": 0, "valor_cop": 0.0},
            "Recurrentes": {"clientes": 0, "valor_cop": 0.0},
            "Nuevos / En Riesgo": {"clientes": 0, "valor_cop": 0.0},
        }
        for c in clientes.values():
            if c["confirmadas"] >= 2 or c["valor_cop"] >= 500000:
                seg = "Campeones"
            elif c["confirmadas"] == 1 or c["frecuencia"] >= 2:
                seg = "Recurrentes"
            else:
                seg = "Nuevos / En Riesgo"
            segmentos[seg]["clientes"] += 1
            segmentos[seg]["valor_cop"] += c["valor_cop"]

        reorden = [
            {"referencia": r["referencia"], "nombre": r["nombre"], "stock": int(r["stock"])}
            for r in repuestos
            if int(r["stock"]) <= 5
        ]
        return {
            "segmentos": [
                {
                    "segmento": name,
                    "clientes": vals["clientes"],
                    "valor_cop": int(round(vals["valor_cop"])),
                }
                for name, vals in segmentos.items()
            ],
            "punto_reorden_umbral": 5,
            "punto_reorden_alertas": len(reorden),
            "skus_reorden": reorden,
        }

    @application.get("/api/kpis/marketing")
    def get_kpis_marketing() -> dict[str, Any]:
        """Panel Marketing: costo por venta, escenario -20% inversion y alertas ROAS."""
        kpis = compute_kpis()
        campanas_out: list[dict[str, Any]] = []
        alertas: list[dict[str, Any]] = []
        for c in kpis.get("roas_por_campana", []):
            inv = float(c["inversion_cop"])
            ing = float(c["ingresos_confirmados_cop"])
            conf = int(c["confirmadas"])
            cpv = int(round(inv / conf)) if conf > 0 else 0
            inv_m20 = int(round(inv * 0.80))
            roas_m20 = round(ing / inv_m20, 2) if inv_m20 > 0 else 0.0
            item = {
                **c,
                "costo_por_venta_cop": cpv,
                "escenario_menos_20_inversion_cop": inv_m20,
                "roas_escenario_menos_20": roas_m20,
            }
            campanas_out.append(item)
            if item["alerta_roas"]:
                alertas.append(
                    {
                        "codigo": item["codigo"],
                        "roas_actual": item["roas"],
                        "umbral_roas": item["umbral_roas"],
                    }
                )
        return {
            "campanas": campanas_out,
            "alertas_roas": alertas,
        }

    @application.get("/reporte")
    def get_reporte(format: Literal["json", "csv"] = Query(default="json")) -> Any:
        kpis = compute_kpis()
        with get_connection() as conn:
            solicitudes = [
                dict(row)
                for row in conn.execute(
                    "SELECT * FROM solicitudes ORDER BY id DESC"
                ).fetchall()
            ]
            inventario = [
                dict(row)
                for row in conn.execute(
                    "SELECT * FROM repuestos ORDER BY referencia ASC"
                ).fetchall()
            ]

        inv_by_ref = {item["referencia"].upper(): item for item in inventario}
        roas_by_camp = {
            c["codigo"].upper(): c["roas"] for c in kpis.get("roas_por_campana", [])
        }

        if format == "csv":
            buffer = io.StringIO()
            fieldnames = [
                "solicitud_id",
                "created_at",
                "nombre",
                "tipo_cliente",
                "canal",
                "codigo_campana",
                "referencia_repuesto",
                "repuesto_solicitado",
                "marca_vehiculo",
                "modelo_vehiculo",
                "anio_vehiculo",
                "cantidad",
                "estado",
                "motivo_cierre",
                "es_automatica",
                "vigencia_horas",
                "tiempo_respuesta_seg",
                "urgencia",
                "recuperada_recordatorio",
                "venta_cruzada",
                "version_recordatorio",
                "ley_1581_aceptada",
                "ley_1581_fecha",
                "make_estado",
                "stock_actual",
                "precio_unitario_cop",
                "valor_estimado_cop",
                "tasa_conversion_pct",
                "skus_sin_stock",
                "roas_campana",
            ]
            writer = csv.DictWriter(buffer, fieldnames=fieldnames)
            writer.writeheader()
            for sol in solicitudes:
                ref_key = (sol.get("referencia_repuesto") or "").upper()
                rep = inv_by_ref.get(ref_key)
                precio_unit = 0.0
                stock_actual = ""
                if rep:
                    precio_unit = (
                        float(rep["precio_taller"])
                        if sol["tipo_cliente"] == "taller"
                        else float(rep["precio_particular"])
                    )
                    stock_actual = int(rep["stock"])
                camp_code = (sol.get("codigo_campana") or "").upper()
                writer.writerow(
                    {
                        "solicitud_id": sol["id"],
                        "created_at": sol["created_at"],
                        "nombre": sol["nombre"],
                        "tipo_cliente": sol["tipo_cliente"],
                        "canal": sol.get("canal") or "web",
                        "codigo_campana": camp_code,
                        "referencia_repuesto": sol.get("referencia_repuesto") or "",
                        "repuesto_solicitado": sol["repuesto_solicitado"],
                        "marca_vehiculo": sol["marca_vehiculo"],
                        "modelo_vehiculo": sol["modelo_vehiculo"],
                        "anio_vehiculo": sol["anio_vehiculo"],
                        "cantidad": sol["cantidad"],
                        "estado": sol["estado"],
                        "motivo_cierre": sol.get("motivo_cierre") or "",
                        "es_automatica": int(sol.get("es_automatica") or 0),
                        "vigencia_horas": int(sol.get("vigencia_horas") or 48),
                        "tiempo_respuesta_seg": int(sol.get("tiempo_respuesta_seg") or 1),
                        "urgencia": sol.get("urgencia") or "normal",
                        "recuperada_recordatorio": int(sol.get("recuperada_recordatorio") or 0),
                        "venta_cruzada": int(sol.get("venta_cruzada") or 0),
                        "version_recordatorio": sol.get("version_recordatorio") or "ninguna",
                        "ley_1581_aceptada": sol["ley_1581_aceptada"],
                        "ley_1581_fecha": sol["ley_1581_fecha"],
                        "make_estado": sol["make_estado"],
                        "stock_actual": stock_actual,
                        "precio_unitario_cop": int(round(precio_unit)),
                        "valor_estimado_cop": int(round(precio_unit * int(sol["cantidad"]))),
                        "tasa_conversion_pct": int(round(kpis["tasa_conversion_pct"])),
                        "skus_sin_stock": kpis["skus_sin_stock"],
                        "roas_campana": int(round(roas_by_camp.get(camp_code, 0.0) * 100)),
                    }
                )
            return Response(
                content=buffer.getvalue(),
                media_type="text/csv; charset=utf-8",
                headers={
                    "Content-Disposition": "attachment; filename=carsystem_reporte.csv"
                },
            )

        return {
            "generated_at": _utc_now_iso(),
            "kpis": kpis,
            "solicitudes": solicitudes,
            "inventario": inventario,
        }

    return application


app = create_app()
