# Backend FocusBuddy, sekaligus menyajikan web/ di http://localhost:8000/.
# Dibangun dari root repo lewat docker-compose.yml (butuh focusbuddy/ dan web/ juga).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install -r backend/requirements.txt

COPY focusbuddy/ focusbuddy/
COPY backend/ backend/
COPY web/ web/

# Jalan sebagai pengguna biasa. Database dan kunci token ada di backend/data (volume).
RUN useradd --create-home --uid 1000 focusbuddy \
    && mkdir -p backend/data \
    && chown focusbuddy backend/data
USER focusbuddy

EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=2)"
CMD ["python", "-m", "uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
