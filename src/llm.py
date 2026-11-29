"""Yerel LLM istemcisi (Ollama). Her şey bilgisayarda çalışıyor, veri dışarı çıkmıyor."""
import os

import requests

OLLAMA = os.environ.get("OLLAMA_ADRES", "http://localhost:11434")


class OllamaIstemci:
    def __init__(self, model="qwen3:14b", dusunme=False, zaman_asimi=300, en_fazla_token=4096):
        self.model = model
        self.dusunme = dusunme
        self.zaman_asimi = zaman_asimi
        self.en_fazla_token = en_fazla_token

    def sohbet(self, mesajlar, json_cikti=False):
        # Düşünme modunda model bazen çok uzun akıl yürütüyor; üretilecek token sayısı sınırlı
        govde = {"model": self.model, "messages": mesajlar, "stream": False, "think": self.dusunme,
                 "options": {"temperature": 0, "num_ctx": 16384 if self.dusunme else 8192,
                             "num_predict": self.en_fazla_token}}
        if json_cikti:
            govde["format"] = "json"
        r = requests.post(f"{OLLAMA}/api/chat", json=govde, timeout=self.zaman_asimi)
        r.raise_for_status()
        return r.json()["message"]["content"]
