FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY server ./server
COPY legal ./legal
ENV STARNET_ENV=prod STARNET_DATA_DIR=/data
VOLUME /data
WORKDIR /app/server
# Set STARNET_BASE_URL (public https origin) and OPENAI_APPS_CHALLENGE at deploy time.
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--proxy-headers"]
