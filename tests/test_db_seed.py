from fastapi.testclient import TestClient


def test_seed_inventory_is_idempotent_and_preserves_updates(tmp_path, monkeypatch):
    db_file = tmp_path / "test.db"
    monkeypatch.setenv("CARSYSTEM_DB_PATH", str(db_file))
    from app import get_connection, init_db, seed_inventory_from_csv

    init_db()
    inserted_first = seed_inventory_from_csv("csv/inventario.csv")
    assert inserted_first == 13

    with get_connection() as conn:
        conn.execute("UPDATE repuestos SET stock = 99 WHERE referencia = 'FR-101'")

    inserted_second = seed_inventory_from_csv("csv/inventario.csv")
    assert inserted_second == 0

    with get_connection() as conn:
        row = conn.execute(
            "SELECT stock FROM repuestos WHERE referencia = 'FR-101'"
        ).fetchone()
    assert row["stock"] == 99


def test_health_includes_security_headers(tmp_path, monkeypatch):
    monkeypatch.setenv("CARSYSTEM_DB_PATH", str(tmp_path / "test.db"))
    from app import create_app

    client = TestClient(create_app())
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"
    assert res.headers["X-Content-Type-Options"] == "nosniff"
    assert res.headers["X-Frame-Options"] == "DENY"
    assert "Referrer-Policy" in res.headers
