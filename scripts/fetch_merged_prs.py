#!/usr/bin/env python3
"""Fetch merged public pull requests for the portfolio contributions page."""

from __future__ import annotations

import json
import os
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent.parent
OUTPUT_PATH = ROOT / "src" / "data" / "merged_prs.json"
GRAPHQL_URL = "https://api.github.com/graphql"
REST_API_URL = "https://api.github.com"
USERNAME = os.environ.get("GITHUB_USERNAME", "esubaalew")


def request_json(url: str, *, data: dict | None = None, token: str | None = None) -> dict:
    """Send an HTTP request and return parsed JSON."""
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "esubalew-portfolio-contributions-fetcher",
    }
    payload = None
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if data is not None:
        headers["Content-Type"] = "application/json"
        payload = json.dumps(data).encode("utf-8")
    request = Request(url, headers=headers, data=payload)
    with urlopen(request) as response:
        return json.loads(response.read().decode("utf-8"))


def parse_dt(value: str | None) -> datetime | None:
    """Parse a GitHub timestamp."""
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def month_label(month_key: str) -> str:
    """Format YYYY-MM into a human-readable month label."""
    return datetime.strptime(month_key, "%Y-%m").strftime("%b %Y")


def graphql_query(query: str, variables: dict, token: str) -> dict:
    """Run a GraphQL query against GitHub."""
    payload = {"query": query, "variables": variables}
    result = request_json(GRAPHQL_URL, data=payload, token=token)
    if result.get("errors"):
        raise RuntimeError(result["errors"][0].get("message", "GitHub GraphQL error"))
    return result["data"]


def fetch_with_graphql(username: str, token: str) -> tuple[list[dict], int]:
    """Fetch merged PRs and total authored PR count with GitHub GraphQL."""
    merged_query = """
    query($searchQuery: String!, $after: String) {
      search(query: $searchQuery, type: ISSUE, first: 50, after: $after) {
        issueCount
        pageInfo {
          hasNextPage
          endCursor
        }
        nodes {
          ... on PullRequest {
            title
            url
            number
            createdAt
            mergedAt
            additions
            deletions
            changedFiles
            repository {
              nameWithOwner
              url
              owner {
                __typename
                login
                url
              }
            }
            labels(first: 10) {
              nodes {
                name
              }
            }
          }
        }
      }
    }
    """
    total_query = """
    query($searchQuery: String!) {
      search(query: $searchQuery, type: ISSUE, first: 1) {
        issueCount
      }
    }
    """

    merged_search = f"is:pr author:{username} is:merged sort:updated-desc"
    total_search = f"is:pr author:{username} sort:updated-desc"

    merged_prs: list[dict] = []
    cursor = None
    total_merged = 0

    while True:
        data = graphql_query(
            merged_query,
            {"searchQuery": merged_search, "after": cursor},
            token,
        )["search"]
        total_merged = data["issueCount"]
        for node in data["nodes"]:
            if not node:
                continue
            owner = node["repository"]["owner"]
            merged_prs.append(
                {
                    "title": node["title"],
                    "url": node["url"],
                    "number": node["number"],
                    "repo": node["repository"]["nameWithOwner"],
                    "repo_url": node["repository"]["url"],
                    "owner": owner["login"],
                    "owner_type": owner["__typename"],
                    "owner_url": owner["url"],
                    "created_at": node["createdAt"],
                    "merged_at": node["mergedAt"],
                    "additions": node.get("additions") or 0,
                    "deletions": node.get("deletions") or 0,
                    "changed_files": node.get("changedFiles") or 0,
                    "labels": [label["name"] for label in node.get("labels", {}).get("nodes", [])],
                }
            )
        if not data["pageInfo"]["hasNextPage"]:
            break
        cursor = data["pageInfo"]["endCursor"]

    total_public_prs = graphql_query(
        total_query,
        {"searchQuery": total_search},
        token,
    )["search"]["issueCount"]

    if total_merged and not merged_prs:
        raise RuntimeError("GitHub GraphQL returned a merged count but no pull request records.")

    return merged_prs, total_public_prs


def fetch_search_page(query: str, page: int, token: str | None) -> dict:
    """Fetch one GitHub REST search page."""
    params = urlencode({"q": query, "per_page": 100, "page": page})
    return request_json(f"{REST_API_URL}/search/issues?{params}", token=token)


