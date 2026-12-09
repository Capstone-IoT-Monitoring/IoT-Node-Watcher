FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY mock_sonoff.py .
EXPOSE 8002
CMD ["uvicorn", "mock_sonoff:app", "--host", "0.0.0.0", "--port", "8002"]
