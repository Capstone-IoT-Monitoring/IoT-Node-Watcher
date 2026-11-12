FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY mock_shelly.py .
EXPOSE 8001
CMD ["uvicorn", "mock_shelly:app", "--host", "0.0.0.0", "--port", "8001"]
