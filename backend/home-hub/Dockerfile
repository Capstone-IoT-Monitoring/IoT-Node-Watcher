FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY home_hub.py .
CMD ["python", "-u", "home_hub.py"]