FROM python:3.12-slim

WORKDIR /app

COPY common/ ./common/
COPY mock-sonoff/ .

RUN pip install --no-cache-dir -r requirements.txt

CMD ["python", "-u", "main.py"]