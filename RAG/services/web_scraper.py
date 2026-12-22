from __future__ import annotations

import html as html_mod
import ipaddress
import re
import socket
from urllib.parse import urljoin, urlparse

import httpx

_MAX_HTML_BYTES = 3 * 1024 * 1024  # 3 MB safety limit
_BLOCKED_HOSTS = {"localhost", "metadata.google.internal", "metadata"}


def validate_public_url(url: str) -> str:
    """
    Strict SSRF guard: allows only public http/https URLs and blocks loopback,
    private RFC1918, link-local, multicast, reserved, and cloud metadata IPs.
    """
    cleaned = (url or "").strip()
    if not cleaned:
        raise ValueError("URL cannot be empty.")
    if not cleaned.startswith(("http://", "https://")):
        cleaned = f"https://{cleaned}"

    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("Only http:// and https:// URLs are allowed.")
    host = (parsed.hostname or "").strip().lower()
    if not host or host in _BLOCKED_HOSTS or host.endswith(".local"):
        raise ValueError("Access to local or internal hosts is blocked.")

    try:
        addr_infos = socket.getaddrinfo(host, None)
    except socket.gaierror as exc:
        raise ValueError(f"Could not resolve hostname '{host}'.") from exc

    for info in addr_infos:
        ip_str = info[4][0]
        try:
            ip = ipaddress.ip_address(ip_str)
        except ValueError:
            continue
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
        ):
            raise ValueError("Access to private or internal IP addresses is blocked.")

    return cleaned


def html_to_markdown(raw_html: str, source_url: str) -> tuple[str, str]:
    """Extract readable article title and structured Markdown text from HTML."""
    title_match = re.search(r"<title[^>]*>(.*?)</title>", raw_html, flags=re.I | re.S)
    title = html_mod.unescape(re.sub(r"\s+", " ", title_match.group(1)).strip()) if title_match else source_url

    # Prefer <article> or <main> content if present
    body = raw_html
    article_match = re.search(r"<(article|main)[^>]*>(.*?)</\1>", raw_html, flags=re.I | re.S)
    if article_match and len(article_match.group(2)) > 250:
        body = article_match.group(2)

    # Remove non-content elements
    body = re.sub(
        r"<(script|style|noscript|svg|iframe|nav|header|footer|aside|form)[^>]*>.*?</\1>",
        " ",
        body,
        flags=re.I | re.S,
    )
    # Remove HTML comments
    body = re.sub(r"<!--.*?-->", " ", body, flags=re.S)

    # Preserve semantic structure as clean Markdown
    body = re.sub(r"<h1[^>]*>(.*?)</h1>", lambda m: f"\n\n# {_strip_tags(m.group(1))}\n\n", body, flags=re.I | re.S)
    body = re.sub(r"<h2[^>]*>(.*?)</h2>", lambda m: f"\n\n## {_strip_tags(m.group(1))}\n\n", body, flags=re.I | re.S)
    body = re.sub(r"<h3[^>]*>(.*?)</h3>", lambda m: f"\n\n### {_strip_tags(m.group(1))}\n\n", body, flags=re.I | re.S)
    body = re.sub(r"<li[^>]*>(.*?)</li>", lambda m: f"\n- {_strip_tags(m.group(1))}", body, flags=re.I | re.S)
    body = re.sub(r"<(p|div|section|br|tr)[^>]*>", "\n", body, flags=re.I)
    body = re.sub(r"</(p|div|section|table)>", "\n\n", body, flags=re.I)
    body = re.sub(r"<[^>]+>", " ", body)

    text = html_mod.unescape(body)
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.splitlines()]
    lines = [ln for ln in lines if ln]

    # Collapse excessive duplicate blank lines
    cleaned = "\n\n".join(lines).strip()
    if len(cleaned) < 40:
        raise ValueError("Could not extract readable text from this web page (it may require JavaScript).")

    header = f"# {title}\n\n> Source URL: {source_url}\n\n"
    return title[:120], header + cleaned[:120_000]


def _strip_tags(fragment: str) -> str:
    return re.sub(r"\s+", " ", html_mod.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


def scrape_url(url: str, timeout: float = 18.0) -> dict[str, str]:
    """Fetch a public web page safely (with SSRF checks on redirects) and return clean Markdown."""
    current = validate_public_url(url)
    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; AuraBot/1.0; +https://github.com/spacecoder111/aura-agentic-rag)",
        "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.5",
    }

    with httpx.Client(timeout=timeout, follow_redirects=False) as client:
        resp = None
        for _ in range(5):
            resp = client.get(current, headers=headers)
            if resp.status_code in (301, 302, 303, 307, 308):
                loc = resp.headers.get("location")
                if not loc:
                    break
                next_url = urljoin(current, loc)
                current = validate_public_url(next_url)
                continue
            break

    if resp is None:
        raise ValueError("Failed to fetch URL.")
    if resp.status_code >= 400:
        raise ValueError(f"Website returned HTTP {resp.status_code}.")

    content_type = (resp.headers.get("content-type") or "").lower()
    raw = resp.content[:_MAX_HTML_BYTES]
    if "application/pdf" in content_type:
        raise ValueError("This URL points to a PDF file. Download and upload it directly for OCR indexing.")

    text_body = raw.decode(resp.encoding or "utf-8", errors="ignore")
    if "text/plain" in content_type or "text/markdown" in content_type:
        title = urlparse(current).path.rsplit("/", 1)[-1] or urlparse(current).hostname or "web_page"
        markdown = f"# {title}\n\n> Source URL: {current}\n\n{text_body.strip()[:120_000]}"
    else:
        title, markdown = html_to_markdown(text_body, current)

    slug = re.sub(r"[^a-zA-Z0-9]+", "_", title).strip("_")[:60] or "web_page"
    return {
        "url": current,
        "title": title,
        "filename": f"{slug}.md",
        "markdown": markdown,
    }
