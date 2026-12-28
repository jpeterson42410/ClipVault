FROM python:3.12-slim

WORKDIR /app
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./backend/

ENV CLIPVAULT_DATA_DIR=/data
VOLUME ["/data"]
EXPOSE 8095

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8095"]
