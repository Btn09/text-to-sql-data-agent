"""Doğal dilde veri analizi servisi.

Çalıştırma:  uvicorn api.app:app     (Ollama açık olmalı)
Dokümantasyon: http://127.0.0.1:8000/docs
"""
import base64
import os
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel, Field

from src import veritabani
from src.ajan import VeriAjani
from src.cevap import grafik, ozetle
from src.llm import OllamaIstemci


class Soru(BaseModel):
    soru: str = Field(min_length=3, max_length=500, examples=["En çok satış yapılan 5 ülke hangileri?"])
    cevap_metni: bool = True


class Cevap(BaseModel):
    soru: str
    sql: str | None
    aciklama: str
    sutunlar: list[str]
    satirlar: list[list[Any]]
    toplam_satir: int
    cevap: str
    reddedildi: bool
    hata: str | None
    deneme: int
    sure_sn: float
    grafik_png_base64: str | None


durum = {}


def istemci_olustur():
    # Düşünme modu testte %89 yerine %96 doğruluk veriyor ama soru başına ~3 yerine ~11 saniye sürüyor.
    # Hız gerekiyorsa DUSUNME=0 ile kapatılabilir.
    return OllamaIstemci(os.environ.get("MODEL", "qwen3:14b"), dusunme=os.environ.get("DUSUNME", "1") == "1")


@asynccontextmanager
async def lifespan(app):
    durum["istemci"] = istemci_olustur()
    durum["ajan"] = VeriAjani(durum["istemci"], veritabani.baglan(veritabani.VERITABANI))
    yield
    durum.clear()


app = FastAPI(title="Text-to-SQL Data Agent", lifespan=lifespan)


@app.post("/soru", response_model=Cevap)
def soru(istek: Soru):
    s = durum["ajan"].sor(istek.soru)
    png = grafik(s)
    return {"soru": s.soru, "sql": s.sql, "aciklama": s.aciklama, "sutunlar": s.sutunlar,
            "satirlar": [list(r) for r in s.satirlar[:100]], "toplam_satir": len(s.satirlar),
            "cevap": ozetle(durum["istemci"], s) if istek.cevap_metni else "", "reddedildi": s.reddedildi,
            "hata": s.hata, "deneme": s.deneme, "sure_sn": round(s.sure, 2),
            "grafik_png_base64": base64.b64encode(png).decode() if png else None}
