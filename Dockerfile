FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY rarity-rush-refined-railway.zip /tmp/rarity-rush-update.zip
RUN python -m zipfile -e /tmp/rarity-rush-update.zip /app \
    && rm /tmp/rarity-rush-update.zip \
    && pip install --no-cache-dir -r requirements.txt
RUN python photo_cache.py && python atlas_assets.py && python build.py \
    && useradd --create-home --uid 10001 appuser
USER appuser
CMD ["python", "server.py"]
