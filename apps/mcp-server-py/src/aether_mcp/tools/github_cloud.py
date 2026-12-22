"""GitHub operations on explicitly configured repositories."""

import asyncio
from urllib.parse import quote

from pydantic import Field

from aether_mcp.tools.api_gateway import Endpoint, read, send
from aether_mcp.tools.registry import Arguments, Registry


class Repo(Arguments):
    repo: str = Field(pattern=r"^[\w-]+/[\w.-]+$", max_length=160)


class File(Repo):
    path: str = Field(min_length=1, max_length=512)
    ref: str = Field(default="HEAD", max_length=200)


class Issue(Repo):
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(max_length=16000)
    number: int | None = Field(default=None, gt=0)


class Dispatch(Repo):
    workflow: str = Field(pattern=r"^[\w-]+\.ya?ml$")
    ref: str = Field(min_length=1, max_length=200)
    inputs: dict[str, str] = Field(default_factory=dict, max_length=10)


def register_github(
    registry: Registry, repos: frozenset[str], token: str, workflows: frozenset[str]
) -> None:
    def endpoint(repo: str, suffix: str) -> Endpoint:
        if repo not in repos or repo.split("/")[1] in (".", ".."):
            raise ValueError("Repository unavailable")
        return Endpoint("https://api.github.com/repos/" + repo + suffix, token)

    async def overview(args: Repo) -> object:
        """Fetch repository details, root files, commits, pull requests and runs."""
        paths = {
            "repository": "",
            "files": "/contents",
            "commits": "/commits?per_page=5",
            "pulls": "/pulls?per_page=5",
            "actions": "/actions/runs?per_page=5",
        }
        return {
            key: await read(endpoint(args.repo, path)) for key, path in paths.items()
        }

    async def file(args: File) -> object:
        """Read a repository file as GitHub contents API metadata and base64."""
        if any(part in {"", ".", ".."} for part in args.path.split("/")):
            raise ValueError("Invalid path")
        path = "/contents/" + quote(args.path) + "?ref=" + quote(args.ref, safe="")
        return await read(endpoint(args.repo, path))

    async def issue(args: Issue) -> object:
        """Open an issue or comment on an existing issue or pull request."""
        path = "/issues"
        data: dict[str, object] = {"body": args.body}
        if args.number:
            path += f"/{args.number}/comments"
        else:
            data["title"] = args.title
        return await asyncio.to_thread(send, endpoint(args.repo, path), "POST", data)

    async def dispatch(args: Dispatch) -> object:
        """Dispatch a permitted workflow on an explicitly enabled ref."""
        if f"{args.repo}:{args.workflow}@{args.ref}" not in workflows:
            raise ValueError("Workflow unavailable")
        path = f"/actions/workflows/{args.workflow}/dispatches"
        data: dict[str, object] = {"ref": args.ref, "inputs": args.inputs}
        await asyncio.to_thread(send, endpoint(args.repo, path), "POST", data)
        url = f"https://github.com/{args.repo}/actions/workflows/{args.workflow}"
        return {"tracking": url}

    registry.add("github_repo_overview", "read", Repo, overview)
    registry.add("github_file_read", "read", File, file)
    registry.add("github_issue_or_pr_create", "write", Issue, issue)
    registry.add("github_workflow_dispatch", "write", Dispatch, dispatch)
