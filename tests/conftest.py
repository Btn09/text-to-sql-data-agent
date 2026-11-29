import json
import sqlite3

import pytest


class SahteIstemci:
    """Ollama yerine sırayla önceden yazılmış cevapları döndüren istemci; testler LLM olmadan çalışsın."""

    def __init__(self, cevaplar):
        self.cevaplar = list(cevaplar)
        self.mesajlar = []

    def sohbet(self, mesajlar, json_cikti=False):
        self.mesajlar.append(mesajlar)
        cevap = self.cevaplar.pop(0)
        return json.dumps(cevap, ensure_ascii=False) if isinstance(cevap, dict) else cevap


@pytest.fixture
def veritabani(tmp_path):
    """Chinook'un küçük bir kopyası: iki tablo, birkaç satır."""
    yol = tmp_path / "kucuk.sqlite"
    c = sqlite3.connect(yol)
    c.executescript("""
        CREATE TABLE Customer (CustomerId INTEGER PRIMARY KEY, FirstName TEXT, LastName TEXT, Country TEXT);
        CREATE TABLE Invoice (InvoiceId INTEGER PRIMARY KEY, CustomerId INTEGER, InvoiceDate TEXT, Total REAL,
                              FOREIGN KEY (CustomerId) REFERENCES Customer(CustomerId));
        INSERT INTO Customer VALUES (1, 'Ayşe', 'Kaya', 'Turkey'), (2, 'Hans', 'Müller', 'Germany'),
                                    (3, 'Eva', 'Schmidt', 'Germany');
        INSERT INTO Invoice VALUES (1, 1, '2012-01-05 00:00:00', 10.0), (2, 2, '2012-03-01 00:00:00', 5.5),
                                   (3, 3, '2013-02-11 00:00:00', 7.0), (4, 2, '2013-06-20 00:00:00', 2.5);
    """)
    c.commit()
    c.close()
    return yol
