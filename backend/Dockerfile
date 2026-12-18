FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY requirements.txt .
# CPU deployment: avoid pulling multi-GB CUDA libraries from the default torch wheel.
# Keep these versions aligned with requirements.txt; GPU deployment is a separate image.
RUN pip install --no-cache-dir torch==2.13.0+cpu torchvision==0.28.0+cpu --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir -r requirements.txt \
    && pip check

COPY . .

RUN groupadd --gid 10001 plant && useradd --uid 10001 --gid plant --no-create-home plant \
    && mkdir -p /app/storage/uploads /app/storage/gradcam /app/app/ml_assets/models \
    && chown -R plant:plant /app/storage /app/app/ml_assets/models

USER 10001:10001
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD python -c "import os, urllib.request; port = os.environ.get('PORT', '8000'); urllib.request.urlopen(f'http://127.0.0.1:{port}/health/ready', timeout=8).close()"

# No migrations/seeds on startup. Ensure missing model weights if MODEL_DOWNLOAD_BASE_URL is set, then bind $PORT.
CMD ["sh", "-c", "python scripts/ensure_models.py && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1 --proxy-headers --forwarded-allow-ips='*' --no-access-log"]
