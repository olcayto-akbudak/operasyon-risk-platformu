import io

import pytest
from fastapi.testclient import TestClient

from orp.api.main import app
from orp.data.prepare import load_processed

ADMIN = {"X-Admin-Token": "test-admin"}


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def key(client):
    r = client.post("/admin/tenants", headers=ADMIN, json={"id": "acme", "name": "Acme Üretim"})
    assert r.status_code == 201
    return {"X-API-Key": r.json()["api_key"]}


def test_saglik(client):
    assert client.get("/health").json()["durum"] == "ok"


def test_yetkisiz(client):
    assert client.get("/v1/me", headers={"X-API-Key": "yanlis"}).status_code == 401
    assert client.post("/admin/tenants", headers={"X-Admin-Token": "x"},
                       json={"id": "x", "name": "x"}).status_code == 403


def test_musteri_akisi(client, key):
    # Firma kendi Excel'ini (İngilizce başlıklarla) yükler
    raw = load_processed("uretim").sample(800, random_state=3)
    raw = raw.rename(columns={"kayit_id": "UDI", "kalite_tipi": "Type", "hava_sicakligi_k": "Air temperature [K]",
                              "proses_sicakligi_k": "Process temperature [K]", "devir_rpm": "Rotational speed [rpm]",
                              "tork_nm": "Torque [Nm]", "takim_asinmasi_dk": "Tool wear [min]", "ariza": "Target"})
    buf = io.BytesIO(raw.to_csv(index=False).encode())
    r = client.post("/v1/uretim/upload", headers=key, files={"file": ("veri.csv", buf, "text/csv")})
    assert r.status_code == 200 and r.json()["kaydedildi"], r.text
    assert r.json()["etiketli_satir"] == 800

    r = client.post("/v1/uretim/train?transfer=true", headers=key)
    assert r.status_code == 200, r.text
    assert r.json()["transfer_from"] == "uretim@genel"

    r = client.get("/v1/uretim/risks?limit=5", headers=key)
    assert r.status_code == 200 and len(r.json()["en_riskliler"]) == 5

    r = client.post("/v1/uretim/simulate", headers=key, json={"degisiklik": {"takim_asinmasi_dk": 0}})
    assert r.status_code == 200
    assert r.json()["sonra"]["ortalama_risk"] <= r.json()["once"]["ortalama_risk"]

    r = client.post("/v1/uretim/recommend", headers=key, json={"llm": False})
    assert r.status_code == 200 and r.json()["anlatim"]

    actions = [a["action"] for a in client.get("/v1/audit", headers=key).json()]
    assert {"upload", "train", "simulate", "recommend"} <= set(actions)


def test_musteri_verisi_izole(client, key):
    # acme'nin tedarik verisi yok; demo'nunkini görmemeli
    assert client.get("/v1/tedarik/risks", headers=key).status_code == 404


def test_eksik_kolon_raporu(client, key):
    buf = io.BytesIO(b"Stok Kodu;Eldeki Stok\nA;5\n")
    r = client.post("/v1/tedarik/upload", headers=key, files={"file": ("x.csv", buf, "text/csv")})
    assert r.status_code == 200 and not r.json()["kaydedildi"]
    assert "donem_satis" in r.json()["missing_required"]


def test_bilinmeyen_alan(client, key):
    assert client.get("/v1/uzay/risks", headers=key).status_code == 404
