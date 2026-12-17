"""Generate private media-server configuration; no cloud resources are changed.

Two layouts (docs/forge-live-classroom.md):

- ``own-server`` (default): LiveKit on its own VPS, with Caddy serving the media API
  and the TURN relay on port 443 (compose.yaml).
- ``same-host``: LiveKit beside the Forge app on the main VPS during the beta. The
  Coolify proxy (Traefik) already owns port 443 there, so instead of Caddy this writes
  a Traefik dynamic-config file that routes video.<root> and turn.<root> to LiveKit
  (compose.same-host.yaml, set up by setup-same-host.sh). Moving to its own server later
  is rerunning this with ``--layout own-server`` on the new box.
"""

import argparse
import ipaddress
import json
import re
import secrets
from pathlib import Path

DEFAULT_OUTPUT = Path(__file__).resolve().parent / "runtime"


def hostname(value: str) -> str:
    value = value.lower()
    labels = value.split(".")
    if (
        len(value) > 253
        or len(labels) < 2
        or any(
            not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
            for label in labels
        )
        or labels[-1].isdigit()
    ):
        raise argparse.ArgumentTypeError(
            "Use a DNS hostname, not a URL, IP address or wildcard."
        )
    return value


def public_ipv4(value: str) -> str:
    try:
        address = ipaddress.IPv4Address(value)
    except ipaddress.AddressValueError as exc:
        raise argparse.ArgumentTypeError("Use the VPS's public IPv4 address.") from exc
    if not address.is_global:
        raise argparse.ArgumentTypeError(
            "The VPS address must be publicly routable IPv4."
        )
    return str(address)


def private_ipv4(value: str) -> str:
    try:
        address = ipaddress.IPv4Address(value)
    except ipaddress.AddressValueError as exc:
        raise argparse.ArgumentTypeError(
            "Use the proxy network's gateway IPv4."
        ) from exc
    if not address.is_private:
        raise argparse.ArgumentTypeError(
            "The proxy gateway must be a private (Docker network) address."
        )
    return str(address)


def configuration(
    *,
    media_domain: str,
    turn_domain: str,
    public_ip: str,
    api_key: str,
    api_secret: str,
    layout: str = "own-server",
    proxy_gateway: str | None = None,
) -> dict[str, str]:
    if layout not in {"own-server", "same-host"}:
        raise ValueError(f"Unknown layout {layout!r}")
    if layout == "same-host" and not proxy_gateway:
        raise ValueError(
            "The same-host layout needs the proxy network's gateway address."
        )
    # SNI routing matches LiveKit's official single-VM Caddy layer4 deployment.
    caddy = {
        "admin": {"listen": "127.0.0.1:2019"},
        "logging": {"logs": {"default": {"level": "INFO"}}},
        "storage": {"module": "file_system", "root": "/data"},
        "apps": {
            "tls": {"certificates": {"automate": [media_domain, turn_domain]}},
            "layer4": {
                "servers": {
                    "main": {
                        "listen": [":443"],
                        "routes": [
                            {
                                "match": [{"tls": {"sni": [turn_domain]}}],
                                "handle": [
                                    {"handler": "tls"},
                                    {
                                        "handler": "proxy",
                                        "upstreams": [{"dial": ["127.0.0.1:5349"]}],
                                    },
                                ],
                            },
                            {
                                "match": [{"tls": {"sni": [media_domain]}}],
                                "handle": [
                                    {
                                        "handler": "tls",
                                        "connection_policies": [{"alpn": ["http/1.1"]}],
                                    },
                                    {
                                        "handler": "proxy",
                                        "upstreams": [{"dial": ["127.0.0.1:7880"]}],
                                    },
                                ],
                            },
                        ],
                    }
                }
            },
        },
    }
    livekit = {
        "port": 7880,
        "bind_addresses": ["127.0.0.1"],
        "rtc": {
            "tcp_port": 7881,
            "udp_port": 7882,
            "use_external_ip": False,
            "node_ip": public_ip,
        },
        "redis": {"address": "127.0.0.1:6379"},
        "keys": {api_key: api_secret},
        "logging": {"level": "info"},
        "turn": {
            "enabled": True,
            "domain": turn_domain,
            "tls_port": 5349,
            "udp_port": 3478,
            "external_tls": True,
        },
    }
    if layout == "same-host":
        # No Caddy and no Redis: one LiveKit node needs no Redis, and the Coolify proxy
        # does TLS. LiveKit's HTTP API also listens on the Docker network's gateway so
        # the proxy container can reach it; ufw keeps 7880 and 5349 closed to the
        # internet (setup-same-host.sh).
        del livekit["redis"]
        livekit["bind_addresses"] = ["127.0.0.1", proxy_gateway]

    # The four values the Forge API needs. On the Forge VPS each goes into
    # deploy/vps/.env with deploy/vps/set-secret.sh (docs/forge-live-classroom.md).
    forge_api = (
        f"LIVEKIT_URL=wss://{media_domain}\n"
        f"LIVEKIT_API_URL=https://{media_domain}\n"
        f"LIVEKIT_API_KEY={api_key}\n"
        f"LIVEKIT_API_SECRET={api_secret}\n"
    )
    if layout == "same-host":
        return {
            "livekit.yaml": json.dumps(livekit, indent=2) + "\n",
            "forge-api.env": forge_api,
            "traefik-forge-media.yaml": traefik_routes(
                media_domain, turn_domain, proxy_gateway or ""
            ),
        }
    return {
        "caddy.json": json.dumps(caddy, indent=2) + "\n",
        # JSON is a YAML subset and avoids introducing a templating/YAML dependency.
        "livekit.yaml": json.dumps(livekit, indent=2) + "\n",
        "forge-api.env": forge_api,
    }


