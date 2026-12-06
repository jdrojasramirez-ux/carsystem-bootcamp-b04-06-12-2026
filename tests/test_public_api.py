from fastapi.testclient import TestClient


def _base_solicitud_payload(**overrides):
    data = {
        "nombre": "Carlos Perez",
        "telefono": "3001234567",
        "email": "carlos@example.com",
        "tipo_cliente": "particular",
        "referencia_repuesto": "FR-101",
        "repuesto_solicitado": "Pastillas de freno delanteras",
        "marca_vehiculo": "Mazda",
        "modelo_vehiculo": "Mazda 3",
        "anio_vehiculo": 2018,
        "cantidad": 2,
        "notas": "Entrega en Bogota",
        "ley_1581_aceptada": True,
    }
    data.update(overrides)
    return data


def test_catalogo_filters_by_query_marca_and_stock(tmp_path, monkeypatch):
    monkeypatch.setenv("CARSYSTEM_DB_PATH", str(tmp_path / "test.db"))
    from app import create_app

    with TestClient(create_app()) as client:
        res_all = client.get("/api/catalogo")
        assert res_all.status_code == 200
        items_all = res_all.json()["items"]
        assert len(items_all) == 13

        res_q = client.get("/api/catalogo", params={"q": "FR-101"})
        assert res_q.status_code == 200
        items_q = res_q.json()["items"]
        assert len(items_q) == 1
        assert items_q[0]["referencia"] == "FR-101"

        res_marca = client.get("/api/catalogo", params={"marca": "Renault"})
        assert res_marca.status_code == 200
        items_marca = res_marca.json()["items"]
        assert len(items_marca) >= 4
        assert all("renault" in item["marca_vehiculo"].lower() for item in items_marca)

        res_disp = client.get("/api/catalogo", params={"disponible": "true"})
        assert res_disp.status_code == 200
        items_disp = res_disp.json()["items"]
        assert len(items_disp) == 12
        assert all(item["stock"] > 0 for item in items_disp)


def test_solicitud_rejects_without_ley_1581(tmp_path, monkeypatch):
    monkeypatch.setenv("CARSYSTEM_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("MAKE_WEBHOOK_URL", "")
    from app import create_app, get_connection

    with TestClient(create_app()) as client:
        res = client.post(
            "/api/solicitudes",
            json=_base_solicitud_payload(ley_1581_aceptada=False),
        )
        assert res.status_code == 400
        assert "1581" in res.json()["detail"]

    with get_connection() as conn:
        count = conn.execute("SELECT COUNT(*) AS c FROM solicitudes").fetchone()["c"]
    assert count == 0


def test_solicitud_rejects_invalid_pydantic_payload(tmp_path, monkeypatch):
    monkeypatch.setenv("CARSYSTEM_DB_PATH", str(tmp_path / "test.db"))
    from app import create_app

    with TestClient(create_app()) as client:
        res_qty = client.post(
            "/api/solicitudes",
            json=_base_solicitud_payload(cantidad=0),
        )
        assert res_qty.status_code == 422

        payload_missing = _base_solicitud_payload()
        del payload_missing["nombre"]
        res_missing = client.post("/api/solicitudes", json=payload_missing)
        assert res_missing.status_code == 422


def test_solicitud_succeeds_with_local_fallback_when_gemini_and_make_missing(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("CARSYSTEM_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("MAKE_WEBHOOK_URL", "")
    from app import create_app, get_connection

    with TestClient(create_app()) as client:
        res = client.post("/api/solicitudes", json=_base_solicitud_payload())
        assert res.status_code == 201
        body = res.json()
        assert body["id"] >= 1
        assert body["estado"] == "pendiente"
        assert body["make_estado"] == "omitido"
        assert body["ley_1581_fecha"]
        assert "128" in body["respuesta_ia"] or "128,000" in body["respuesta_ia"] or "128.000" in body["respuesta_ia"]

    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM solicitudes WHERE id = ?", (body["id"],)
        ).fetchone()
    assert row is not None
    assert row["ley_1581_aceptada"] == 1
    assert row["ley_1581_fecha"] == body["ley_1581_fecha"]
    assert row["make_estado"] == "omitido"


def test_solicitudes_rate_limiting_returns_429(tmp_path, monkeypatch):
    monkeypatch.setenv("CARSYSTEM_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("MAKE_WEBHOOK_URL", "")
    from app import create_app

    with TestClient(create_app()) as client:
        for _ in range(20):
            res = client.post("/api/solicitudes", json=_base_solicitud_payload())
            assert res.status_code == 201
        res_limited = client.post("/api/solicitudes", json=_base_solicitud_payload())
        assert res_limited.status_code == 429
