FROM mcr.microsoft.com/playwright/python:v1.51.0-noble

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Instala Chromium y dependencias del sistema
RUN playwright install --with-deps chromium

# Render usa la variable $PORT
CMD gunicorn --bind 0.0.0.0:$PORT --workers 1 --timeout 300 app:app
