"""GitHub issues and issue events over REST (`gh api`), with ETag caching.

Polled every 60 s. Page 1 of each endpoint is requested with If-None-Match, so an
unchanged repository costs one 304 per endpoint (304s do not count against the REST rate
limit). Issues are refetched with `since=<last update>`; events are paged until a known
event id. Only the fields the dashboard uses are kept: no issue bodies, except the
`Blocked by:` numbers and the `Found by:` tag.
"""

import json
import re
import subprocess

SLUG = re.compile(r"github\.com[:/]+([^/]+/[^/]+?)(?:\.git)?/?$")


def slug_of(origin_url):
    m = SLUG.search(origin_url or "")
    return m.group(1) if m else None


class GhError(Exception):
    pass


def gh_get(path, etag=None, timeout=60):
    """(status, etag, link header, parsed body or None)."""
    cmd = ["gh", "api", "-i", path]
    if etag:
        cmd[2:2] = ["-H", f"If-None-Match: {etag}"]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise GhError(str(e)) from e
    out = r.stdout.replace("\r\n", "\n")
    head, _, body = out.partition("\n\n")
    m = re.match(r"HTTP/[\d.]+ (\d+)", head)
    if not m:
        raise GhError((r.stderr or out).strip()[:200] or f"gh exited {r.returncode}")
    status = int(m.group(1))
    hdr = {}
    for line in head.splitlines()[1:]:
        k, _, v = line.partition(":")
        hdr[k.strip().lower()] = v.strip()
    if status == 304:
        return status, etag, "", None
    if status >= 400:
        raise GhError(f"HTTP {status}: {body.strip()[:200]}")
    try:
        data = json.loads(body) if body.strip() else None
    except ValueError as e:
        raise GhError(f"bad JSON from {path}") from e
    return status, hdr.get("etag"), hdr.get("link", ""), data


def reduce_issue(i):
    body = i.get("body") or ""
    blocked = re.findall(r"^Blocked by:(.*)$", body, re.M)
    found = re.search(r"^Found by:\s*(\S+)", body, re.M)
    return {
        "number": i["number"],
        "title": (i.get("title") or "")[:200],
        "state": i.get("state"),
        "labels": sorted(
            l["name"] for l in i.get("labels") or [] if isinstance(l, dict)
        ),
        "created_at": i.get("created_at"),
        "closed_at": i.get("closed_at"),
        "updated_at": i.get("updated_at"),
        "user": (i.get("user") or {}).get("login"),
        "blocked_by": [int(x) for line in blocked for x in re.findall(r"#(\d+)", line)],
        "found_by": found.group(1) if found else None,
    }


def reduce_event(e):
    return {
        "id": e.get("id"),
        "event": e.get("event"),
        "created_at": e.get("created_at"),
        "issue": (e.get("issue") or {}).get("number"),
        "label": (e.get("label") or {}).get("name"),
        "actor": (e.get("actor") or {}).get("login"),
        "is_pr": bool((e.get("issue") or {}).get("pull_request")),
    }


def poll_issues(slug, cache, issues, max_pages=20):
    """Merge changed issues into `issues` ({number: issue}); returns how many changed.
    The URL carries `since`, which moves only when an issue changes, so an idle repository
    keeps answering 304 to the stored ETag."""
    etags = cache.setdefault("etags", {})
    since = cache.get("issues_since")
    base = f"repos/{slug}/issues?state=all&per_page=100&sort=updated&direction=asc"
    if since:
        base += f"&since={since}"
    changed = 0
    for page in range(1, max_pages + 1):
        url = f"{base}&page={page}"
        status, etag, link, data = gh_get(url, etags.get(url) if page == 1 else None)
        if status == 304:
            return 0
        if page == 1:
            etags.clear()
            etags[url] = etag
        for i in data or []:
            if "pull_request" in i:
                continue
            issues[i["number"]] = reduce_issue(i)
            changed += 1
            if i.get("updated_at", "") > (cache.get("issues_since") or ""):
                cache["issues_since"] = i.get("updated_at")
        if 'rel="next"' not in link:
            break
    return changed


def poll_events(slug, cache, known_ids, max_pages=10):
    """New issue events (newest first from the API), oldest first in the result."""
    new = []
    for page in range(1, max_pages + 1):
        status, etag, link, data = gh_get(
            f"repos/{slug}/issues/events?per_page=100&page={page}",
            cache.get("events_etag") if page == 1 else None,
        )
        if status == 304:
            return []
        if page == 1:
            cache["events_etag"] = etag
        stop = False
        for e in data or []:
            if e.get("id") in known_ids:
                stop = True
                break
            new.append(reduce_event(e))
        if stop or 'rel="next"' not in link:
            break
    return list(reversed(new))
