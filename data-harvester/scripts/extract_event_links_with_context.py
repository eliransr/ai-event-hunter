import json
import re
from urllib.parse import urljoin, urlparse


def main(input_data):
    # ── Parse Input ──────────────────────────────────────────────
    if isinstance(input_data, str):
        try:
            input_data = json.loads(input_data)
        except:
            pass

    # Accept markdown directly OR html as fallback
    raw_markdown = (
        input_data.get('markdown', '') or
        input_data.get('data', '') or
        input_data.get('html', '')
        if isinstance(input_data, dict) else str(input_data)
    )
    source_url = (
        input_data.get('source_url', 'http://example.com')
        if isinstance(input_data, dict) else 'http://example.com'
    )
    try:
        max_length = int(input_data.get('max_length', 30000)) if isinstance(input_data, dict) else 30000
    except (ValueError, TypeError):
        max_length = 30000

    # ── Excluded domains ─────────────────────────────────────────
    excluded_domains = [
        'facebook.com', 'fb.com', 'fb.watch', 'twitter.com',
        'instagram.com', 'whatsapp.com', 'youtube.com', 'youtu.be',
        'tiktok.com', 'tinyurl.com', 'linkedin.com',
        't.me', 'telegram.org', 'discord.com', 'discord.gg'
    ]

    # ── Excluded extensions ──────────────────────────────────────
    excluded_extensions = [
        '.pdf', '.doc', '.docx', '.odt', '.rtf', '.txt', '.pages',
        '.xls', '.xlsx', '.csv', '.ods', '.ppt', '.pptx', '.odp',
        '.zip', '.rar', '.7z'
    ]

    # ── Excluded navigation/legal text ───────────────────────────
    exclude_text_kw = [
        'privacy policy', 'terms of use', 'terms of service',
        'cookie policy', 'cookie notice', 'log in', 'sign in',
        'create account', 'contact us', 'about us',
        'report vulnerability', 'feedback'
    ]
    exclude_path_kw = [
        'privacy', 'terms', 'login', 'signin', 'signup',
        'account', 'contact', 'about', 'cookie', 'legal'
    ]

    # ── Empty input guard ────────────────────────────────────────
    if not raw_markdown:
        return {
            "success": False,
            "cleaned_text": "",
            "source_url": source_url,
            "source_domain": "",
            "event_urls": [],
            "event_urls_json": "[]",
            "urls_with_text": 0,
            "urls_without_text": 0,
            "reason": "No content provided",
            "original_length": 0,
            "cleaned_length": 0,
            "log": "No content provided"
        }

    original_length = len(raw_markdown)

    # ── Extract source domain ────────────────────────────────────
    try:
        source_domain = urlparse(source_url).netloc.replace('www.', '')
    except:
        source_domain = ""

    # ── Block social media sources ───────────────────────────────
    if any(ex in source_domain for ex in excluded_domains):
        return {
            "success": True,
            "cleaned_text": "",
            "source_url": source_url,
            "source_domain": source_domain,
            "event_urls": [],
            "event_urls_json": "[]",
            "urls_with_text": 0,
            "urls_without_text": 0,
            "reason": f"Source URL is social media ({source_domain})",
            "original_length": original_length,
            "cleaned_length": 0,
            "log": f"Skipped - social media source: {source_domain}"
        }

    # ════════════════════════════════════════════════════════════
    # STEP 1: Clean the Markdown
    # ════════════════════════════════════════════════════════════
    cleaned = _clean_markdown(raw_markdown, max_length)
    cleaned_length = len(cleaned)

    # ════════════════════════════════════════════════════════════
    # STEP 2: Extract candidate links from Markdown
    # ════════════════════════════════════════════════════════════
    candidate_links, stats = _extract_links_from_markdown(
        raw_markdown,
        source_url,
        source_domain,
        excluded_domains,
        excluded_extensions,
        exclude_text_kw,
        exclude_path_kw
    )

    # ── Build reason if no links found ───────────────────────────
    reason = None
    if not candidate_links:
        parts = []
        if stats['social'] > 0:
            parts.append(f"{stats['social']} social media links excluded")
        if stats['files'] > 0:
            parts.append(f"{stats['files']} file links excluded")
        if stats['no_label'] > 0:
            parts.append(f"{stats['no_label']} links had no extractable label")
        reason = ("No valid candidate URLs found. " + ", ".join(parts)) if parts else "No links found in content"

    return {
        "success": True,
        "cleaned_text": cleaned,
        "source_url": source_url,
        "source_domain": source_domain,
        "event_urls": candidate_links,
        "event_urls_json": json.dumps(candidate_links),
        "urls_with_text": len(candidate_links),
        "urls_without_text": stats['no_label'],
        "reason": reason,
        "original_length": original_length,
        "cleaned_length": cleaned_length,
        "log": (
            f"Input: Markdown | "
            f"Extracted {len(candidate_links)} candidate links | "
            f"no-label: {stats['no_label']} | "
            f"social excluded: {stats['social']} | "
            f"files excluded: {stats['files']} | "
            f"alt rescued: {stats['alt_rescued']} | "
            f"aria rescued: {stats['aria_rescued']} | "
            f"path rescued: {stats['path_rescued']}"
        )
    }


