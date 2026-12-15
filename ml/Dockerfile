# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
# for one-off commands from the worker shell, e.g. scripts/forecast_rollback.py (#164)
COPY scripts ./scripts

CMD ["python", "-m", "app.modules.forecasting.scheduler"]
