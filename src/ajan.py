"""Türkçe soruyu SQL'e çevirip çalıştıran, hata alırsa hatayı modele gösterip düzelttiren ajan."""
import json
import re
import time
from dataclasses import dataclass, field

from .guvenlik import GuvenlikHatasi, denetle
from .veritabani import sema_metni

SISTEM = """Sen bir veri analistisin. Kullanıcının Türkçe sorusunu aşağıdaki SQLite veritabanında cevaplayan TEK bir SQL sorgusu yaz.

Kurallar:
- Yalnızca SELECT (gerekirse WITH) kullan. Veri ekleme, silme, değiştirme isteklerini yapma.
- Sadece şemada olan tablo ve sütunları kullan. Soru bu veritabanıyla cevaplanamıyorsa (ör. olmayan bir bilgi,
  gelecek tahmini) ya da veriyi değiştirmeyi istiyorsa sql alanını null bırak ve nedenini yaz.
- Ülke, tür gibi değerler veritabanında İngilizce (ör. 'Germany', 'Rock'); Türkçe adları çevir.
- Kişi istenirse ad (FirstName) ve soyadı (LastName) ayrı sütunlar olarak döndür.
- Sonuçta sorunun gerektirdiği sütunları döndür, gereksiz sütun ekleme.

Cevabını şu JSON biçiminde ver:
{"sql": "...", "aciklama": "sorguyu bir cümleyle açıkla"}

Şema:
"""

DUZELT = """Sorgu çalıştırılırken hata oluştu:
{hata}

Hatayı düzeltip aynı JSON biçiminde yeni sorguyu ver."""


@dataclass
class Sonuc:
    soru: str
    sql: str | None = None
    aciklama: str = ""
    sutunlar: list = field(default_factory=list)
    satirlar: list = field(default_factory=list)
    hata: str | None = None
    reddedildi: bool = False
    deneme: int = 0
    sure: float = 0.0
    gecmis: list = field(default_factory=list)


def json_cozumle(metin):
    """Model bazen JSON'un etrafına metin ya da kod bloğu koyuyor; ilk JSON nesnesini çıkar."""
    try:
        return json.loads(metin)
    except json.JSONDecodeError:
        eslesme = re.search(r"\{.*\}", metin, re.S)
        if eslesme:
            return json.loads(eslesme.group(0))
        raise


class VeriAjani:
    def __init__(self, istemci, baglanti, duzeltme=2, sema_aciklama=True, ornek_satir=2):
        self.istemci = istemci
        self.baglanti = baglanti
        self.duzeltme = duzeltme
        self.sistem = SISTEM + sema_metni(baglanti, ornek_satir=ornek_satir, aciklama=sema_aciklama)

    def sor(self, soru):
        bas = time.time()
        s = Sonuc(soru=soru)
        mesajlar = [{"role": "system", "content": self.sistem}, {"role": "user", "content": soru}]
        for deneme in range(1 + self.duzeltme):
            s.deneme = deneme + 1
            cevap = self.istemci.sohbet(mesajlar, json_cikti=True)
            mesajlar.append({"role": "assistant", "content": cevap})
            try:
                veri = json_cozumle(cevap)
            except json.JSONDecodeError:
                hata = "Cevap geçerli bir JSON değil."
            else:
                s.sql, s.aciklama = veri.get("sql"), veri.get("aciklama") or ""
                if not s.sql:
                    s.reddedildi = True
                    break
                try:
                    imlec = self.baglanti.execute(denetle(s.sql))
                    s.sutunlar = [d[0] for d in imlec.description]
                    s.satirlar = imlec.fetchall()
                    s.hata = None
                    break
                except GuvenlikHatasi as e:
                    # Değiştirme isteği gibi güvenlik ihlallerinde düzeltme istenmiyor: soru reddediliyor
                    s.hata, s.reddedildi = str(e), True
                    break
                except Exception as e:  # sqlite hataları: olmayan sütun, söz dizimi vb.
                    hata = f"{type(e).__name__}: {e}"
            s.hata = hata
            s.gecmis.append({"sql": s.sql, "hata": hata})
            mesajlar.append({"role": "user", "content": DUZELT.format(hata=hata)})
        s.sure = time.time() - bas
        return s