# ════════════════════════════════════════════════════════════════
# MARKDOWN CLEANER
# ════════════════════════════════════════════════════════════════

def _clean_markdown(markdown: str, max_length: int) -> str:
    """
    Clean Markdown content for LLM consumption:
    - Remove image tags (keep alt text if meaningful)
    - Remove HTML remnants
    - Remove excessive whitespace
    - Remove navigation/footer noise
    - Preserve headings, links, lists, bold
    - Truncate to max_length
    """
    text = markdown

    # ── Remove HTML tags that may still exist in Markdown ────────
    # Remove script/style blocks
    text = re.sub(r'<script[^>]*>.*?</script>', '', text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r'<style[^>]*>.*?</style>', '', text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r'<svg[^>]*>.*?</svg>', '', text, flags=re.DOTALL | re.IGNORECASE)

    # Remove remaining HTML tags (keep text content)
    text = re.sub(r'<[^>]{1,200}>', ' ', text)

    # ── Handle image tags in Markdown ────────────────────────────
    # ![meaningful alt](url) → keep alt text as plain text
    text = re.sub(
        r'!\[([^\]]{3,})\]\([^)]*\)',
        lambda m: m.group(1) if not _is_generic_alt(m.group(1)) else '',
        text
    )
    # ![] or ![](url) or generic alt → remove entirely
    text = re.sub(r'!\[[^\]]{0,2}\]\([^)]*\)', '', text)

    # ── Remove base64 encoded images ─────────────────────────────
    text = re.sub(r'!\[[^\]]*\]\(data:[^)]+\)', '', text)

    # ── Remove raw URLs that are just images ─────────────────────
    text = re.sub(r'https?://[^\s)]+\.(?:jpg|jpeg|png|gif|svg|webp|ico)[^\s)]*', '', text, flags=re.IGNORECASE)

    # ── Decode HTML entities ─────────────────────────────────────
    text = (text
            .replace('&amp;', '&')
            .replace('&nbsp;', ' ')
            .replace('&lt;', '<')
            .replace('&gt;', '>')
            .replace('&quot;', '"')
            .replace('&#39;', "'")
            .replace('&mdash;', '—')
            .replace('&ndash;', '–')
            .replace('&#8203;', '')
            .replace('\u200b', '')
            .replace('\u00a0', ' ')
            )

    # ── Remove noise patterns ────────────────────────────────────
    # Cookie banners
    text = re.sub(
        r'(we use cookies|cookie consent|accept cookies|cookie policy)[^\n]*\n?',
        '', text, flags=re.IGNORECASE
    )
    # "Skip to content" / accessibility links
    text = re.sub(r'\[skip to[^\]]*\]\([^)]*\)', '', text, flags=re.IGNORECASE)

    # ── Clean up Markdown formatting artifacts ────────────────────
    # Remove lines that are just dashes/underscores (horizontal rules) 
    text = re.sub(r'^[-_*]{3,}\s*$', '', text, flags=re.MULTILINE)

    # Remove excessive bold/italic markers with no content
    text = re.sub(r'\*{2,3}\s*\*{2,3}', '', text)

    # ── Whitespace cleanup ────────────────────────────────────────
    # Normalize line endings
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    # Remove trailing spaces on each line
    text = re.sub(r'[ \t]+$', '', text, flags=re.MULTILINE)
    # Remove lines with only whitespace
    text = re.sub(r'^\s+$', '', text, flags=re.MULTILINE)
    # Max 2 consecutive blank lines
    text = re.sub(r'\n{3,}', '\n\n', text)

    text = text.strip()

    # ── Truncate ─────────────────────────────────────────────────
    if len(text) > max_length:
        text = text[:max_length]
        # Don't cut mid-word
        last_space = text.rfind(' ')
        if last_space > max_length * 0.95:
            text = text[:last_space]
        text += '\n\n[... truncated ...]'

    return text


