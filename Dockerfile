FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN apt-get update && apt-get install -y ffmpeg build-essential && pip install --no-cache-dir -r requirements.txt
COPY . .
ENV VOSK_MODEL_PATH=/app/model
CMD ["python", "main.py"]
