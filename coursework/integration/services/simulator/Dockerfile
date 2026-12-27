FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app

COPY services/simulator/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

COPY services/simulator/simulator.py /app/simulator.py

CMD ["python", "simulator.py", "--delay", "0.05", "--start", "5190", "--end", "5411"]