def _is_generic_alt(alt: str) -> bool:
    """Check if alt text is generic/meaningless."""
    generic = {
        'image', 'img', 'photo', 'picture', 'logo', 'icon',
        'banner', 'thumbnail', 'avatar', 'gallery image',
        'background', 'decoration', 'decorative', 'arrow',
        'check', 'checkmark', 'star', 'bullet', 'dot', 'line',
        'play', 'pause', 'close', 'menu', 'search', 'share'
    }
    normalized = alt.strip().lower()
    # Check exact match or starts with "gallery image N"
    if normalized in generic:
        return True
    if re.match(r'gallery image \d+', normalized):
        return True
    if re.match(r'(image|photo|picture|img)\s*\d+', normalized):
        return True
    return False


# ════════════════════════════════════════════════════════════════
# LINK EXTRACTOR FROM MARKDOWN
# ════════════════════════════════════════════════════════════════

def _extract_links_from_markdown(
    markdown, source_url, source_domain,
    excluded_domains, excluded_extensions,
    exclude_text_kw, exclude_path_kw
):
    """
    Extract candidate links from Markdown content.
    Markdown links format: [text](url)
    Uses 5-level fallback for label extraction.
    """
    stats = {
        'social': 0, 'files': 0, 'no_label': 0,
        'alt_rescued': 0, 'aria_rescued': 0, 'path_rescued': 0
    }

    # ── Match all Markdown links: [text](url) ────────────────────
    # Also catch bare URLs and HTML <a> tags that may remain
    md_links = re.findall(r'\[([^\]]*)\]\(([^)]+)\)', markdown)

    # Also catch any remaining HTML anchor tags
    html_links = re.findall(
        r'<a\s[^>]*?href=["\']([^"\']+)["\'][^>]*>(.*?)</a>',
        markdown, re.IGNORECASE | re.DOTALL
    )
    html_links = [(content, href) for href, content in html_links]

    # Combine: (label, url)
    all_links = md_links + html_links

    results = []
    seen_urls = set()

    for raw_label, raw_url in all_links:
        url = raw_url.strip()

        # Skip anchors, javascript, mailto, tel
        if not url or url.startswith(('#', 'javascript:', 'mailto:', 'tel:')):
            continue

        # Build absolute URL
        full_url = urljoin(source_url, url)
        if len(full_url) < 10:
            continue

        # Skip file downloads
        if any(full_url.lower().endswith(ext) for ext in excluded_extensions):
            stats['files'] += 1
            continue

        try:
            parsed = urlparse(full_url)
            link_domain = parsed.netloc.replace('www.', '')
            path = parsed.path
        except:
            continue

        # Deduplicate
        if full_url in seen_urls:
            continue
        seen_urls.add(full_url)

        # Skip social media
        if any(ex in link_domain for ex in excluded_domains):
            stats['social'] += 1
            continue

        # ── 5-Level Label Extraction ──────────────────────────────
        label_source = 'text'
        text = _clean_label(raw_label)

        # Level 2: Check for nested image alt in label
        # e.g. label was "![Post by Shane](img.jpg)" → extract alt
        if not text:
            alt_m = re.search(r'!\[([^\]]{3,})\]', raw_label)
            if alt_m and not _is_generic_alt(alt_m.group(1)):
                text = alt_m.group(1).strip()
                label_source = 'alt'
                stats['alt_rescued'] += 1

        # Level 3: aria-label from any remaining HTML in label
        if not text:
            aria_m = re.search(r'\baria-label=["\']([^"\']+)["\']', raw_label, re.IGNORECASE)
            if aria_m:
                text = aria_m.group(1).strip()
                label_source = 'aria'
                stats['aria_rescued'] += 1

        # Level 4: title attribute from any remaining HTML
        if not text:
            title_m = re.search(r'\btitle=["\']([^"\']+)["\']', raw_label, re.IGNORECASE)
            if title_m:
                text = title_m.group(1).strip()
                label_source = 'title'
                stats['alt_rescued'] += 1

        # Level 5: Smart URL path slug
        if not text:
            text = _label_from_url(full_url, path, link_domain)
            if text:
                label_source = 'path'
                stats['path_rescued'] += 1
            else:
                stats['no_label'] += 1
                continue

        # ── Filter noise ─────────────────────────────────────────
        lower_text = text.lower()
        lower_url = full_url.lower()

        # Skip legal/nav links by text
        if any(kw in lower_text for kw in exclude_text_kw):
            continue

        # Skip legal/nav links by path
        path_segments = [p.lower() for p in path.split('/') if p]
        if path_segments and any(kw in path_segments[0] for kw in exclude_path_kw):
            continue

        # ── Candidate scoring ─────────────────────────────────────
        if not _is_candidate(text, full_url, path, link_domain, source_domain):
            continue

        results.append({
            "text": text[:120],
            "url": full_url
        })

    return results, stats


