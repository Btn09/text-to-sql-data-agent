"""Değerlendirme özet grafiği.  Çalıştırma: python -m src.grafikler"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from .veritabani import KOK  # noqa: E402

ZORLUK = [("kolay", "Easy (15)"), ("birlestirme", "Join (15)"), ("gruplama", "Aggregation (15)"),
          ("karmasik", "Complex (10)"), ("reddedilmeli", "Refusal (5)")]
AYAR_EN = {"tek deneme": "single attempt", "kendini düzeltme": "self-correction",
           "şema açıklamasız": "no schema descriptions", "düşünme modu": "thinking mode"}


def ayar_adi(ayar):
    for tr, en in AYAR_EN.items():
        ayar = ayar.replace(tr, en)
    return ayar


def main():
    t = pd.read_csv(KOK / "degerlendirme" / "ozet.csv")
    x = np.arange(len(ZORLUK))
    genislik = 0.8 / len(t)
    fig, eksen = plt.subplots(figsize=(11, 5.5))
    for i, satir in t.iterrows():
        eksen.bar(x + (i - (len(t) - 1) / 2) * genislik, [satir[z] * 100 for z, _ in ZORLUK], genislik,
                  label=f"{ayar_adi(satir['ayar'])} ({satir['ortalama_sure_sn']:.1f} s)")
    eksen.set_xticks(x, [ad for _, ad in ZORLUK])
    eksen.set_ylabel("Correct (%)")
    eksen.set_ylim(0, 110)
    eksen.grid(axis="y", alpha=0.3)
    eksen.legend(fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=3)
    eksen.set_title("Accuracy by question type (60 Turkish questions)")
    plt.tight_layout()
    (KOK / "degerlendirme" / "grafikler").mkdir(exist_ok=True)
    plt.savefig(KOK / "degerlendirme" / "grafikler" / "soru_turu.png", dpi=140)
    plt.close(fig)


if __name__ == "__main__":
    main()
