#!/usr/bin/env python3
"""Collect a Fandom page via the MediaWiki API and save it as Markdown/HTML/wikitext/JSON."""

import argparse
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser

USER_AGENT = "FandomCollect/1.0 (https://github.com/Roflsockie/Workspace)"
TIMEOUT = 30
RETRIES = 2
DEFAULT_SECTION_LIMIT = 3000
DEFAULT_TOTAL_LIMIT = 20000
TRUNCATION_MARKER = "\n[…truncated; full text in .html/.wikitext]"

MAPPED_SECTIONS = {
    "appearance": {"appearance", "внешность", "внешний вид"},
    "personality": {"personality", "личность", "характер"},
    "abilities": {"abilities", "ability", "способности", "силы", "навыки", "powers", "skills"},
    "history": {"history", "история", "биография", "biography"},
    "relationships": {"relationships", "отношения", "relations"},
    "trivia": {"trivia", "прочее", "facts", "misc", "miscellaneous", "дополнительно"},
}

SKIP_HEADINGS = {
    "references", "reference", "примечания", "примечание", "сноски",
    "ссылки", "external links", "внешние ссылки", "gallery", "галерея",
    "navigation", "навигация", "contents", "содержание", "see also",
    "см. также", "categories", "категории",
}


def fail(message):
    print("Error: " + str(message), file=sys.stderr)
    sys.exit(1)


