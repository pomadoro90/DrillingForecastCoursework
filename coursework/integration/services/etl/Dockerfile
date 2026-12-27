FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app
WORKDIR /app

COPY services/etl/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

COPY common /app/common
COPY services/etl/etl.py /app/etl.py

CMD ["python", "etl.py", "--xlsx", "/data/raw/data.xlsx", "--export-csv", "/data/canonical", "--metrics-dir", "/data/metrics"]
