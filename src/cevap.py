"""Sorgu sonucunu kullanıcıya anlatan kısa Türkçe metin ve uygunsa grafik."""
import io
import re

OZET = """Kullanıcının sorusu: {soru}
Çalıştırılan SQL: {sql}
Sonuç ({n} satır, ilk {k} tanesi):
{tablo}

Bu sonuca dayanarak soruyu 1-3 cümlelik kısa ve net Türkçe bir cevapla yanıtla. Sayıları sonuçtan aynen al,
tahmin yürütme ya da sonuçta olmayan bilgi ekleme. Para tutarları dolar."""


def tablo_metni(sutunlar, satirlar, k=20):
    return "\n".join([" | ".join(sutunlar)] + [" | ".join(str(v) for v in r) for r in satirlar[:k]])


def ozetle(istemci, sonuc):
    if sonuc.reddedildi:
        return sonuc.aciklama or sonuc.hata or "Bu soru bu veritabanıyla cevaplanamıyor."
    if sonuc.hata:
        return f"Soruyu cevaplayan bir sorgu üretilemedi: {sonuc.hata}"
    k = min(20, len(sonuc.satirlar))
    istem = OZET.format(soru=sonuc.soru, sql=sonuc.sql, n=len(sonuc.satirlar), k=k,
                        tablo=tablo_metni(sonuc.sutunlar, sonuc.satirlar, k))
    return istemci.sohbet([{"role": "user", "content": istem}]).strip()


def _sayi(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def grafik(sonuc):
    """İki sütunlu (kategori/tarih + sayı) ve 2-40 satırlı sonuçlar için PNG; diğerlerinde None.
    Yıl ya da ay gibi sıralı bir ilk sütunda çizgi, diğerlerinde yatay çubuk grafik."""
    if sonuc.hata or len(sonuc.sutunlar) != 2 or not 2 <= len(sonuc.satirlar) <= 40:
        return None
    etiket, deger = zip(*sonuc.satirlar)
    if not all(_sayi(v) for v in deger) or any(v is None for v in etiket):
        return None
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    etiket = [str(e) for e in etiket]
    zaman = all(re.fullmatch(r"\d{2}|\d{4}(-\d{2})?", e) for e in etiket)
    fig, eksen = plt.subplots(figsize=(7, max(3, 0.28 * len(etiket)) if not zaman else 3.5))
    if zaman:
        eksen.plot(etiket, deger, marker="o")
        eksen.grid(alpha=0.3)
    else:
        sira = sorted(range(len(deger)), key=lambda i: deger[i])
        eksen.barh([etiket[i] for i in sira], [deger[i] for i in sira])
    eksen.set_title(sonuc.soru, fontsize=10)
    eksen.set_xlabel(sonuc.sutunlar[0] if zaman else sonuc.sutunlar[1])
    plt.tight_layout()
    tampon = io.BytesIO()
    fig.savefig(tampon, format="png", dpi=110)
    plt.close(fig)
    return tampon.getvalue()
