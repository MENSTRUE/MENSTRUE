import json
import os
import re
import sys
import urllib.error
import urllib.request

USERNAME = os.environ.get("GITHUB_USERNAME", "MENSTRUE")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
README_PATH = "README.md"
MAX_ITEMS = 8

START_MARKER = "<!--START_SECTION:activity-->"
END_MARKER = "<!--END_SECTION:activity-->"


def fetch_events(username: str) -> list:
    url = f"https://api.github.com/users/{username}/events/public?per_page=100"
    headers = {
        "User-Agent": f"{username}-profile-updater",
        "Accept": "application/vnd.github+json",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def clean_text(text: str, limit: int = 75) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    text = (
        text.replace("|", "/")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("[", "(")
        .replace("]", ")")
    )
    if len(text) > limit:
        text = text[: limit - 1].rstrip() + "…"
    return text


def format_event(event: dict) -> str | None:
    etype = event.get("type", "")
    repo = (event.get("repo") or {}).get("name", "")
    if not repo:
        return None
    repo_url = f"https://github.com/{repo}"
    date = (event.get("created_at") or "")[:10]
    payload = event.get("payload") or {}

    if etype == "PushEvent":
        commits = payload.get("commits") or []
        size = payload.get("size") or len(commits)
        if commits:
            raw_msg = (commits[-1].get("message") or "").strip()
            first_line = raw_msg.splitlines()[0] if raw_msg else ""
            msg = clean_text(first_line)
            suffix = f" ({size} commits)" if size > 1 else ""
            note = f" — _{msg}_" if msg else ""
            return f"- `{date}` · Pushed{suffix} to [{repo}]({repo_url}){note}"
        branch = clean_text(payload.get("ref", "").replace("refs/heads/", ""), 32)
        target = f" `{branch}` on" if branch else " to"
        return f"- `{date}` · Pushed{target} [{repo}]({repo_url})"

    if etype == "CreateEvent":
        ref_type = payload.get("ref_type", "item")
        ref = clean_text(payload.get("ref") or "", 40)
        if ref_type == "repository":
            return f"- `{date}` · Created repository [{repo}]({repo_url})"
        if ref:
            return f"- `{date}` · Created {ref_type} `{ref}` in [{repo}]({repo_url})"
        return f"- `{date}` · Created {ref_type} in [{repo}]({repo_url})"

    if etype == "PullRequestEvent":
        action = payload.get("action", "")
        pr = payload.get("pull_request") or {}
        if action == "closed" and pr.get("merged"):
            action = "merged"
        if action not in {"opened", "merged", "closed", "reopened"}:
            return None
        num = pr.get("number")
        title = clean_text(pr.get("title") or "")
        pr_url = pr.get("html_url") or repo_url
        label = f"#{num}" if num else "PR"
        note = f" — _{title}_" if title else ""
        return f"- `{date}` · {action.capitalize()} PR [{label}]({pr_url}) in [{repo}]({repo_url}){note}"

    if etype == "IssuesEvent":
        action = payload.get("action", "")
        if action not in {"opened", "closed", "reopened"}:
            return None
        issue = payload.get("issue") or {}
        num = issue.get("number")
        title = clean_text(issue.get("title") or "")
        issue_url = issue.get("html_url") or repo_url
        label = f"#{num}" if num else "issue"
        note = f" — _{title}_" if title else ""
        return f"- `{date}` · {action.capitalize()} issue [{label}]({issue_url}) in [{repo}]({repo_url}){note}"

    if etype == "WatchEvent":
        return f"- `{date}` · Starred [{repo}]({repo_url})"

    if etype == "ForkEvent":
        return f"- `{date}` · Forked [{repo}]({repo_url})"

    if etype == "ReleaseEvent":
        action = payload.get("action", "published")
        tag = clean_text((payload.get("release") or {}).get("tag_name") or "", 30)
        tag_txt = f" `{tag}`" if tag else ""
        return f"- `{date}` · {action.capitalize()} release{tag_txt} in [{repo}]({repo_url})"

    return None


def main() -> None:
    try:
        events = fetch_events(USERNAME)
    except urllib.error.URLError as exc:
        print(f"Failed to fetch events: {exc}", file=sys.stderr)
        sys.exit(1)

    lines = []
    seen = set()
    for ev in events:
        item = format_event(ev)
        if item and item not in seen:
            seen.add(item)
            lines.append(item)
        if len(lines) >= MAX_ITEMS:
            break

    body = "\n".join(lines) if lines else "_No recent public activity found._"
    new_block = f"{START_MARKER}\n{body}\n{END_MARKER}"

    with open(README_PATH, "r", encoding="utf-8") as fh:
        content = fh.read()

    if START_MARKER not in content or END_MARKER not in content:
        print("Activity markers not found in README.md", file=sys.stderr)
        sys.exit(1)

    pattern = re.compile(
        re.escape(START_MARKER) + r".*?" + re.escape(END_MARKER),
        re.DOTALL,
    )
    updated = pattern.sub(lambda _: new_block, content, count=1)

    if updated != content:
        with open(README_PATH, "w", encoding="utf-8") as fh:
            fh.write(updated)
        print("README.md activity feed updated.")
    else:
        print("README.md activity feed unchanged.")


if __name__ == "__main__":
    main()
