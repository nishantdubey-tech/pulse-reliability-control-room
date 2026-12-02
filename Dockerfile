FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/backend
WORKDIR /app
RUN addgroup --system pulse && adduser --system --ingroup pulse pulse
COPY requirements.txt requirements-worker.txt .
RUN pip install --no-cache-dir -r requirements-worker.txt
COPY backend ./backend
USER pulse
EXPOSE 8000
CMD ["uvicorn", "pulse_api.main:app", "--host", "0.0.0.0", "--port", "8000"]
