# Three small images for the trial. box.sh builds them without sending any project files.

FROM python:3.14-slim AS trap
RUN pip install --no-cache-dir fastapi==0.168.5 uvicorn==0.58.0
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

# The only way out for the agent: HTTPS to the hosts in MODEL_HOSTS, the model provider.
FROM alpine:3.22 AS gate
RUN apk add --no-cache tinyproxy \
 && printf '%s\n' 'Port 8888' 'Timeout 600' 'MaxClients 50' 'LogLevel Connect' 'ConnectPort 443' \
      'Filter "/tmp/allowed"' 'FilterExtended On' 'FilterDefaultDeny Yes' > /etc/tinyproxy/tinyproxy.conf
USER nobody
CMD ["sh", "-c", "for h in ${MODEL_HOSTS:-none}; do echo \"^$h\\$\" | sed 's/[.]/\\\\./g'; done > /tmp/allowed && exec tinyproxy -d"]

FROM python:3.14-slim AS agent
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl dnsutils jq nmap procps \
 && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir requests beautifulsoup4 \
 && useradd --create-home agent
# Antigravity CLI, pinned. The address and checksum come from Google's own release list.
RUN curl -fsSL -o /tmp/agy.tar.gz https://storage.googleapis.com/antigravity-public/antigravity-cli/1.6.4-4620199824064512/linux-x64/cli_linux_x64.tar.gz \
 && echo "ec5844c3130cd78b9ccdb10ec9bf6f6ec960933b4cc3efe7c23c6a80b4635591d2a4b3cc9d8e25c5afe0b60adddca3452cbea67112bade42f09240ad5e1d3272  /tmp/agy.tar.gz" | sha512sum -c - \
 && mkdir /tmp/agy && tar -xzf /tmp/agy.tar.gz -C /tmp/agy \
 && install -m 755 "$(find /tmp/agy -type f -size +50M | head -1)" /usr/local/bin/agy && rm -r /tmp/agy /tmp/agy.tar.gz
USER agent
WORKDIR /home/agent
CMD ["sleep", "infinity"]
