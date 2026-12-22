FROM python:3.11-slim-bookworm
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 BT_DATA=/app/data
COPY requirements-core.txt ./
RUN pip install --no-cache-dir -r requirements-core.txt
COPY server server
COPY command command
COPY web web
COPY lab lab
RUN mkdir -p /app/data /app/models
EXPOSE 8000
CMD ["uvicorn","server.app:app","--host","0.0.0.0","--port","8000"]
