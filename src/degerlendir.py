"""60 Türkçe soruda farklı model ve ayarları karşılaştırır.

Doğruluk ölçüsü (çalıştırma doğruluğu): üretilen sorgunun sonucu, doğru sorgunun sonucuyla aynı mı?
SQL metni değil sonuç karşılaştırılıyor, çünkü aynı soru çok farklı ama eşdeğer sorgularla cevaplanabiliyor.
Satır sırası ve fazladan sütunlar önemsenmiyor; doğru sonuçtaki her sütun, tahmindeki bir sütunla birebir eşleşmeli.
"Reddedilmeli" sorularda doğru davranış sorgu üretmeyip reddetmek.

Çalıştırma:  python -m src.degerlendir
"""
import argparse
import json
from collections import Counter

import pandas as pd
import requests

from .ajan import Sonuc, VeriAjani
from .llm import OllamaIstemci
from .veritabani import KOK, baglan

SORULAR = KOK / "degerlendirme" / "sorular.json"
SONUC = KOK / "degerlendirme" / "sonuclar"

AYARLAR = [
    ("qwen3:8b, tek deneme", dict(model="qwen3:8b"), dict(duzeltme=0)),
    ("qwen3:8b, kendini düzeltme", dict(model="qwen3:8b"), dict(duzeltme=2)),
    ("qwen3:14b, tek deneme", dict(model="qwen3:14b"), dict(duzeltme=0)),
    ("qwen3:14b, kendini düzeltme", dict(model="qwen3:14b"), dict(duzeltme=2)),
    ("qwen3:14b, kendini düzeltme, şema açıklamasız", dict(model="qwen3:14b"),
     dict(duzeltme=2, sema_aciklama=False, ornek_satir=0)),
    ("qwen3:14b, kendini düzeltme, düşünme modu", dict(model="qwen3:14b", dusunme=True), dict(duzeltme=2)),
]


def normal(v):
    if isinstance(v, float):
        return round(v, 2)
    if isinstance(v, str):
        return v.strip()
    return v


def esles(gercek, tahmin):
    if len(gercek) != len(tahmin):
        return False
    if not gercek:
        return True
    g_sutun = [Counter(normal(r[i]) for r in gercek) for i in range(len(gercek[0]))]
    t_sutun = [Counter(normal(r[i]) for r in tahmin) for i in range(len(tahmin[0]))]
    kalan = list(range(len(t_sutun)))
    for g in g_sutun:
        bulunan = next((j for j in kalan if t_sutun[j] == g), None)
        if bulunan is None:
            # Ad ve soyad tek sütunda birleştirildiyse onu da doğru say
            birlesik = Counter(" ".join(str(x) for x in r) for r in gercek)
            return any(t == birlesik for t in t_sutun)
        kalan.remove(bulunan)
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ayarlar", nargs="*", type=int, help="sadece bu sıradaki ayarlar (0'dan başlar)")
    args = ap.parse_args()
    SONUC.mkdir(parents=True, exist_ok=True)
    sorular = json.loads(SORULAR.read_text(encoding="utf-8"))
    baglanti = baglan()
    for s in sorular:
        s["gercek"] = baglanti.execute(s["sql"]).fetchall() if s["sql"] else None

    ozet_dosyasi = KOK / "degerlendirme" / "ozet.csv"
    ozet = pd.read_csv(ozet_dosyasi).to_dict("records") if args.ayarlar and ozet_dosyasi.exists() else []
    for sira, (ad, istemci_ayar, ajan_ayar) in enumerate(AYARLAR):
        if args.ayarlar and sira not in args.ayarlar:
            continue
        ozet = [o for o in ozet if o["ayar"] != ad]
        ajan = VeriAjani(OllamaIstemci(**istemci_ayar), baglanti, **ajan_ayar)
        ajan.sor("Kaç müşterimiz var?")  # modeli belleğe yükle, süreye katılmasın
        kayitlar = []
        for s in sorular:
            try:
                r = ajan.sor(s["soru"])
            except requests.RequestException as e:   # zaman aşımı: yanlış sayılıyor
                r = Sonuc(soru=s["soru"], hata=f"{type(e).__name__}", deneme=0, sure=ajan.istemci.zaman_asimi)
            if s["sql"] is None:
                dogru = r.reddedildi
            else:
                dogru = (not r.reddedildi) and r.hata is None and esles(s["gercek"], r.satirlar)
            kayitlar.append({"id": s["id"], "zorluk": s["zorluk"], "dogru": dogru, "sql": r.sql,
                             "reddedildi": r.reddedildi, "hata": r.hata, "deneme": r.deneme,
                             "sure": round(r.sure, 2), "duzeltmeler": r.gecmis})
        dosya = SONUC / (ad.replace(":", "-").replace(", ", "__").replace(" ", "_") + ".json")
        dosya.write_text(json.dumps(kayitlar, ensure_ascii=False, indent=1), encoding="utf-8")
        t = pd.DataFrame(kayitlar)
        cevaplanabilir = t[t.zorluk != "reddedilmeli"]
        satir = {"ayar": ad,
                 "cevaplanabilir_dogruluk": cevaplanabilir.dogru.mean(),
                 **{f"{z}": g.dogru.mean() for z, g in t.groupby("zorluk")},
                 "duzeltme_ile_kurtarilan": int(((t.deneme > 1) & t.dogru).sum()),
                 "ortalama_sure_sn": t.sure.mean()}
        ozet.append(satir)
        print(f"{ad:50s} doğruluk %{satir['cevaplanabilir_dogruluk'] * 100:.1f} | reddetme "
              f"%{satir['reddedilmeli'] * 100:.0f} | düzeltmeyle kurtarılan {satir['duzeltme_ile_kurtarilan']} | "
              f"{satir['ortalama_sure_sn']:.1f} sn", flush=True)
        pd.DataFrame(ozet).to_csv(KOK / "degerlendirme" / "ozet.csv", index=False, float_format="%.3f")


if __name__ == "__main__":
    main()
