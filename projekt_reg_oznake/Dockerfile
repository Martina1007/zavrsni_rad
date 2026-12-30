# Docker slika za ANPR REST API mikroservis (CPU deployment za Cloud / VPS / Hugging Face Spaces)
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000

WORKDIR /app

# Sistemske ovisnosti potrebne za OpenCV / Pillow / ONNXRuntime
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Instalacija CPU verzije PyTorcha + ostalih ovisnosti (značajno manja slika za cloud poslužitelje)
COPY requirements.txt .
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch torchvision \
    && pip install --no-cache-dir -r requirements.txt

# Kopiranje poslužitelja i finalnog produkcijskog YOLO11n modela (5.25 MB)
COPY anpr_server.py .
COPY runs/detect/rezultati/yolo11n/weights/best.pt runs/detect/rezultati/yolo11n/weights/best.pt

EXPOSE 8000

CMD ["python", "anpr_server.py"]
