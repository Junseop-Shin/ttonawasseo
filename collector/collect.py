#!/usr/bin/env python3
"""
또 나왔어?! — 경량 AI 신기능·출시 후보 수집기 (Python 표준 라이브러리 전용)

Orca Automation의 --precheck로 실행됩니다:
- 새 후보가 1건 이상 있으면 data/drafts/pending.json에 저장하고 exit 0 (봇 기동)
- 새 후보가 0건이면 exit 1 (봇 호출 스킵, 토큰 0)
"""

from __future__ import annotations

import argparse
import email.utils
import html
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
SOURCES_PATH = DATA_DIR / "sources.json"
SEEN_PATH = DATA_DIR / "seen.json"
PENDING_PATH = DATA_DIR / "drafts" / "pending.json"
RELEASES_DIR = DATA_DIR / "releases"

KST = timezone(timedelta(hours=9))
USER_AGENT = "ttonawasseo-collector/1.0 (+https://aitrending.nuclearbomb6518.com)"
HTTP_TIMEOUT = 15

UTM_PARAMS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "ref",
    "source",
}


def normalize_url(url: str) -> str:
    url = url.strip()
    if not url:
        return ""
    parsed = urllib.parse.urlsplit(url)
    query_pairs = [
        (k, v)
        for k, v in urllib.parse.parse_qsl(parsed.query, keep_blank_values=False)
        if k.lower() not in UTM_PARAMS
    ]
    clean_path = parsed.path.rstrip("/") or "/"
    return urllib.parse.urlunsplit(
        (
            parsed.scheme.lower() or "https",
            parsed.netloc.lower(),
            clean_path,
            urllib.parse.urlencode(query_pairs),
            "",
        )
    )


def strip_html(raw: str, max_len: int = 700) -> str:
    if not raw:
        return ""
    text = html.unescape(raw)
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", text, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > max_len:
        text = text[: max_len - 1].rstrip() + "…"
    return text


