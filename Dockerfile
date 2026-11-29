FROM python:3.12-slim

WORKDIR /app
COPY requirements-api.txt .
RUN pip install --no-cache-dir -r requirements-api.txt

COPY src/ src/
COPY api/ api/
# Veritabanı imaj oluşturulurken indiriliyor
RUN python -c "from src.veritabani import indir; indir()"

# Ollama ana makinede çalışıyor: docker run -e OLLAMA_ADRES=http://host.docker.internal:11434 ...
ENV OLLAMA_ADRES=http://host.docker.internal:11434
EXPOSE 8000
CMD ["uvicorn", "api.app:app", "--host", "0.0.0.0", "--port", "8000"]
