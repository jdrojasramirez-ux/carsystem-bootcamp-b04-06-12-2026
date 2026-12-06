from fastapi.testclient import TestClient


def _solicitud_payload(**overrides):
    data = {
        "nombre": "Ana Martinez",
        "telefono": "3005551122",
        "email": "ana@taller.co",
        "tipo_cliente": "taller",
        "canal": "whatsapp",
        "codigo_campana": "WA-CMP01",
        "referencia_repuesto": "FR-101",
        "repuesto_solicitado": "Pastillas de freno delanteras",
        "marca_vehiculo": "Mazda",
        "modelo_vehiculo": "Mazda 3",
        "anio_vehiculo": 2019,
        "cantidad": 2,
        "notas": "Requiere despacho rapido",
        "ley_1581_aceptada": True,
    }
    data.update(overrides)
    return data


def test_auto_reply_vs_out_of_stock_urgency_and_timing(tmp_path, monkeypatch):
    monkeypatch.setenv("CARSYSTEM_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("MAKE_WEBHOOK_URL", "")
    from app import create_app

    with TestClient(create_app()) as client:
        # Con existencias (FR-101 tiene stock 12) -> respuesta automatica
        res_auto = client.post("/api/solicitudes", json=_solicitud_payload())
        assert res_auto.status_code == 201
        body_auto = res_auto.json()
        assert body_auto["canal"] == "whatsapp"
        assert body_auto["codigo_campana"] == "WA-CMP01"
        assert body_auto["es_automatica"] == 1
        assert body_auto["vigencia_horas"] == 48
        assert body_auto["respondida_at"]
        assert body_auto["tiempo_respuesta_seg"] >= 0
        assert body_auto["urgencia"] == "normal"

        # Sin existencias (INV-01 tiene stock 0) -> requiere asesor + urgencia alta
        res_oos = client.post(
            "/api/solicitudes",
            json=_solicitud_payload(
                referencia_repuesto="INV-01",
                repuesto_solicitado="Bujia Iridium",
                notas="Urgente carro varado hoy",
                tipo_cliente="particular",
                canal="web",
                codigo_campana="IG-LANZ01",
            ),
        )
        assert res_oos.status_code == 201
        body_oos = res_oos.json()
        assert body_oos["es_automatica"] == 0
        assert body_oos["urgencia"] == "alta"


def test_confirmar_descuenta_stock_una_vez_y_guarda_motivo_y_seguimiento(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("CARSYSTEM_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("STAFF_PASSWORD", "staff-clave-segura")
    monkeypatch.setenv("STAFF_SESSION_SECRET", "hmac-secreto-test")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("MAKE_WEBHOOK_URL", "")
    from app import create_app, get_connection

    with TestClient(create_app()) as client:
        sol = client.post(
            "/api/solicitudes",
            json=_solicitud_payload(referencia_repuesto="FR-101", cantidad=3),
        ).json()
        assert client.post("/api/staff/login", json={"password": "staff-clave-segura"}).status_code == 200

        # Confirmar con motivo, recuperada, venta cruzada y version A
        patch1 = client.patch(
            f"/api/staff/solicitudes/{sol['id']}",
            json={
                "estado": "confirmada",
                "motivo_cierre": "Acepto precio y entrega",
                "recuperada_recordatorio": True,
                "venta_cruzada": True,
                "version_recordatorio": "A",
            },
        )
        assert patch1.status_code == 200
        updated = patch1.json()
        assert updated["motivo_cierre"] == "Acepto precio y entrega"
        assert updated["recuperada_recordatorio"] == 1
        assert updated["venta_cruzada"] == 1
        assert updated["version_recordatorio"] == "A"
        assert updated["stock_descontado"] == 1

        with get_connection() as conn:
            stock_after = conn.execute(
                "SELECT stock FROM repuestos WHERE referencia = 'FR-101'"
            ).fetchone()["stock"]
        assert stock_after == 9  # 12 - 3

        # Re-confirmar NO debe descontar stock dos veces
        patch2 = client.patch(
            f"/api/staff/solicitudes/{sol['id']}",
            json={"estado": "confirmada", "motivo_cierre": "Confirmacion reiterada"},
        )
        assert patch2.status_code == 200
        with get_connection() as conn:
            stock_after_2 = conn.execute(
                "SELECT stock FROM repuestos WHERE referencia = 'FR-101'"
            ).fetchone()["stock"]
        assert stock_after_2 == 9


def test_nine_indicators_in_kpis_and_reporte_csv(tmp_path, monkeypatch):
    monkeypatch.setenv("CARSYSTEM_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("STAFF_PASSWORD", "staff-clave-segura")
    monkeypatch.setenv("STAFF_SESSION_SECRET", "hmac-secreto-test")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("MAKE_WEBHOOK_URL", "")
    from app import create_app

    with TestClient(create_app()) as client:
        # 1) Taller, WA-CMP01, con stock -> confirmada con recordatorio A + venta cruzada
        s1 = client.post("/api/solicitudes", json=_solicitud_payload()).json()
        # 2) Particular, IG-LANZ01, sin stock -> cancelada con recordatorio B
        s2 = client.post(
            "/api/solicitudes",
            json=_solicitud_payload(
                tipo_cliente="particular",
                canal="web",
                codigo_campana="IG-LANZ01",
                referencia_repuesto="INV-01",
                repuesto_solicitado="Bujia Iridium",
            ),
        ).json()

        assert client.post("/api/staff/login", json={"password": "staff-clave-segura"}).status_code == 200
        assert client.patch(
            f"/api/staff/solicitudes/{s1['id']}",
            json={
                "estado": "confirmada",
                "motivo_cierre": "Cierre exitoso",
                "recuperada_recordatorio": True,
                "venta_cruzada": True,
                "version_recordatorio": "A",
            },
        ).status_code == 200
        assert client.patch(
            f"/api/staff/solicitudes/{s2['id']}",
            json={
                "estado": "cancelada",
                "motivo_cierre": "Sin stock inmediato",
                "version_recordatorio": "B",
            },
        ).status_code == 200

        kpis = client.get("/api/kpis").json()
        # 1. Mediana tiempo respuesta
        assert "mediana_tiempo_respuesta_seg" in kpis
        assert kpis["linea_base"]["tiempo_respuesta_min"] == 240
        # 2. Respuestas automaticas
        assert kpis["respuestas_automaticas_pct"] == 50.0
        # 3. Tasa cierre con linea base 45.8% (COT-01)
        assert kpis["tasa_conversion_pct"] == 50.0
        assert kpis["linea_base"]["tasa_conversion_pct"] == 45.8
        # 4. Cotizaciones con canal
        assert kpis["cotizaciones_con_canal_pct"] == 100.0
        # 5 y 6. Recuperadas y venta cruzada
        assert kpis["recuperadas_recordatorio"] == 1
        assert kpis["ventas_cruzadas"] == 1
        # 7. Conversion por segmento
        assert kpis["conversion_por_segmento"]["taller"]["tasa_pct"] == 100.0
        assert kpis["conversion_por_segmento"]["particular"]["tasa_pct"] == 0.0
        # 8. ROAS por campana
        assert len(kpis["roas_por_campana"]) >= 3
        wa_camp = next(c for c in kpis["roas_por_campana"] if c["codigo"] == "WA-CMP01")
        assert wa_camp["ingresos_confirmados_cop"] == 230400  # 115200 * 2 (tarifa taller)
        assert wa_camp["roas"] > 0
        # 9. Conversion por version A/B
        assert kpis["conversion_ab"]["A"]["tasa_pct"] == 100.0
        assert kpis["conversion_ab"]["B"]["tasa_pct"] == 0.0
        assert kpis["conversion_ab"]["ganadora"] == "A"

        # Verificar columnas nuevas en /reporte?format=csv para Power BI
        rep_csv = client.get("/reporte", params={"format": "csv"})
        assert rep_csv.status_code == 200
        header = rep_csv.text.splitlines()[0]
        for col in (
            "canal",
            "codigo_campana",
            "es_automatica",
            "tiempo_respuesta_seg",
            "urgencia",
            "motivo_cierre",
            "recuperada_recordatorio",
            "venta_cruzada",
            "version_recordatorio",
            "roas_campana",
        ):
            assert col in header
