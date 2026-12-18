# Image Python légère (Debian slim)
FROM python:3.12-slim

# PYTHONUNBUFFERED : logs affichés immédiatement dans "docker compose logs"
# HF_HOME : dossier du cache Hugging Face, monté sur un volume (voir docker-compose)
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/models

WORKDIR /app

# PyTorch CPU EN PREMIER : c'est la couche la plus lourde. Docker la garde en cache
# tant que cette ligne ne change pas, donc elle n'est pas réinstallée à chaque build
RUN pip install torch --index-url https://download.pytorch.org/whl/cpu

# Les dépendances AVANT le code : modifier le code ne relance pas le pip install
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app ./app
COPY tests ./tests

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]