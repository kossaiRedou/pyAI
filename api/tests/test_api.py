"""Tests de l'API avec le TestClient de FastAPI (pas besoin de lancer le serveur)."""
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

#tester la bonne santé de l'api
def test_health():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"

#tester le nottayge
def test_clean():
    resp = client.post("/clean", json={"texts": ["@bob I feel sooo alone 😔 #Depression"]})
    assert resp.status_code == 200
    result = resp.json()[0]
    assert result["clean_text"] == "I feel soo alone Depression"
    assert result["hashtags"] == ["depression"]

# tester le refus de textes vides
def test_clean_rejects_empty_list():
    # Pydantic refuse une liste vide -> 422 Unprocessable Entity
    assert client.post("/clean", json={"texts": []}).status_code == 422