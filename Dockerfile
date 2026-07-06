FROM python:3.11-slim

# Pillow's wheels cover most systems, but keep a couple of light system libs
# around in case a platform needs to build from source.
RUN apt-get update && apt-get install -y --no-install-recommends \
    libjpeg62-turbo \
    zlib1g \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# The app binds 0.0.0.0 inside the container; docker-compose.yml maps that
# to 127.0.0.1 on the host, so it stays local-only from the outside even
# though the process itself listens broadly, matching the same "not exposed
# to your network" posture as running it directly with venv.
ENV HOST=0.0.0.0
ENV PORT=5001

EXPOSE 5001

CMD ["gunicorn", "--bind", "0.0.0.0:5001", "--workers", "2", "--timeout", "120", "app:app"]
