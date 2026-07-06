FROM python:3.12-slim

# kubectl para leer pods de GKE desde el tracker
RUN apt-get update && apt-get install -y curl ca-certificates && \
    curl -LO "https://dl.k8s.io/release/$(curl -s https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl" && \
    install -o root -g root -m 0755 kubectl /usr/local/bin/kubectl && \
    rm kubectl && apt-get clean && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Código fuente
COPY shared/     shared/
COPY fase1/      fase1/
COPY fase2/      fase2/
COPY main.py     .

# Paquetes Python (hace los directorios importables)
RUN touch shared/__init__.py fase1/__init__.py fase1/tracker/__init__.py \
    fase1/sdk/__init__.py fase1/calibration/__init__.py \
    fase2/__init__.py fase2/engine/__init__.py

ENTRYPOINT ["python", "main.py"]
