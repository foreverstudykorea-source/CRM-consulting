FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_ENV=production \
    HOST=0.0.0.0 \
    PORT=8000 \
    DATA_DIR=/data

WORKDIR /app
COPY backend ./backend
COPY server.py backup.py index.html styles.css theme.css theme.js app.js auth.js api.js forever-study.png favicon.png favicon.ico manifest.webmanifest sw.js offline.html pwa-192.png pwa-512.png ./
RUN mkdir -p /data && useradd --create-home --uid 10001 crm && chown -R crm:crm /data /app
USER crm
EXPOSE 8000
CMD ["python", "server.py"]
