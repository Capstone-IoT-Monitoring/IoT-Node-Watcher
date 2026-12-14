
FROM python:3.12-slim

WORKDIR /app

COPY backend/home_hub/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/home_hub/ /app/home_hub/
COPY backend/mock_sensors/ /app/mock_sensors/
COPY backend/normalization/ /app/normalization/
COPY backend/communication/ /app/communication/

WORKDIR /app/home_hub

CMD ["python", "-u", "main.py"]
