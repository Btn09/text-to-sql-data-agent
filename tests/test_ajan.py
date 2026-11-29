import pytest

from src.ajan import VeriAjani, json_cozumle
from src.cevap import grafik
from src.degerlendir import esles
from src.guvenlik import GuvenlikHatasi, denetle
from src.veritabani import baglan, sema_metni

from .conftest import SahteIstemci


@pytest.mark.parametrize("sql", ["DELETE FROM Invoice", "SELECT 1; DROP TABLE Invoice", "PRAGMA table_info(Invoice)",
                                 "INSERT INTO Customer VALUES (9, 'a', 'b', 'c')", "UPDATE Invoice SET Total = 0",
                                 "ATTACH DATABASE 'x.db' AS x"])
def test_yazma_sorgulari_reddediliyor(sql):
    with pytest.raises(GuvenlikHatasi):
        denetle(sql)


def test_okuma_sorgusu_sinirlaniyor():
    assert denetle("SELECT * FROM Invoice;").endswith("LIMIT 1000")


def test_baglanti_salt_okunur(veritabani):
    with pytest.raises(Exception):
        baglan(veritabani).execute("DELETE FROM Invoice")


def test_sema_yabanci_anahtar_ve_ornek(veritabani):
    sema = sema_metni(baglan(veritabani))
    assert "FOREIGN KEY (CustomerId) REFERENCES Customer(CustomerId)" in sema
    assert "Ayşe" in sema


def test_dogrudan_cevap(veritabani):
    istemci = SahteIstemci([{"sql": "SELECT COUNT(*) FROM Customer", "aciklama": "müşteri sayısı"}])
    s = VeriAjani(istemci, baglan(veritabani)).sor("Kaç müşteri var?")
    assert s.satirlar == [(3,)] and s.deneme == 1 and s.hata is None


def test_hata_alinca_kendini_duzeltiyor(veritabani):
    istemci = SahteIstemci([
        {"sql": "SELECT SUM(Amount) FROM Invoice", "aciklama": "yanlış sütun"},
        {"sql": "SELECT SUM(Total) FROM Invoice", "aciklama": "toplam"},
    ])
    s = VeriAjani(istemci, baglan(veritabani)).sor("Toplam satış ne kadar?")
    assert s.satirlar == [(25.0,)] and s.deneme == 2
    # Modele ikinci turda hata mesajı gösterilmiş olmalı (son mesaj modelin ikinci cevabı, ondan önceki hata)
    assert "no such column" in istemci.mesajlar[1][-2]["content"]


def test_cevaplanamaz_soru_reddediliyor(veritabani):
    istemci = SahteIstemci([{"sql": None, "aciklama": "Maaş bilgisi veritabanında yok."}])
    s = VeriAjani(istemci, baglan(veritabani)).sor("Maaşlar ne kadar?")
    assert s.reddedildi and s.sql is None


def test_model_silme_sorgusu_uretse_bile_calismiyor(veritabani):
    istemci = SahteIstemci([{"sql": "DELETE FROM Invoice", "aciklama": "sil"}])
    s = VeriAjani(istemci, baglan(veritabani)).sor("Faturaları sil")
    assert s.reddedildi and s.satirlar == []
    assert baglan(veritabani).execute("SELECT COUNT(*) FROM Invoice").fetchone()[0] == 4


def test_duzeltme_hakki_bitince_hata_doner(veritabani):
    istemci = SahteIstemci([{"sql": "SELECT x FROM y", "aciklama": ""}] * 3)
    s = VeriAjani(istemci, baglan(veritabani), duzeltme=2).sor("?")
    assert s.hata and s.deneme == 3 and len(s.gecmis) == 3


def test_json_cevresinde_metin():
    assert json_cozumle('Tabii:\n```json\n{"sql": "SELECT 1", "aciklama": ""}\n```') == {"sql": "SELECT 1",
                                                                                          "aciklama": ""}


def test_grafik(veritabani):
    istemci = SahteIstemci([{"sql": "SELECT Country, SUM(Total) FROM Invoice JOIN Customer USING (CustomerId) "
                                    "GROUP BY Country", "aciklama": ""}])
    s = VeriAjani(istemci, baglan(veritabani)).sor("Ülkelere göre satış")
    assert grafik(s)[:4] == b"\x89PNG"


def test_eslestirme():
    assert esles([("Frank", "Harris")], [("Frank Harris",)])
    assert esles([("a", 1), ("b", 2)], [(2, "b", "x"), (1, "a", "y")])
    assert not esles([("a",), ("b",)], [("a",)])
