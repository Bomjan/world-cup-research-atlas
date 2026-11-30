FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8050
WORKDIR /app
COPY requirements-lock.txt ./
RUN pip install --no-cache-dir -r requirements-lock.txt \
    && useradd --create-home --uid 10001 dashboard
COPY analysis.py app.py charts.py gunicorn.conf.py ./
COPY assets/ ./assets/
COPY data/ ./data/
USER dashboard
EXPOSE 8050
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.environ.get('PORT','8050')+'/healthz',timeout=3)"
CMD ["gunicorn", "--config", "gunicorn.conf.py", "app:server"]
