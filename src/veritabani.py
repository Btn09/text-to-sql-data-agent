"""Chinook veritabanı: bir dijital müzik mağazasının müşteri, fatura, çalışan, sanatçı, albüm ve şarkı tabloları.

Çalıştırma:  python -m src.veritabani   (data/chinook.sqlite indirilir)
"""
import os
import sqlite3
import urllib.request
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
VERITABANI = Path(os.environ.get("VERITABANI", KOK / "data" / "chinook.sqlite"))
ADRES = "https://github.com/lerocha/chinook-database/releases/download/v1.4.5/Chinook_Sqlite.sqlite"

# Sütun adlarından anlaşılmayan noktalar için kısa açıklamalar (modelin şemayı doğru yorumlaması için)
ACIKLAMALAR = {
    "Customer.SupportRepId": "müşteriden sorumlu satış temsilcisi, Employee.EmployeeId",
    "Employee.ReportsTo": "çalışanın bağlı olduğu yönetici, Employee.EmployeeId",
    "Invoice.Total": "faturanın toplam tutarı (dolar)",
    "Invoice.InvoiceDate": "fatura tarihi, 'YYYY-MM-DD HH:MM:SS' metni; yıl için strftime('%Y', InvoiceDate)",
    "Invoice.BillingCountry": "faturanın kesildiği ülke (İngilizce ad, ör. 'Germany')",
    "InvoiceLine.UnitPrice": "satıştaki birim fiyat; satır geliri UnitPrice * Quantity",
    "Track.Milliseconds": "şarkı süresi (milisaniye)",
    "Track.UnitPrice": "şarkının satış fiyatı (dolar)",
    "Customer.Country": "müşterinin ülkesi (İngilizce ad, ör. 'Brazil', 'USA')",
}


def indir(hedef=VERITABANI):
    hedef.parent.mkdir(parents=True, exist_ok=True)
    urllib.request.urlretrieve(ADRES, hedef)


def baglan(yol=VERITABANI):
    """Salt okunur bağlantı: model ne üretirse üretsin veritabanını değiştiremez."""
    return sqlite3.connect(f"file:{Path(yol).as_posix()}?mode=ro", uri=True, check_same_thread=False)


def sema_metni(baglanti, ornek_satir=2, aciklama=True):
    """Modele verilecek şema: tablolar, sütun tipleri, yabancı anahtarlar, birkaç örnek satır ve açıklamalar."""
    parcalar = []
    tablolar = [r[0] for r in baglanti.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    for t in tablolar:
        sutunlar = baglanti.execute(f'PRAGMA table_info("{t}")').fetchall()
        anahtarlar = baglanti.execute(f'PRAGMA foreign_key_list("{t}")').fetchall()
        satirlar = [f"  {s[1]} {s[2]}" + (" PRIMARY KEY" if s[5] else "") for s in sutunlar]
        if aciklama:
            satirlar = [s + (f"  -- {ACIKLAMALAR[f'{t}.{c[1]}']}" if f"{t}.{c[1]}" in ACIKLAMALAR else "")
                        for s, c in zip(satirlar, sutunlar)]
        satirlar += [f"  FOREIGN KEY ({a[3]}) REFERENCES {a[2]}({a[4]})" for a in anahtarlar]
        metin = f"CREATE TABLE {t} (\n" + ",\n".join(satirlar) + "\n)"
        if ornek_satir:
            ornek = baglanti.execute(f'SELECT * FROM "{t}" LIMIT {ornek_satir}').fetchall()
            metin += f"\n/* {ornek_satir} örnek satır:\n" + "\n".join(str(r) for r in ornek) + "\n*/"
        parcalar.append(metin)
    return "\n\n".join(parcalar)


if __name__ == "__main__":
    indir()
    print(sema_metni(baglan())[:1500])
