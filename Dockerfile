# check=skip=FromPlatformFlagConstDisallowed,RedundantTargetPlatform
FROM --platform=linux/amd64 python:3.11-slim

RUN apt-get update && \
    apt-get install -y --no-install-recommends curl jq git && \
    curl -fsSL https://deb.nodesource.com/setup_lts.x | bash - && \
    apt-get install -y --no-install-recommends nodejs && \
    rm -rf /var/lib/apt/lists/*

# Pre-install MCP servers so npx doesn't re-download on every container start
RUN npm install -g \
    @playwright/mcp \
    github:patricebechard/gitlab-mcp \
    github:patricebechard/erpnext-mcp-server

# Pre-install Playwright browsers + OS deps
RUN apt-get update && npx playwright install --with-deps chrome && rm -rf /var/lib/apt/lists/*

WORKDIR /app
ENV CHAINLIT_APP_ROOT=/app

# Install uv
RUN pip install --no-cache-dir uv

# Install package and all dependencies
COPY pyproject.toml uv.lock ./
COPY src/ src/
RUN uv sync --frozen
COPY .chainlit/ .chainlit/
COPY public/ public/
COPY chainlit.md app.py cli.py eval.py viewer.py ./
COPY tests/ tests/

EXPOSE 8080