def fetch_json(url):
    last_error = None
    for attempt in range(RETRIES + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                raw = resp.read()
            return json.loads(raw.decode("utf-8"))
        except (urllib.error.URLError, urllib.error.HTTPError,
                TimeoutError, json.JSONDecodeError, OSError) as exc:
            last_error = exc
            if attempt < RETRIES:
                time.sleep(1)
    raise RuntimeError("failed to fetch %s: %s" % (url, last_error))


def strip_tags(text):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", text)).split())


def clean_text(text):
    text = re.sub(r"\[edit\]", "", text, flags=re.I)
    text = re.sub(r"\[\]", "", text)
    text = re.sub(r"\[\d+\]", "", text)
    text = re.sub(r"\[note[^\]]*\]", "", text, flags=re.I)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def safe_title(title):
    unsafe = set('/\\:*?"<>|')
    out = []
    for ch in title:
        if ch in unsafe or ord(ch) < 32:
            out.append("_")
        else:
            out.append(ch)
    s = "".join(out).strip().strip(" .")
    if len(s) > 120:
        s = s[:120].rstrip(" _.")
    if not s:
        s = "untitled"
    return s


def normalize_heading(text):
    return re.sub(r"\s+", " ", text).strip().lower().strip(" .:!?").lower()


def extract_infobox(html_text):
    labels = re.findall(
        r'class="[^\"]*pi-data-label[^\"]*"[^>]*>(.*?)</[^>]+>',
        html_text, re.S)
    values = re.findall(
        r'class="[^\"]*pi-data-value[^\"]*"[^>]*>(.*?)</[^>]+>',
        html_text, re.S)
    fields = []
    for label, value in zip(labels, values):
        l = strip_tags(label)
        v = strip_tags(value)
        if l or v:
            fields.append((l, v))
    return fields


class MarkdownConverter(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.items = []
        self.inline = []
        self.skip_depth = 0
        self.list_stack = []
        self.li_index = []
        self.in_table = False
        self.row = []
        self.cell = []
        self.in_cell = False
        self.heading_level = 0

    def _inline_text(self):
        return " ".join("".join(self.inline).split())

    def _flush_inline(self):
        text = self._inline_text()
        self.inline = []
        return text

    def _add_block(self, text):
        text = clean_text(text)
        if text:
            self.items.append({"type": "block", "text": text})

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        cls = d.get("class", "") or ""
        aid = d.get("id", "") or ""
        if self.skip_depth > 0:
            self.skip_depth += 1
            return
        should_skip = False
        if tag in ("script", "style", "noscript", "nav", "footer"):
            should_skip = True
        elif "portable-infobox" in cls:
            should_skip = True
        elif "toc" in cls or aid == "toc":
            should_skip = True
        elif "mw-editsection" in cls:
            should_skip = True
        elif any(k in cls for k in ("navigation", "navbox", "catlinks",
                                    "printfooter", "reference", "references",
                                    "gallery")):
            should_skip = True
        if should_skip:
            self.skip_depth = 1
            return
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            t = self._flush_inline()
            if t:
                self._add_block(t)
            self.heading_level = int(tag[1])
        elif tag == "p":
            t = self._flush_inline()
            if t:
                self._add_block(t)
        elif tag in ("ul", "ol"):
            t = self._flush_inline()
            if t:
                self._add_block(t)
            self.list_stack.append(tag)
            self.li_index.append(0)
        elif tag == "li":
            t = self._flush_inline()
            if t:
                self._add_block(t)
        elif tag == "table":
            t = self._flush_inline()
            if t:
                self._add_block(t)
            self.in_table = True
        elif tag == "tr":
            self.row = []
        elif tag in ("td", "th"):
            self.in_cell = True
            self.cell = []
        elif tag == "br":
            self.inline.append("\n")
        elif tag == "hr":
            t = self._flush_inline()
            if t:
                self._add_block(t)
            self._add_block("---")

    def handle_startendtag(self, tag, attrs):
        if self.skip_depth > 0:
            return
        if tag == "br":
            if self.in_cell:
                self.cell.append("\n")
            else:
                self.inline.append("\n")

    def handle_endtag(self, tag):
        if self.skip_depth > 0:
            self.skip_depth -= 1
            return
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            t = self._flush_inline()
            text = clean_text(t)
            if text:
                self.items.append({"type": "heading", "level": self.heading_level or 1, "text": text})
            self.heading_level = 0
        elif tag == "p":
            t = self._flush_inline()
            if t:
                self._add_block(t)
        elif tag == "li":
            t = self._flush_inline()
            if t:
                depth = len(self.list_stack)
                indent = "  " * (depth - 1) if depth > 1 else ""
                marker = "-"
                if self.list_stack and self.list_stack[-1] == "ol":
                    self.li_index[-1] += 1
                    marker = "%d." % self.li_index[-1]
                self._add_block("%s%s %s" % (indent, marker, t))
        elif tag in ("ul", "ol"):
            if self.list_stack:
                self.list_stack.pop()
            if self.li_index:
                self.li_index.pop()
        elif tag in ("td", "th"):
            self.in_cell = False
            cell_text = " ".join("".join(self.cell).split())
            self.row.append(cell_text)
            self.cell = []
        elif tag == "tr":
            if self.in_table and self.row:
                self._add_block(" | ".join(self.row))
            self.row = []
        elif tag == "table":
            self.in_table = False

    def handle_data(self, data):
        if self.skip_depth > 0:
            return
        if self.in_cell:
            self.cell.append(data)
        else:
            self.inline.append(data)

    def get_items(self, html_text):
        self.feed(html_text)
        t = self._flush_inline()
        if t:
            self._add_block(t)
        return self.items


def truncate(text, limit):
    if len(text) <= limit:
        return text
    return text[:limit].rstrip() + TRUNCATION_MARKER


def build_markdown(items, infobox_fields, displaytitle, page_url, timestamp,
                   section_limit, total_limit):
    lead = []
    sections = []
    current = None
    any_mapped = False

    for item in items:
        if item["type"] == "heading":
            norm = normalize_heading(item["text"])
            if norm in SKIP_HEADINGS or not norm:
                if current is not None and not current["skip"]:
                    sections.append(current)
                current = {"skip": True, "heading": item, "blocks": []}
                continue
            canon = None
            for key, aliases in MAPPED_SECTIONS.items():
                if norm in aliases:
                    canon = key
                    break
            if canon is not None:
                any_mapped = True
                if current is not None and not current["skip"]:
                    sections.append(current)
                current = {"skip": False, "mapped": True, "canon": canon,
                           "heading": item, "blocks": []}
            else:
                if current is not None and not current["skip"] and current.get("mapped"):
                    current["blocks"].append(
                        "#" * item["level"] + " " + item["text"])
                    continue
                if current is not None and not current["skip"]:
                    sections.append(current)
                current = {"skip": False, "mapped": False, "canon": None,
                           "heading": item, "blocks": []}
        else:
            if current is None:
                lead.append(item["text"])
            elif current["skip"]:
                pass
            else:
                current["blocks"].append(item["text"])

    if current is not None and not current["skip"]:
        sections.append(current)

    chunks = []
    if lead:
        chunks.append(truncate("\n\n".join(lead), section_limit))

    selected = []
    if any_mapped:
        for s in sections:
            if s.get("mapped"):
                selected.append(s)
    else:
        for s in sections:
            if not s["skip"]:
                selected.append(s)

    for s in selected:
        heading_line = ""
        if s.get("heading"):
            heading_line = "#" * s["heading"]["level"] + " " + s["heading"]["text"]
        body = "\n\n".join(s["blocks"])
        if heading_line and body:
            section_text = heading_line + "\n\n" + body
        elif heading_line:
            section_text = heading_line
        else:
            section_text = body
        chunks.append(truncate(section_text.strip(), section_limit))

    body_part = "\n\n".join(c for c in chunks if c.strip())

    parts = []
    parts.append("# " + strip_tags(displaytitle))
    parts.append("")
    parts.append("Source page: " + page_url)
    parts.append("Fetched: " + timestamp)
    parts.append("")
    if infobox_fields:
        parts.append("## Infobox")
        parts.append("")
        for label, value in infobox_fields:
            if label:
                parts.append("- **%s**: %s" % (label, value))
            else:
                parts.append("- %s" % value)
        parts.append("")
    if body_part:
        parts.append(body_part)
        parts.append("")
    parts.append("---")
    parts.append("Source: " + page_url)
    parts.append("")

    md_text = "\n".join(parts)
    md_text = re.sub(r"\n{3,}", "\n\n", md_text).strip() + "\n"
    if len(md_text) > total_limit:
        md_text = md_text[:total_limit].rstrip() + TRUNCATION_MARKER + "\n"
    return md_text


def extract_field(parsed, key):
    value = parsed.get(key)
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        inner = value.get("*")
        if isinstance(inner, str):
            return inner
    return ""


def run(args):
    wiki = args.wiki.rstrip("/")
    api_url = wiki + "/api.php"

    search_params = {
        "action": "query",
        "list": "search",
        "srsearch": args.title,
        "srlimit": "1",
        "format": "json",
        "formatversion": "2",
    }
    search_url = api_url + "?" + urllib.parse.urlencode(search_params)
    search_data = fetch_json(search_url)

    resolved = args.title
    try:
        hits = search_data["query"]["search"]
        if hits:
            resolved = hits[0]["title"]
    except (KeyError, TypeError):
        pass

    parse_params = {
        "action": "parse",
        "page": resolved,
        "redirects": "1",
        "prop": "wikitext|text|displaytitle",
        "format": "json",
        "formatversion": "2",
    }
    parse_url = api_url + "?" + urllib.parse.urlencode(parse_params)
    parse_data = fetch_json(parse_url)

    if "error" in parse_data:
        err = parse_data["error"]
        raise RuntimeError(err.get("info", "API error"))
    parsed = parse_data.get("parse")
    if not parsed:
        raise RuntimeError("no parse data in API response")

    resolved_title = parsed.get("title") or resolved
    displaytitle = parsed.get("displaytitle") or resolved_title

    wikitext = extract_field(parsed, "wikitext")
    rendered_html = extract_field(parsed, "text")

    infobox_fields = extract_infobox(rendered_html)

    converter = MarkdownConverter()
    items = converter.get_items(rendered_html)

    page_url = wiki + "/wiki/" + urllib.parse.quote(resolved_title, safe="")

    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    md_text = build_markdown(
        items, infobox_fields, displaytitle, page_url, timestamp,
        args.section_limit, args.total_limit)

    out_dir = args.out_dir
    os.makedirs(out_dir, exist_ok=True)
    base_name = safe_title(resolved_title)
    base_path = os.path.join(out_dir, base_name)

    with open(base_path + ".md", "w", encoding="utf-8") as f:
        f.write(md_text)
    with open(base_path + ".html", "w", encoding="utf-8") as f:
        f.write(rendered_html)
    with open(base_path + ".wikitext", "w", encoding="utf-8") as f:
        f.write(wikitext)
    with open(base_path + ".json", "w", encoding="utf-8") as f:
        json.dump(parse_data, f, ensure_ascii=False, indent=2)
        f.write("\n")

    print(os.path.abspath(out_dir))
    print(os.path.abspath(base_path + ".md"))


def main():
    parser = argparse.ArgumentParser(
        description="Collect a Fandom page via the MediaWiki API.")
    parser.add_argument("--wiki", required=True,
                        help="Base wiki URL, e.g. https://kobayashi-san.fandom.com/ru")
    parser.add_argument("--title", required=True,
                        help="Character/page title")
    parser.add_argument("--out-dir", default="fandom-collect-output",
                        help="Output directory (default: fandom-collect-output)")
    parser.add_argument("--section-limit", type=int, default=DEFAULT_SECTION_LIMIT,
                        help="Per-section character limit (default: %d)" % DEFAULT_SECTION_LIMIT)
    parser.add_argument("--total-limit", type=int, default=DEFAULT_TOTAL_LIMIT,
                        help="Total Markdown character limit (default: %d)" % DEFAULT_TOTAL_LIMIT)
    args = parser.parse_args()
    try:
        run(args)
    except Exception as exc:
        fail(exc)


if __name__ == "__main__":
    main()