def traefik_routes(media_domain: str, turn_domain: str, gateway: str) -> str:
    """Coolify proxy routes for the same-host layout (copied to its dynamic folder).

    - video.<root> is an ordinary HTTPS route (the WebSocket signalling and the API) to
      LiveKit's port 7880. Priority 200 beats the learner app's catch-all tenant route.
    - turn.<root> is a TCP route picked by TLS name (SNI). Traefik checks TCP routes
      before HTTP ones on the same entry point, ends TLS with a Let's Encrypt
      certificate, and passes the plain TURN stream to LiveKit's port 5349. This is the
      route that gets video through company Wi-Fi that only allows HTTPS.
    """
    return f"""# Written by deploy/livekit/configure.py --layout same-host. Do not edit by hand.
http:
  routers:
    forge-video:
      entryPoints: [https]
      rule: "Host(`{media_domain}`)"
      priority: 200
      service: forge-video
      tls: {{certResolver: letsencrypt}}
  services:
    forge-video:
      loadBalancer:
        servers:
          - url: "http://{gateway}:7880"
tcp:
  routers:
    forge-turn:
      entryPoints: [https]
      rule: "HostSNI(`{turn_domain}`)"
      service: forge-turn
      tls: {{certResolver: letsencrypt}}
  services:
    forge-turn:
      loadBalancer:
        servers:
          - address: "{gateway}:5349"
"""


def write_configuration(output: Path, files: dict[str, str]) -> None:
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    for name, content in files.items():
        path = output / name
        with path.open("x", encoding="utf-8") as handle:
            path.chmod(0o600)
            handle.write(content)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--media-domain", required=True, type=hostname)
    parser.add_argument("--turn-domain", required=True, type=hostname)
    parser.add_argument("--public-ip", required=True, type=public_ipv4)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--layout", choices=["own-server", "same-host"], default="own-server"
    )
    parser.add_argument(
        "--proxy-gateway",
        type=private_ipv4,
        help="same-host only: the gateway IP of the Coolify proxy's Docker network",
    )
    args = parser.parse_args()
    if args.layout == "same-host" and not args.proxy_gateway:
        parser.error("--layout same-host needs --proxy-gateway.")
    if args.media_domain == args.turn_domain:
        parser.error("Media and TURN need distinct DNS hostnames for TLS routing.")
    if args.output.exists():
        parser.error(
            f"{args.output} already exists. Refusing to overwrite credentials; "
            "use a new --output directory for intentional key rotation."
        )
    files = configuration(
        media_domain=args.media_domain,
        turn_domain=args.turn_domain,
        public_ip=args.public_ip,
        api_key=f"forge_{secrets.token_hex(12)}",
        api_secret=secrets.token_hex(32),
        layout=args.layout,
        proxy_gateway=args.proxy_gateway,
    )
    write_configuration(args.output, files)
    print(
        f"Private media configuration written to {args.output}. No services were changed."
    )
    print(
        "Copy it securely to the media server. Put the four values in forge-api.env into the "
        "Forge API's settings only (deploy/vps/set-secret.sh), never into a web app."
    )


if __name__ == "__main__":
    main()
