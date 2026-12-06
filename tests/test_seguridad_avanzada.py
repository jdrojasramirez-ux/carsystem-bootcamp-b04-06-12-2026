from pathlib import Path
from fastapi.testclient import TestClient


def test_pbkdf2_password_hashing_and_role_based_price_protection(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("CARSYSTEM_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("STAFF_PASSWORD", "gerencia-segura-2026")
    monkeypatch.setenv("ASESOR_PASSWORD", "asesor-seguro-2026")
    monkeypatch.setenv("STAFF_SESSION_SECRET", "hmac-secret-roles-test")
    from app import create_app, get_connection

    with TestClient(create_app()) as client:
        # Verificar que usuarios se guardan con hash PBKDF2 (nunca texto plano)
        with get_connection() as conn:
            rows = conn.execute("SELECT username, rol, password_hash FROM usuarios").fetchall()
        users = {r["username"]: dict(r) for r in rows}
        assert "gerencia" in users and users["gerencia"]["rol"] == "gerencia"
        assert "asesor" in users and users["asesor"]["rol"] == "asesor"
        assert users["gerencia"]["password_hash"].startswith("pbkdf2_sha256$")
        assert "gerencia-segura-2026" not in users["gerencia"]["password_hash"]

        # Login como asesor
        login_asesor = client.post(
            "/api/staff/login",
            json={"username": "asesor", "password": "asesor-seguro-2026"},
        )
        assert login_asesor.status_code == 200
        assert login_asesor.json()["rol"] == "asesor"

        # Asesor PUEDE actualizar stock
        ok_stock = client.patch("/api/staff/inventario/1", json={"stock": 25})
        assert ok_stock.status_code == 200
        assert ok_stock.json()["stock"] == 25

        # Asesor NO PUEDE cambiar precios (403 Forbidden)
        forbid_price = client.patch(
            "/api/staff/inventario/1", json={"precio_particular": 999999}
        )
        assert forbid_price.status_code == 403

        # Login como gerencia SI PUEDE cambiar precios
        login_ger = client.post(
            "/api/staff/login",
            json={"username": "gerencia", "password": "gerencia-segura-2026"},
        )
        assert login_ger.status_code == 200
        assert login_ger.json()["rol"] == "gerencia"

        ok_price = client.patch(
            "/api/staff/inventario/1", json={"precio_particular": 135000}
        )
        assert ok_price.status_code == 200
        assert ok_price.json()["precio_particular"] == 135000


def test_audit_log_records_user_role_and_timestamp(tmp_path, monkeypatch):
    monkeypatch.setenv("CARSYSTEM_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("STAFF_PASSWORD", "gerencia-segura-2026")
    monkeypatch.setenv("ASESOR_PASSWORD", "asesor-seguro-2026")
    monkeypatch.setenv("STAFF_SESSION_SECRET", "hmac-secret-audit-test")
    from app import create_app

    with TestClient(create_app()) as client:
        assert (
            client.post(
                "/api/staff/login",
                json={"username": "asesor", "password": "asesor-seguro-2026"},
            ).status_code
            == 200
        )
        assert client.patch("/api/staff/inventario/1", json={"stock": 30}).status_code == 200

        # Auditoria contiene usuario, rol y timestamp
        aud_res = client.get("/api/staff/auditoria")
        assert aud_res.status_code == 200
        items = aud_res.json()["items"]
        assert len(items) >= 1
        assert items[0]["usuario"] == "asesor"
        assert items[0]["rol"] == "asesor"
        assert items[0]["entidad"] == "repuestos"
        assert items[0]["created_at"]


def test_sqlite_backup_and_restore_roundtrip(tmp_path, monkeypatch):
    db_file = tmp_path / "test.db"
    backup_dir = tmp_path / "backups"
    monkeypatch.setenv("CARSYSTEM_DB_PATH", str(db_file))
    monkeypatch.setenv("CARSYSTEM_BACKUP_DIR", str(backup_dir))
    monkeypatch.setenv("STAFF_PASSWORD", "gerencia-segura-2026")
    monkeypatch.setenv("STAFF_SESSION_SECRET", "hmac-secret-backup-test")
    from app import create_app, get_connection, restore_sqlite_backup

    with TestClient(create_app()) as client:
        assert (
            client.post(
                "/api/staff/login",
                json={"username": "gerencia", "password": "gerencia-segura-2026"},
            ).status_code
            == 200
        )
        assert client.patch("/api/staff/inventario/1", json={"stock": 77}).status_code == 200

        bk_res = client.post("/api/staff/backup")
        assert bk_res.status_code == 201
        bk_path = Path(bk_res.json()["backup_path"])
        assert bk_path.exists()

        # Simular corrupcion / cambio posterior
        assert client.patch("/api/staff/inventario/1", json={"stock": 1}).status_code == 200
        restore_sqlite_backup(bk_path, db_file)

        with get_connection() as conn:
            restored = conn.execute("SELECT stock FROM repuestos WHERE id = 1").fetchone()
        assert restored["stock"] == 77