def fetch_with_rest(username: str, token: str | None) -> tuple[list[dict], int]:
    """Fallback fetch using GitHub REST search and pull detail endpoints."""
    merged_query = f"is:pr author:{username} is:merged sort:updated-desc"
    total_query = f"is:pr author:{username} sort:updated-desc"

    first_page = fetch_search_page(merged_query, 1, token)
    total_merged = int(first_page.get("total_count", 0))
    items = list(first_page.get("items", []))
    total_pages = max(1, ((total_merged - 1) // 100) + 1) if total_merged else 1

    for page in range(2, total_pages + 1):
        items.extend(fetch_search_page(merged_query, page, token).get("items", []))

    merged_prs: list[dict] = []
    for item in items:
        detail = request_json(item["pull_request"]["url"], token=token)
        repo = detail["base"]["repo"]
        owner = repo["owner"]
        merged_prs.append(
            {
                "title": item["title"],
                "url": item["html_url"],
                "number": item["number"],
                "repo": repo["full_name"],
                "repo_url": repo["html_url"],
                "owner": owner["login"],
                "owner_type": owner["type"],
                "owner_url": owner["html_url"],
                "created_at": detail.get("created_at"),
                "merged_at": detail.get("merged_at") or item.get("closed_at"),
                "additions": detail.get("additions", 0),
                "deletions": detail.get("deletions", 0),
                "changed_files": detail.get("changed_files", 0),
                "labels": [label["name"] for label in item.get("labels", [])],
            }
        )

    total_public_prs = int(fetch_search_page(total_query, 1, token).get("total_count", 0))
    return merged_prs, total_public_prs


def build_snapshot(username: str, prs: list[dict], total_public_prs: int, source: str) -> dict:
    """Build the normalized snapshot consumed by the static site."""
    prs.sort(key=lambda item: item.get("merged_at", ""), reverse=True)

    repo_counter: Counter[str] = Counter()
    repo_urls: dict[str, str] = {}
    org_counter: Counter[str] = Counter()
    org_meta: dict[str, dict] = {}
    month_counter: Counter[str] = Counter()

    total_changed_lines = 0
    total_changed_files = 0

    for pr in prs:
        repo_counter[pr["repo"]] += 1
        repo_urls.setdefault(pr["repo"], pr.get("repo_url", ""))
        org_counter[pr["owner"]] += 1
        org_meta.setdefault(
            pr["owner"],
            {
                "url": pr.get("owner_url", ""),
                "type": pr.get("owner_type", ""),
            },
        )
        merged_dt = parse_dt(pr.get("merged_at"))
        if merged_dt:
            month_counter[merged_dt.strftime("%Y-%m")] += 1
        total_changed_lines += int(pr.get("additions", 0)) + int(pr.get("deletions", 0))
        total_changed_files += int(pr.get("changed_files", 0))

    total_merged_prs = len(prs)
    average_pr_size = (total_changed_lines / total_merged_prs) if total_merged_prs else 0.0
    average_changed_files = (total_changed_files / total_merged_prs) if total_merged_prs else 0.0
    merge_success_rate = ((total_merged_prs / total_public_prs) * 100) if total_public_prs else 0.0

    top_repos = [
        {"name": name, "count": count, "url": repo_urls.get(name, "")}
        for name, count in repo_counter.most_common(8)
    ]
    contributions_by_org = [
        {
            "name": name,
            "count": count,
            "url": org_meta.get(name, {}).get("url", ""),
            "type": org_meta.get(name, {}).get("type", ""),
        }
        for name, count in org_counter.most_common(8)
    ]
    timeline = [
        {"month": month, "label": month_label(month), "count": count}
        for month, count in sorted(month_counter.items())
    ]

    return {
        "username": username,
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "source": source,
        "stats": {
            "total_merged_prs": total_merged_prs,
            "total_public_prs": total_public_prs,
            "merge_success_rate": round(merge_success_rate, 1),
            "average_pr_size": round(average_pr_size, 1),
            "average_changed_files": round(average_changed_files, 1),
            "repo_count": len(repo_counter),
            "org_count": len(org_counter),
        },
        "top_repos": top_repos,
        "contributions_by_org": contributions_by_org,
        "timeline": timeline,
        "prs": prs,
    }


def write_snapshot(snapshot: dict) -> None:
    """Write the merged PR snapshot to disk."""
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> int:
    """Fetch merged PRs and write a normalized snapshot."""
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")

    try:
        if token:
            prs, total_prs = fetch_with_graphql(USERNAME, token)
            source = "graphql"
        else:
            prs, total_prs = fetch_with_rest(USERNAME, None)
            source = "rest-fallback"
    except Exception as exc:
        if OUTPUT_PATH.exists():
            print(f"warning: failed to refresh merged PR snapshot: {exc}", file=sys.stderr)
            print("warning: keeping the existing snapshot", file=sys.stderr)
            return 0
        raise

    snapshot = build_snapshot(USERNAME, prs, total_prs, source)
    write_snapshot(snapshot)
    print(f"Fetched {len(prs)} merged PRs for {USERNAME} via {source}")
    print(f"Wrote {OUTPUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