def _clean_label(raw_label: str) -> str:
    """Clean a Markdown link label to plain text."""
    # Remove nested image tags
    text = re.sub(r'!\[[^\]]*\]\([^)]*\)', '', raw_label)
    # Remove remaining HTML tags
    text = re.sub(r'<[^>]+>', '', text)
    # Remove Markdown bold/italic
    text = re.sub(r'\*{1,3}([^*]+)\*{1,3}', r'\1', text)
    text = re.sub(r'_{1,2}([^_]+)_{1,2}', r'\1', text)
    # Decode entities
    text = (text
            .replace('&amp;', '&')
            .replace('&nbsp;', ' ')
            .replace('&lt;', '<')
            .replace('&gt;', '>')
            .replace('&quot;', '"')
            .replace('&#39;', "'")
            )
    # Normalize whitespace
    text = re.sub(r'\s+', ' ', text).strip()
    return text


def _label_from_url(full_url: str, path: str, domain: str) -> str:
    """
    Generate a meaningful label from a URL path.
    Filters out generic path segments.
    """
    generic_segments = {
        'e', 'u', 'en', 'www', 'go', 'r', 'l', 'p', 's',
        'checkout', 'order', 'tickets', 'ticket',
        'register', 'registration', 'event', 'events',
        'buy', 'shop', 'get', 'view', 'page', 'index',
        'home', 'main', 'default', 'click', 'track',
        'redirect', 'out', 'ref', 'goto'
    }

    path_parts = [p for p in path.split('/') if p]

    # Filter out generic segments and very short ones
    meaningful = [
        p for p in path_parts
        if p.lower() not in generic_segments
        and len(p) > 3
        and not re.match(r'^[0-9a-f\-]{8,}$', p)  # skip UUIDs/hashes
        and not re.match(r'^\d+$', p)              # skip pure numbers
    ]

    if meaningful:
        # Use the longest/most descriptive segment
        best = max(meaningful, key=len)
        label = best.replace('-', ' ').replace('_', ' ').title()
        # Clean up excessive capitalization
        label = re.sub(r'\s+', ' ', label).strip()
        return label[:100]

    # Fallback: use domain as context
    if path_parts:
        last = path_parts[-1]
        if len(last) > 3:
            return last.replace('-', ' ').replace('_', ' ').title()[:100]

    return ''


def _is_candidate(text: str, full_url: str, path: str,
                  link_domain: str, source_domain: str) -> bool:
    """
    Decide if a link is a candidate event URL.
    Returns True if it looks like an event, ticket, or registration link.
    """
    lower_text = text.lower()
    lower_url = full_url.lower()
    path_segments = [p.lower() for p in path.split('/') if p]
    is_external = source_domain not in link_domain if source_domain else True

    # ── Strong positive signals ───────────────────────────────────
    ticket_kw = [
        'ticket', 'register', 'rsvp', 'book', 'sign up',
        'get tickets', 'buy ticket', 'apply', 'join now',
        'attend', 'enroll', 'reserve', 'purchase'
    ]
    if any(kw in lower_text for kw in ticket_kw):
        return True

    url_kw = [
        '/ticket', '/register', '/rsvp', '/checkout',
        '/event', '/events', '/conference', '/summit',
        '/meetup', '/hackathon', '/workshop'
    ]
    if any(kw in lower_url for kw in url_kw):
        return True

    # ── External links (aggregator sites, ticket platforms) ──────
    ticket_platforms = [
        'eventbrite', 'accelevents', 'lu.ma', 'luma',
        'hopin', 'bizzabo', 'cvent', 'ticketmaster',
        'meetup.com', 'ti.to', 'tito', 'splash',
        'airmeet', 'hubilo', 'whova', 'univid'
    ]
    if any(platform in link_domain for platform in ticket_platforms):
        return True

    if is_external:
        return True

    # ── Internal links with meaningful paths ─────────────────────
    skip_segments = {
        'about', 'contact', 'terms', 'privacy', 'login',
        'signup', 'account', 'blog', 'category', 'tag',
        'author', 'cookie', 'legal', 'press', 'careers',
        'jobs', 'help', 'support', 'faq', 'docs'
    }
    if path_segments:
        first_seg = path_segments[0]
        if first_seg not in skip_segments:
            if len(text) > 3 or any(c.isdigit() for c in path):
                return True

    return False
