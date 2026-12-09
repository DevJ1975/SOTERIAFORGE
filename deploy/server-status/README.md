# Forge Server Status

A tiny read-only MCP server that reports the VPS's health so the
**Forge server status** artifact on claude.ai can draw it live.

- One tool, `get_server_status`, no arguments, annotated read-only.
- CPU (with steal and iowait), per-core load, load average, memory, swap,
  disk space and I/O, network throughput, uptime, every container's state,
  health, CPU and memory, HTTPS checks for the Forge sites, and one hour of
  history sampled every 10 s.
- Python standard library only. About 20 MB RAM and well under 1% CPU.
  The socket proxy adds about 10 MB.

## Why an MCP server and not a JSON URL

Artifact pages can't fetch other hosts, so the page reads the server through a
claude.ai custom connector instead. The connector URL carries a long random
token, only Anthropic's outbound IP ranges may call it (`ALLOW_CIDRS`), and
each caller is rate limited. Container data goes through
`tecnativa/docker-socket-proxy` with only `CONTAINERS=1` and `POST=0`, on an
internal network, so the status container can't start, stop or exec anything.
It mounts the host's `/proc` and `/etc/os-release` read-only and never returns
environment variables, commands, mounts, ports or labels beyond the compose
project and service names.

## Deploy (Coolify)

1. New resource, Docker Compose, from this repo, base directory
   `deploy/server-status`, compose file `compose.yaml`.
2. Environment variables:
   - `STATUS_TOKEN`: output of `openssl rand -hex 32`. Keep it secret.
   - `STATUS_CHECKS`: `API=https://api.forge.trainovate.ai/health;App=https://app.forge.trainovate.ai/`
     (one `Name=URL` per site, separated by `;`).
3. Give the `status` service a domain such as `https://status.forge.trainovate.ai`
   (port 8080). Coolify's proxy issues the certificate.
4. Deploy. `docker compose logs status` should print `allowlist on`.

Test from the box itself (the allowlist blocks other callers):

```sh
docker compose exec status wget -qO- --header 'Content-Type: application/json' \
  --post-data '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"get_server_status"}}' \
  "http://127.0.0.1:8080/mcp/$STATUS_TOKEN" | head -c 400
```

## Connect it to Claude

claude.ai, Settings, Connectors, Add custom connector:

- Name: `Forge Server Status` (the artifact looks for this exact name)
- URL: `https://status.forge.trainovate.ai/mcp/<STATUS_TOKEN>`

## Tests

```sh
cd deploy/server-status && python3 -m unittest -v
```
