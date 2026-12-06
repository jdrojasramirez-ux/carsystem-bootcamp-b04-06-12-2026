from fastapi.testclient import TestClient


def test_root_serves_index_html_with_required_tabs_and_no_unsafe_innerhtml(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("CARSYSTEM_DB_PATH", str(tmp_path / "test.db"))
    from app import create_app

    with TestClient(create_app()) as client:
        res = client.get("/")
        assert res.status_code == 200
        assert "text/html" in res.headers["content-type"]
        html = res.text

        assert "Catálogo" in html
        assert "Solicitar cotización" in html
        assert "Bandeja Staff" in html
        assert "Ley 1581" in html
        assert "/reporte?format=csv" in html

        # Anti-XSS: el frontend no debe asignar innerHTML ni insertAdjacentHTML
        assert "innerHTML" not in html
        assert "outerHTML" not in html
        assert "insertAdjacentHTML" not in html
        assert "textContent" in html
