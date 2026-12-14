FROM python:3.12-slim

WORKDIR /app

COPY common/ ./common/
COPY mock_sonoff/ .

RUN pip install --no-cache-dir -r requirements.txt

CMD ["python", "-u", "main.py"]