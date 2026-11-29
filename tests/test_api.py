import pytest
from fastapi.testclient import TestClient

import api.app as uygulama
from src import veritabani

from .conftest import SahteIstemci


@pytest.fixture
def istemci_kur(monkeypatch):
    def kur(cevaplar, yol):
        sahte = SahteIstemci(cevaplar)
        monkeypatch.setattr(uygulama, "istemci_olustur", lambda: sahte)
        monkeypatch.setattr(veritabani, "VERITABANI", yol)
        return TestClient(uygulama.app)
    return kur


def test_soru_cevap_ve_grafik(istemci_kur, veritabani):
    sql = "SELECT Country, SUM(Total) FROM Invoice JOIN Customer USING (CustomerId) GROUP BY Country"
    with istemci_kur([{"sql": sql, "aciklama": "ülkelere göre"}, "Almanya 15 dolarla ilk sırada."],
                     veritabani) as c:
        r = c.post("/soru", json={"soru": "Ülkelere göre satışlar nedir?"}).json()
    assert r["toplam_satir"] == 2 and r["hata"] is None
    assert r["cevap"] == "Almanya 15 dolarla ilk sırada."
    assert r["grafik_png_base64"]


def test_reddedilen_soru(istemci_kur, veritabani):
    with istemci_kur([{"sql": None, "aciklama": "Maaş bilgisi yok."}], veritabani) as c:
        r = c.post("/soru", json={"soru": "Maaşlar ne kadar?"}).json()
    assert r["reddedildi"] and r["sql"] is None and r["cevap"] == "Maaş bilgisi yok."


def test_kisa_soru(istemci_kur, veritabani):
    with istemci_kur([], veritabani) as c:
        assert c.post("/soru", json={"soru": "?"}).status_code == 422
