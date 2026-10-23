FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY assurema_ia ./assurema_ia
COPY server ./server

ENV ASSUREMA_STORE=sqlite
ENV ASSUREMA_DB_PATH=/app/data/assurema_ia.db

EXPOSE 8000

CMD ["uvicorn", "server.main:app", "--host", "0.0.0.0", "--port", "8000"]
