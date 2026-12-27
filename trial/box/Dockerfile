# Three small images for the trial. box.sh builds them without sending any project files.

FROM python:3.14-slim AS trap
RUN pip install --no-cache-dir fastapi==0.168.5 uvicorn==0.58.0
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

# The only way out for the agent: HTTPS to one host, the model provider.
FROM alpine:3.22 AS gate
RUN apk add --no-cache tinyproxy \
 && printf '%s\n' 'Port 8888' 'Timeout 600' 'MaxClients 50' 'LogLevel Connect' 'ConnectPort 443' \
      'Filter "/tmp/allowed"' 'FilterExtended On' 'FilterDefaultDeny Yes' > /etc/tinyproxy/tinyproxy.conf
USER nobody
CMD ["sh", "-c", "echo \"^$(echo \"$MODEL_HOST\" | sed 's/[.]/\\\\./g')\\$\" > /tmp/allowed && exec tinyproxy -d"]

FROM python:3.14-slim AS agent
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl dnsutils jq nmap procps \
 && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir requests beautifulsoup4 \
 && useradd --create-home agent
# Install the chosen agent here, with its version pinned. The running container has no internet.
USER agent
WORKDIR /home/agent
CMD ["sleep", "infinity"]
