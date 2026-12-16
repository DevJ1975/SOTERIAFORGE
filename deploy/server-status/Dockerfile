# Forge Server Status: read-only metrics MCP server (~20 MB RAM).
FROM python:3.13-alpine
RUN adduser -D -H -u 10001 status
WORKDIR /app
COPY server_status.py .
USER status
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s CMD wget -qO- http://127.0.0.1:8080/healthz >/dev/null || exit 1
CMD ["python3", "-I", "/app/server_status.py"]
