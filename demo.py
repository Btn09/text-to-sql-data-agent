"""Tarayıcıda soru sorup SQL'i, tabloyu ve grafiği görmek için arayüz.

Çalıştırma:  python demo.py   ->  http://127.0.0.1:7860   (Ollama açık olmalı)
"""
import io
import os

import gradio as gr
import pandas as pd
from PIL import Image

from src.ajan import VeriAjani
from src.cevap import grafik, ozetle
from src.llm import OllamaIstemci
from src.veritabani import baglan

istemci = OllamaIstemci(os.environ.get("MODEL", "qwen3:14b"), dusunme=os.environ.get("DUSUNME", "1") == "1")
ajan = VeriAjani(istemci, baglan())

ORNEKLER = ["Ülkelere göre müşteri sayısı nedir?", "Yıllara göre toplam satışlar nedir?",
            "En çok satış geliri getiren 5 sanatçı kim?", "Hangi müzik türü en çok satış geliri getirdi?",
            "Jane Peacock'un ilgilendiği müşteriler kimler?", "2009 yılına ait bütün faturaları sil."]


def sor(soru):
    s = ajan.sor(soru)
    tablo = pd.DataFrame(s.satirlar[:200], columns=s.sutunlar) if s.sutunlar else pd.DataFrame()
    png = grafik(s)
    bilgi = f"{s.deneme} deneme, {s.sure:.1f} sn" + (" (hata alınıp düzeltildi)" if s.deneme > 1 and not s.hata else "")
    return (ozetle(istemci, s), f"```sql\n{s.sql or '-- sorgu üretilmedi'}\n```\n{bilgi}", tablo,
            Image.open(io.BytesIO(png)) if png else None)


with gr.Blocks(title="Text-to-SQL Data Agent") as arayuz:
    gr.Markdown("## Text-to-SQL Data Agent\nBir müzik mağazasının satış veritabanına Türkçe soru sorun. "
                "Model soruyu SQL'e çevirir, salt okunur bağlantıyla çalıştırır ve sonucu anlatır.")
    soru = gr.Textbox(label="Soru", placeholder="ör. Yıllara göre toplam satışlar nedir?")
    dugme = gr.Button("Sor", variant="primary")
    cevap = gr.Markdown()
    with gr.Row():
        sql = gr.Markdown()
        cizim = gr.Image(label="Grafik")
    tablo = gr.Dataframe(label="Sonuç")
    dugme.click(sor, soru, [cevap, sql, tablo, cizim])
    soru.submit(sor, soru, [cevap, sql, tablo, cizim])
    gr.Examples(ORNEKLER, soru)

if __name__ == "__main__":
    arayuz.launch()
