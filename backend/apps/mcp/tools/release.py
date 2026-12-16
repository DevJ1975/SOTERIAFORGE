"""Release tools (platform superadmins only).

Production changes only by merging to the production branch, so "promote" opens a
release pull request for a person to merge; it never deploys code by itself. The
server deploys with deploy/vps/deploy.sh, run by a person.
"""

from typing import Annotated

from django.conf import settings
from mcp.server.mcpserver import MCPServer
from mcp_types import ToolAnnotations
from pydantic import Field

from .. import integrations
from ..principal import Principal, off_thread, record_platform, run

PROPOSE = ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=True)


def _platform(what: str):
    def check(p: Principal) -> str:
        p.require_superadmin(what)
        return p.member.email or p.member.username

    return check


def _audit(action: str, **details):
    return lambda p: record_platform(p, action, **details)


def register(server: MCPServer) -> None:
    @server.tool(
        annotations=PROPOSE,
        description="Propose a production release: opens a pull request from the staging branch to "
        "the production branch. A person reviews and merges it, then deploys the server.",
    )
    async def forge_open_release_pr(
        title: Annotated[str, Field(min_length=1, max_length=200)],
        notes: Annotated[str, Field(max_length=10000, description="What's in this release.")] = "",
    ) -> dict:
        email = await run(_platform("propose a release"))
        body = (
            f"{notes}\n\n---\nRelease proposed by {email} through the Soteria Forge MCP server. "
            "Review the diff and CI before merging."
        )
        pr = await off_thread(
            integrations.github,
            "POST",
            "/pulls",
            json={
                "title": title,
                "head": settings.FORGE_STAGING_BRANCH,
                "base": settings.FORGE_PRODUCTION_BRANCH,
                "body": body.strip(),
            },
        )
        await run(_audit("release.pr.open", pr=pr["number"]))
        return {"number": pr["number"], "url": pr["html_url"]}
