FROM golang:1.24-bookworm AS httpx-builder
RUN go install github.com/projectdiscovery/httpx/cmd/httpx@v1.7.1
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends bash git openssl ca-certificates dnsutils bsdextrautils procps && rm -rf /var/lib/apt/lists/*
RUN git clone --depth 1 --branch v3.2.5 https://github.com/testssl/testssl.sh.git /opt/testssl && ln -s /opt/testssl/testssl.sh /usr/local/bin/testssl.sh
COPY --from=httpx-builder /go/bin/httpx /usr/local/bin/httpx-pd
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
EXPOSE 8003
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8003"]
