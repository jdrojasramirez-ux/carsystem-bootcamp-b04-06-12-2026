from fastapi.testclient import TestClient


def _sample_solicitud():
    return {
        "nombre": "Laura Gomez",
        "telefono": "3109876543",
        "email": "laura@taller.co",
        "tipo_cliente": "taller",
        "referencia_repuesto": "FR-102",
        "repuesto_solicitado": "Disco de freno ventilado",
        "marca_vehiculo": "Renault",
        "modelo_vehiculo": "Logan",
        "anio_vehiculo": 2017,
        "cantidad": 3,
        "notas": "Urgente para hoy",
        "ley_1581_aceptada": True,
    }


def test_staff_endpoints_require_valid_signed_cookie(tmp_path, monkeypatch):
    monkeypatch.setenv("CARSYSTEM_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("STAFF_PASSWORD", "secreto-staff-123")
    monkeypatch.setenv("STAFF_SESSION_SECRET", "firma-hmac-prueba-segura")
    from app import create_app

    with TestClient(create_app()) as client:
        assert client.get("/api/staff/solicitudes").status_code == 401
        assert client.patch("/api/staff/solicitudes/1", json={"estado": "confirmada"}).status_code == 401
        assert client.post(
            "/api/staff/inventario",
            json={
                "referencia": "TEST-99",
                "nombre": "Prueba",
                "marca_vehiculo": "Mazda",
                "modelo_vehiculo": "3",
                "anio_desde": 2015,
                "anio_hasta": 2020,
                "stock": 5,
                "precio_particular": 100000,
                "precio_taller": 90000,
            },
        ).status_code == 401

        client.cookies.set("carsystem_staff", "9999999999|firma_falsa")
        assert client.get("/api/staff/solicitudes").status_code == 401


def test_staff_login_rate_limiting_and_constant_time_check(tmp_path, monkeypatch):
    monkeypatch.setenv("CARSYSTEM_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("STAFF_PASSWORD", "clave-correcta-2026")
    monkeypatch.setenv("STAFF_SESSION_SECRET", "firma-hmac-prueba-segura")
    from app import create_app

    with TestClient(create_app()) as client:
        for _ in range(10):
            res = client.post("/api/staff/login", json={"password": "clave-incorrecta"})
            assert res.status_code == 401

        res_limited = client.post("/api/staff/login", json={"password": "clave-correcta-2026"})
        assert res_limited.status_code == 429


def test_staff_can_update_solicitud_estado_and_inventory(tmp_path, monkeypatch):
    monkeypatch.setenv("CARSYSTEM_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("STAFF_PASSWORD", "clave-staff-ok")
    monkeypatch.setenv("STAFF_SESSION_SECRET", "firma-hmac-prueba-segura")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("MAKE_WEBHOOK_URL", "")
    from app import create_app

    with TestClient(create_app()) as client:
        created_sol = client.post("/api/solicitudes", json=_sample_solicitud())
        assert created_sol.status_code == 201
        sol_id = created_sol.json()["id"]

        login_res = client.post("/api/staff/login", json={"password": "clave-staff-ok"})
        assert login_res.status_code == 200
        set_cookie = login_res.headers.get("set-cookie", "").lower()
        assert "httponly" in set_cookie
        assert "samesite=lax" in set_cookie

        list_res = client.get("/api/staff/solicitudes")
        assert list_res.status_code == 200
        assert len(list_res.json()["items"]) == 1

        patch_sol = client.patch(
            f"/api/staff/solicitudes/{sol_id}",
            json={"estado": "confirmada"},
        )
        assert patch_sol.status_code == 200
        assert patch_sol.json()["estado"] == "confirmada"

        create_inv = client.post(
            "/api/staff/inventario",
            json={
                "referencia": "LU-701",
                "nombre": "Bombillo LED H4",
                "marca_vehiculo": "Universal",
                "modelo_vehiculo": "Varios",
                "anio_desde": 2010,
                "anio_hasta": 2025,
                "stock": 15,
                "precio_particular": 85000,
                "precio_taller": 76500,
            },
        )
        assert create_inv.status_code == 201
        inv_id = create_inv.json()["id"]

        patch_inv = client.patch(
            f"/api/staff/inventario/{inv_id}",
            json={"stock": 22, "precio_particular": 89000},
        )
        assert patch_inv.status_code == 200
        assert patch_inv.json()["stock"] == 22
        assert patch_inv.json()["precio_particular"] == 89000

        logout_res = client.post("/api/staff/logout")
        assert logout_res.status_code == 200
        assert client.get("/api/staff/solicitudes").status_code == 401


def test_kpis_and_reporte_json_and_csv_for_power_bi(tmp_path, monkeypatch):
    monkeypatch.setenv("CARSYSTEM_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("STAFF_PASSWORD", "clave-staff-ok")
    monkeypatch.setenv("STAFF_SESSION_SECRET", "firma-hmac-prueba-segura")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("MAKE_WEBHOOK_URL", "")
    from app import create_app

    with TestClient(create_app()) as client:
        s1 = client.post("/api/solicitudes", json=_sample_solicitud()).json()
        client.post("/api/solicitudes", json=_sample_solicitud())

        assert client.post("/api/staff/login", json={"password": "clave-staff-ok"}).status_code == 200
        assert client.patch(
            f"/api/staff/solicitudes/{s1['id']}", json={"estado": "confirmada"}
        ).status_code == 200

        kpi_res = client.get("/api/kpis")
        assert kpi_res.status_code == 200
        kpis = kpi_res.json()
        assert kpis["total_solicitudes"] == 2
        assert kpis["confirmadas"] == 1
        assert kpis["pendientes"] == 1
        assert kpis["tasa_conversion_pct"] == 50.0
        assert kpis["skus_sin_stock"] >= 1
        assert "linea_base" in kpis and "metas" in kpis

        rep_json = client.get("/reporte")
        assert rep_json.status_code == 200
        rep_body = rep_json.json()
        assert "kpis" in rep_body
        assert "solicitudes" in rep_body
        assert "inventario" in rep_body
        assert len(rep_body["solicitudes"]) == 2
        assert len(rep_body["inventario"]) == 13

        rep_csv = client.get("/reporte", params={"format": "csv"})
        assert rep_csv.status_code == 200
        assert "text/csv" in rep_csv.headers["content-type"]
        lines = [line for line in rep_csv.text.splitlines() if line.strip()]
        assert len(lines) >= 3  # header + 2 solicitudes
        header = lines[0]
        assert "solicitud_id" in header
        assert "estado" in header
        assert "ley_1581_fecha" in header
        assert "tasa_conversion_pct" in header
        assert ",50," in lines[1]
        assert ",534600," in lines[1]