def parse_dt(raw: str | None) -> datetime | None:
    if not raw:
        return None
    raw = raw.strip()
    try:
        dt = email.utils.parsedate_to_datetime(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(KST)
    except Exception:
        pass
    try:
        iso = raw.replace("Z", "+00:00")
        dt = datetime.fromisoformat(iso)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(KST)
    except Exception:
        return None


def http_get(url: str) -> bytes:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/rss+xml, application/atom+xml, application/xml, application/json, text/xml, */*",
        },
    )
    with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as resp:
        return resp.read()


def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def child_text(elem: ET.Element, *names: str) -> str:
    wanted = set(names)
    for child in elem:
        if local_name(child.tag) in wanted and child.text:
            return child.text.strip()
    return ""


def parse_feed(xml_bytes: bytes, source: dict) -> list[dict]:
    items: list[dict] = []
    root = ET.fromstring(xml_bytes)
    root_tag = local_name(root.tag)

    if root_tag == "feed":  # Atom
        for entry in root:
            if local_name(entry.tag) != "entry":
                continue
            title = child_text(entry, "title")
            link = ""
            for child in entry:
                if local_name(child.tag) == "link":
                    rel = child.attrib.get("rel", "alternate")
                    href = child.attrib.get("href", "")
                    if href and (rel == "alternate" or not link):
                        link = href
            published_raw = child_text(entry, "published", "updated")
            summary_raw = child_text(entry, "summary", "content")
            if title and link:
                items.append(
                    {
                        "title": strip_html(title, 200),
                        "url": normalize_url(link),
                        "published": parse_dt(published_raw),
                        "snippet": strip_html(summary_raw),
                    }
                )
    else:  # RSS 2.0 / RDF
        for item in root.iter():
            if local_name(item.tag) != "item":
                continue
            title = child_text(item, "title")
            link = child_text(item, "link")
            published_raw = child_text(item, "pubDate", "date", "published", "updated")
            summary_raw = child_text(item, "description", "encoded", "summary")
            if title and link:
                items.append(
                    {
                        "title": strip_html(title, 200),
                        "url": normalize_url(link),
                        "published": parse_dt(published_raw),
                        "snippet": strip_html(summary_raw),
                    }
                )

    return items


QUANT_SUFFIX_RE = re.compile(r"-(GGUF|AWQ|GPTQ|EXL2|FP8|INT4|INT8|MLX|BNB|NF4)$", re.I)


def fetch_huggingface_org(source: dict, cutoff: datetime) -> list[dict]:
    org = source["org"]
    min_likes = int(source.get("min_likes", 20))
    skip_quants = bool(source.get("skip_quants", True))
    url = (
        f"https://huggingface.co/api/models?author={urllib.parse.quote(org)}"
        f"&sort=createdAt&direction=-1&limit=10"
    )
    data = json.loads(http_get(url).decode("utf-8", errors="replace"))
    results: list[dict] = []
    for m in data:
        model_id = (m.get("id") or "").strip()
        if not model_id:
            continue
        if skip_quants and QUANT_SUFFIX_RE.search(model_id):
            continue
        likes = int(m.get("likes") or 0)
        downloads = int(m.get("downloads") or 0)
        if likes < min_likes:
            continue
        pub = parse_dt(m.get("createdAt"))
        if pub and pub < cutoff:
            continue
        pipeline_tag = m.get("pipeline_tag") or "model"
        tags = [t for t in (m.get("tags") or [])[:6] if isinstance(t, str) and ":" not in t]
        results.append(
            {
                "title": f"{model_id} 오픈소스 모델 공개",
                "url": normalize_url(f"https://huggingface.co/{model_id}"),
                "published": pub,
                "snippet": (
                    f"Hugging Face {org} 신규 모델 · 유형: {pipeline_tag} · "
                    f"좋아요 {likes:,} · 다운로드 {downloads:,} · 태그: {', '.join(tags)}"
                ),
            }
        )
    return results


def fetch_markdown_changelog(source: dict, cutoff: datetime) -> list[dict]:
    md = http_get(source["url"]).decode("utf-8", errors="replace")
    base_url = source.get("base_url") or source["url"]
    parsed_base = urllib.parse.urlsplit(base_url)
    origin = f"{parsed_base.scheme}://{parsed_base.netloc}"

    # Split by level-3 release links like: ### [v2.41.2](/releases?...)
    blocks = re.split(r"(?m)^###\s+\[", md)
    results: list[dict] = []
    for block in blocks[1:12]:
        header_match = re.match(r"([^\]]+)\]\(([^)\s]+)", block)
        if not header_match:
            continue
        version = header_match.group(1).strip()
        href = header_match.group(2).strip()
        full_url = urllib.parse.urljoin(origin, href)

        # Look for an English date like "December 15, 2026"
        date_match = re.search(
            r"\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},\s+\d{4}\b",
            block,
        )
        pub = None
        if date_match:
            try:
                pub = datetime.strptime(date_match.group(0), "%B %d, %Y").replace(tzinfo=KST)
            except Exception:
                pub = None
        if pub and pub < cutoff:
            continue

        # Secondary heading (### Title) if present
        sub_match = re.search(r"(?m)^###\s+(.+)$", block)
        headline = sub_match.group(1).strip() if sub_match else version
        clean_snippet = strip_html(re.sub(r"[#*`>\[\]]", " ", block), 650)

        results.append(
            {
                "title": f"{source.get('name', 'Release')} {version} — {headline}",
                "url": normalize_url(full_url),
                "published": pub,
                "snippet": clean_snippet,
            }
        )
    return results


NSFW_BLOCK_RE = re.compile(r"\b(hentai|porn|nsfw|adult|erotic|xxx|18\+)\b", re.I)


def fetch_github_trending(source: dict, cutoff: datetime) -> list[dict]:
    since = source.get("since", "weekly")
    min_stars = int(source.get("min_weekly_stars", 500))
    url = f"https://github.com/trending?since={urllib.parse.quote(since)}"
    body = http_get(url).decode("utf-8", errors="replace")
    articles = re.findall(r'<article class="Box-row">(.*?)</article>', body, re.S)
    now = datetime.now(KST)
    results: list[dict] = []

    for art in articles:
        repo_match = re.search(r'<h2[^>]*>.*?href="/([^"]+)"', art, re.S)
        if not repo_match:
            continue
        repo = repo_match.group(1).strip()
        desc_match = re.search(r'<p class="col-9[^>]*>(.*?)</p>', art, re.S)
        desc = strip_html(desc_match.group(1), 400) if desc_match else ""
        stars_match = re.search(r"([\d,]+)\s+stars\s+this\s+(?:week|day|month)", art)
        stars_week = int(stars_match.group(1).replace(",", "")) if stars_match else 0

        if stars_week < min_stars:
            continue
        if NSFW_BLOCK_RE.search(f"{repo} {desc}"):
            continue

        results.append(
            {
                "title": f"[GitHub 주간 트렌딩 +{stars_week:,}★] {repo}",
                "url": normalize_url(f"https://github.com/{repo}"),
                "published": now,
                "snippet": f"주간 스타 +{stars_week:,} · {desc}" if desc else f"주간 스타 +{stars_week:,}",
            }
        )
    return results


def fetch_hn_algolia(source: dict, cutoff: datetime) -> list[dict]:
    cutoff_ts = int(cutoff.timestamp())
    min_points = int(source.get("min_points", 100))
    tags = source.get("tags", "story")
    queries = source.get("queries", ["AI"])
    seen_ids: set[str] = set()
    results: list[dict] = []

    for q in queries:
        params = urllib.parse.urlencode(
            {
                "query": q,
                "tags": tags,
                "numericFilters": f"created_at_i>{cutoff_ts},points>={min_points}",
                "hitsPerPage": 10,
            }
        )
        url = f"https://hn.algolia.com/api/v1/search_by_date?{params}"
        data = json.loads(http_get(url).decode("utf-8", errors="replace"))
        for hit in data.get("hits", []):
            oid = str(hit.get("objectID", ""))
            if not oid or oid in seen_ids:
                continue
            seen_ids.add(oid)
            title = (hit.get("title") or "").strip()
            story_url = (hit.get("url") or "").strip()
            hn_url = f"https://news.ycombinator.com/item?id={oid}"
            target_url = normalize_url(story_url or hn_url)
            if not title or not target_url:
                continue
            points = hit.get("points", 0)
            comments = hit.get("num_comments", 0)
            results.append(
                {
                    "title": title,
                    "url": target_url,
                    "published": parse_dt(hit.get("created_at")),
                    "snippet": f"HN {points} pts · 댓글 {comments}개 · 토론: {hn_url}",
                    "extra_links": [{"label": "HN 토론", "url": hn_url, "type": "community"}]
                    if story_url
                    else [],
                }
            )
    return results


PRERELEASE_RE = re.compile(
    r"(^|\b|[-._/])(alpha|beta|rc\d*|nightly|canary|dev|pre|preview|next|staging)(\b|[-._/\d]|$)",
    re.I,
)


def is_noisy_github_release(title: str, url: str) -> bool:
    if PRERELEASE_RE.search(title) or PRERELEASE_RE.search(url.rsplit("/", 1)[-1]):
        return True
    # Skip internal monorepo sub-package tags like sdk/ui/v0.2.3
    if re.match(r"^[a-z0-9_-]+/[a-z0-9_-]+/v?\d", title, re.I):
        return True
    return False


def matches_keywords(item: dict, keywords: list[str] | None) -> bool:
    if not keywords:
        return True
    haystack = f"{item.get('title', '')} {item.get('snippet', '')}".lower()
    return any(re.search(rf"\b{re.escape(kw.lower())}\b", haystack) for kw in keywords)


def load_known_urls() -> set[str]:
    known: set[str] = set()
    if SEEN_PATH.exists():
        try:
            seen_data = json.loads(SEEN_PATH.read_text(encoding="utf-8"))
            known.update(normalize_url(u) for u in seen_data.get("seen", {}).keys())
        except Exception:
            pass
    if RELEASES_DIR.exists():
        for path in RELEASES_DIR.glob("*.json"):
            try:
                rows = json.loads(path.read_text(encoding="utf-8"))
                for row in rows:
                    for link in row.get("links", []):
                        if link.get("url"):
                            known.add(normalize_url(link["url"]))
            except Exception:
                pass
    return known


def collect(lookback_days_override: int | None = None, dry_run: bool = False) -> int:
    cfg = json.loads(SOURCES_PATH.read_text(encoding="utf-8"))
    defaults = cfg.get("defaults", {})
    lookback_days = lookback_days_override or int(defaults.get("lookback_days", 7))
    max_per_source = int(defaults.get("max_items_per_source", 5))
    max_total = int(defaults.get("max_total_candidates", 25))

    now = datetime.now(KST)
    cutoff = now - timedelta(days=lookback_days)
    known_urls = load_known_urls()

    existing_pending: list[dict] = []
    if PENDING_PATH.exists():
        try:
            existing_pending = json.loads(PENDING_PATH.read_text(encoding="utf-8"))
        except Exception:
            existing_pending = []
    pending_urls = {normalize_url(p.get("url", "")) for p in existing_pending}

    new_candidates: list[dict] = []
    errors: list[str] = []

    for source in cfg.get("sources", []):
        src_type = source.get("type")
        src_id = source.get("id", "unknown")
        try:
            if src_type == "rss":
                raw_items = parse_feed(http_get(source["url"]), source)
            elif src_type == "github_releases":
                feed_url = f"https://github.com/{source['repo']}/releases.atom"
                raw_items = parse_feed(http_get(feed_url), source)
            elif src_type == "hn_algolia":
                raw_items = fetch_hn_algolia(source, cutoff)
            elif src_type == "huggingface_org":
                raw_items = fetch_huggingface_org(source, cutoff)
            elif src_type == "markdown_changelog":
                raw_items = fetch_markdown_changelog(source, cutoff)
            elif src_type == "github_trending":
                raw_items = fetch_github_trending(source, cutoff)
            else:
                continue
        except Exception as exc:
            errors.append(f"{src_id}: {exc}")
            continue

        added_for_source = 0
        for item in raw_items:
            if added_for_source >= max_per_source:
                break
            url = normalize_url(item["url"])
            if not url or url in known_urls or url in pending_urls:
                continue
            pub = item.get("published")
            if pub and pub < cutoff:
                continue
            if src_type == "github_releases" and source.get("skip_prerelease", True):
                if is_noisy_github_release(item["title"], url):
                    continue
            if not matches_keywords(item, source.get("keywords")):
                continue

            candidate = {
                "source_id": src_id,
                "source_name": source.get("name", src_id),
                "vendor_hint": source.get("vendor", "Community"),
                "tier": source.get("tier", 2),
                "default_category": source.get("default_category", "tool"),
                "title": item["title"],
                "url": url,
                "published_at": pub.isoformat() if pub else now.isoformat(),
                "snippet": item.get("snippet", ""),
                "extra_links": item.get("extra_links", []),
                "collected_at": now.isoformat(),
            }
            new_candidates.append(candidate)
            pending_urls.add(url)
            added_for_source += 1

    # Prioritize Tier 1 official sources, then newest first
    new_candidates.sort(key=lambda x: (x["tier"], -parse_dt(x["published_at"]).timestamp()))
    combined = (existing_pending + new_candidates)[:max_total]

    if not dry_run:
        PENDING_PATH.parent.mkdir(parents=True, exist_ok=True)
        PENDING_PATH.write_text(
            json.dumps(combined, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    print(
        f"[collect] new={len(new_candidates)} total_pending={len(combined)} errors={len(errors)}"
    )
    if errors:
        for err in errors:
            print(f"  warn: {err}", file=sys.stderr)

    return 0 if len(combined) > 0 else 1


def main() -> None:
    parser = argparse.ArgumentParser(description="또 나왔어?! AI release collector")
    parser.add_argument("--lookback-days", type=int, default=None)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    sys.exit(collect(lookback_days_override=args.lookback_days, dry_run=args.dry_run))


if __name__ == "__main__":
    main()
