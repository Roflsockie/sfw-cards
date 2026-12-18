#!/usr/bin/env python3
"""Build a compact fact-coverage report for one SFW card from a fandomscrap JSON file."""

import argparse
import json
import os
import re
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

try:
    import fandomscrap as fs
except Exception as exc:  # pragma: no cover - import failure is fatal
    print("Error: cannot import fandomscrap.py: %s" % exc, file=sys.stderr)
    sys.exit(1)


def fail(message):
    print("Error: " + str(message), file=sys.stderr)
    sys.exit(1)


def load_json(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def clean(text):
    if not isinstance(text, str):
        return ""
    value = fs.clean_text(fs.strip_tags(text))
    value = re.sub(r"\[\s*\d+\s*\]", "", value)
    return " ".join(value.split())


def norm(text):
    return " ".join(str(text).split()).strip().lower()


def excerpt(text, limit=160):
    text = " ".join(str(text).split())
    if len(text) <= limit:
        return text
    if limit <= 1:
        return text[:limit]
    return text[:limit - 1].rstrip() + "\u2026"


def cell(text):
    return excerpt(text, 90).replace("|", "\\|")


def find_url(obj, seen=None):
    if seen is None:
        seen = set()
    if id(obj) in seen:
        return None
    seen.add(id(obj))
    if isinstance(obj, dict):
        for key, value in obj.items():
            if isinstance(value, str) and value.startswith(("http://", "https://")):
                low = key.lower()
                if low in ("url", "source_url", "page_url", "source") or "url" in low:
                    return value
        for value in obj.values():
            found = find_url(value, seen)
            if found:
                return found
    elif isinstance(obj, list):
        for value in obj:
            found = find_url(value, seen)
            if found:
                return found
    return None


def parse_source(data):
    if isinstance(data, dict) and isinstance(data.get("parse"), dict):
        parsed = data["parse"]
    elif isinstance(data, dict):
        parsed = data
    else:
        parsed = {}

    title = clean(parsed.get("title") or parsed.get("displaytitle") or "")
    display_title = clean(parsed.get("displaytitle") or parsed.get("title") or "")
    html_text = parsed.get("text") if isinstance(parsed.get("text"), str) else ""
    url = find_url(data)
    return {
        "title": title or display_title,
        "display_title": display_title or title,
        "html": html_text,
        "url": url,
    }


def extract_infobox(html_text):
    labels = re.findall(
        r'class="[^"]*pi-data-label[^"]*"[^>]*>(.*?)</[^>]+>',
        html_text, re.S)
    values = re.findall(
        r'class="[^"]*pi-data-value[^"]*"[^>]*>(.*?)</div>',
        html_text, re.S)
    result = []
    for label_html, value_html in zip(labels, values):
        label = clean(label_html)
        value = clean(value_html)
        if label or value:
            result.append((label, value))
    return result


def extract_sections(html_text):
    converter = fs.MarkdownConverter()
    items = converter.get_items(html_text)
    sections = []
    current = None
    lead = []
    for item in items:
        if item.get("type") == "heading":
            if current is not None:
                sections.append(current)
            current = {
                "heading": clean(item.get("text", "")),
                "level": int(item.get("level") or 1),
                "blocks": [],
            }
        else:
            text = clean(item.get("text", ""))
            if not text:
                continue
            if current is None:
                lead.append(text)
            else:
                current["blocks"].append(text)
    if current is not None:
        sections.append(current)
    sections = [section for section in sections if section["heading"]]
    return lead, sections


def find_infobox_key(infobox, names, contains=False):
    wanted = {norm(name) for name in names}
    for label, value in infobox:
        if norm(label) in wanted:
            return label, value
    if contains:
        for label, value in infobox:
            low = norm(label)
            if any(name in low for name in wanted):
                return label, value
    return None, None


def find_section(sections, names, contains=False):
    wanted = {norm(name) for name in names}
    for section in sections:
        if norm(section["heading"]) in wanted:
            return section
    if contains:
        for section in sections:
            low = norm(section["heading"])
            if any(name in low for name in wanted):
                return section
    return None


def section_text(section):
    if not section:
        return ""
    if section["blocks"]:
        return section["blocks"][0]
    return section["heading"]


def find_user_section(sections, card_value):
    value_norm = norm(card_value)
    if value_norm:
        for section in sections:
            if value_norm in norm(section["heading"]):
                return section
    section = find_section(sections, {"отношения", "relationships", "relations"}, contains=True)
    if section is not None and section["blocks"]:
        return section
    return section


def card_field_value(data, path):
    current = data
    for part in path.split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return ""
    if isinstance(current, list):
        return current
    if isinstance(current, dict):
        return current
    return "" if current is None else str(current)


def card_excerpt(value):
    if isinstance(value, list):
        if not value:
            return ""
        first = value[0] if isinstance(value[0], str) else str(value[0])
        if len(value) == 1:
            return excerpt(first)
        return excerpt("%d items: %s" % (len(value), first))
    if isinstance(value, dict):
        if not value:
            return ""
        if all(isinstance(v, str) for v in value.values()):
            names = ", ".join(str(v) for v in value.values() if str(v).strip())
            if names:
                return excerpt("%d entries: %s" % (len(value), names))
        return excerpt(json.dumps(value, ensure_ascii=False))
    return excerpt(value)


SCALAR_FIELDS = {
    "profile.name",
    "profile.age",
    "profile.gender",
    "userOverride.name",
}


def main():
    parser = argparse.ArgumentParser(
        description="Build a compact fact-coverage report for one SFW card.")
    parser.add_argument("--source-json", required=True,
                        help="fandomscrap .json output")
    parser.add_argument("--card", required=True,
                        help="cards/<Name>_Profile.json")
    parser.add_argument("--out", default=None,
                        help="report .md path")
    args = parser.parse_args()

    try:
        source_data = load_json(args.source_json)
    except Exception as exc:
        fail("cannot read source JSON: %s" % exc)
    try:
        card = load_json(args.card)
    except Exception as exc:
        fail("cannot read card JSON: %s" % exc)

    if not isinstance(card, dict) or not isinstance(card.get("data"), dict):
        fail("card JSON must contain a data object")
    data = card["data"]

    source = parse_source(source_data)
    html_text = source["html"]
    infobox = extract_infobox(html_text)
    lead, sections = extract_sections(html_text)

    mapped_headings = set()
    mapped_infobox = set()

    rows = []

    def add_row(field, card_value, location, source_value, mark_headings=None, mark_infobox=None,
                compare_value=None):
        if mark_headings:
            mapped_headings.update(mark_headings)
        if mark_infobox:
            mapped_infobox.add(mark_infobox)
        exact = False
        if location is not None and field in SCALAR_FIELDS:
            exact_source = source_value if compare_value is None else compare_value
            exact = norm(card_value) == norm(exact_source) and norm(card_value) != ""
        if location is None:
            status = "MISSING IN SOURCE"
        elif field in SCALAR_FIELDS:
            status = "EXACT MATCH" if exact else "SOURCE PRESENT"
        else:
            status = "NEEDS REVIEW"
        rows.append({
            "field": field,
            "status": status,
            "location": location if location is not None else "",
            "source_excerpt": cell(source_value) if location is not None else "",
            "card_excerpt": cell(card_value),
        })

    # profile.name
    add_row("profile.name", card_field_value(data, "profile.name"),
            "page title", source["title"])

    # profile.age
    age_label, age_value = find_infobox_key(infobox, {"возраст", "age"}, contains=True)
    if age_label is not None:
        mapped_infobox.add(age_label)
    add_row("profile.age", card_field_value(data, "profile.age"),
            ("infobox: " + age_label) if age_label is not None else None,
            age_value if age_label is not None else "",
            mark_infobox=age_label)

    # profile.gender
    gender_label, gender_value = find_infobox_key(infobox, {"пол", "gender"}, contains=True)
    if gender_label is not None:
        mapped_infobox.add(gender_label)
    add_row("profile.gender", card_field_value(data, "profile.gender"),
            ("infobox: " + gender_label) if gender_label is not None else None,
            gender_value if gender_label is not None else "",
            mark_infobox=gender_label)

    # profile.appearance
    appearance_section = find_section(sections, {"внешность", "appearance", "внешний вид"}, contains=True)
    if appearance_section is not None:
        mapped_headings.add(appearance_section["heading"])
    add_row("profile.appearance", card_field_value(data, "profile.appearance"),
            ("section: " + appearance_section["heading"]) if appearance_section is not None else None,
            section_text(appearance_section) if appearance_section is not None else "",
            mark_headings={appearance_section["heading"]} if appearance_section is not None else None)

    # profile.personality
    personality_section = find_section(sections, {"личность", "характер", "personality"}, contains=True)
    if personality_section is not None:
        mapped_headings.add(personality_section["heading"])
    add_row("profile.personality", card_field_value(data, "profile.personality"),
            ("section: " + personality_section["heading"]) if personality_section is not None else None,
            section_text(personality_section) if personality_section is not None else "",
            mark_headings={personality_section["heading"]} if personality_section is not None else None)

    # profile.background
    background_section = find_section(sections, {"история", "биография", "history", "biography"}, contains=True)
    if background_section is not None:
        mapped_headings.add(background_section["heading"])
    add_row("profile.background", card_field_value(data, "profile.background"),
            ("section: " + background_section["heading"]) if background_section is not None else None,
            section_text(background_section) if background_section is not None else "",
            mark_headings={background_section["heading"]} if background_section is not None else None)

    # profile.scenario
    add_row("profile.scenario", card_field_value(data, "profile.scenario"), None, "")

    # profile.systemNote
    add_row("profile.systemNote", card_field_value(data, "profile.systemNote"), None, "")

    # description
    description_location = "lead (before sections)" if lead else None
    description_source = lead[0] if lead else ""
    if sections:
        mapped_headings.update(section["heading"] for section in sections)
    add_row("description", card_field_value(data, "description"),
            description_location, description_source,
            mark_headings={section["heading"] for section in sections} if sections else None)

    # systemPrompt
    first_section = sections[0] if sections else None
    system_source = section_text(first_section) if first_section is not None else ""
    add_row("systemPrompt", card_field_value(data, "systemPrompt"),
            "multiple sections" if sections else None, system_source,
            mark_headings={section["heading"] for section in sections} if sections else None)

    # firstMessage
    add_row("firstMessage", card_field_value(data, "firstMessage"),
            "multiple sections" if sections else None, system_source,
            mark_headings={section["heading"] for section in sections} if sections else None)

    # userOverride.name
    user_section = find_user_section(sections, card_field_value(data, "userOverride.name"))
    if user_section is not None:
        mapped_headings.add(user_section["heading"])
    add_row("userOverride.name", card_field_value(data, "userOverride.name"),
            ("section: " + user_section["heading"]) if user_section is not None else None,
            section_text(user_section) if user_section is not None else "",
            mark_headings={user_section["heading"]} if user_section is not None else None,
            compare_value=user_section["heading"] if user_section is not None else None)

    # userOverride.description
    add_row("userOverride.description", card_field_value(data, "userOverride.description"),
            ("section: " + user_section["heading"]) if user_section is not None else None,
            section_text(user_section) if user_section is not None else "",
            mark_headings={user_section["heading"]} if user_section is not None else None)

    # lorebook
    add_row("lorebook", card_field_value(data, "lorebook"),
            "multiple sections" if sections else None, system_source,
            mark_headings={section["heading"] for section in sections} if sections else None)

    # systemNoteDesc
    add_row("systemNoteDesc", card_field_value(data, "systemNoteDesc"), None, "")

    # tags
    add_row("tags", card_field_value(data, "tags"), None, "")

    # Build report.
    lines = []
    lines.append("# Fact coverage report")
    lines.append("")
    lines.append("Page title: %s" % source["display_title"])
    if source["url"]:
        lines.append("Source URL: %s" % source["url"])
    else:
        lines.append("Source URL: not available in source JSON")
    lines.append("")

    lines.append("## Infobox fields")
    lines.append("")
    if infobox:
        for label, value in infobox:
            lines.append("- **%s**: %s" % (label, value))
    else:
        lines.append("- (none)")
    lines.append("")

    lines.append("## Section headings")
    lines.append("")
    if sections:
        for section in sections:
            char_count = sum(len(block) for block in section["blocks"])
            lines.append("- %s%s (%d chars)" % (
                "#" * section["level"] + " " if False else "",
                section["heading"],
                char_count,
            ))
    else:
        lines.append("- (none)")
    lines.append("")

    lines.append("## Card field coverage")
    lines.append("")
    lines.append("| field | status | source location | source excerpt | card value excerpt |")
    lines.append("|---|---|---|---|---|")
    for row in rows:
        lines.append("| %s | %s | %s | %s | %s |" % (
            row["field"],
            row["status"],
            row["location"] or "-",
            row["source_excerpt"] or "-",
            row["card_excerpt"] or "-",
        ))
    lines.append("")

    no_source_fields = [row["field"] for row in rows if row["location"] == ""]
    lines.append("## Card fields with no source section")
    lines.append("")
    if no_source_fields:
        for field in no_source_fields:
            lines.append("- %s" % field)
    else:
        lines.append("- (none)")
    lines.append("")

    unrepresented_infobox = [label for label, _value in infobox if label not in mapped_infobox]
    unrepresented_sections = [section["heading"] for section in sections
                             if section["heading"] not in mapped_headings]
    lines.append("## Source facts not represented in the card")
    lines.append("")
    found_any = False
    for label in unrepresented_infobox:
        lines.append("- infobox: %s" % label)
        found_any = True
    for heading in unrepresented_sections:
        lines.append("- section: %s" % heading)
        found_any = True
    if not found_any:
        lines.append("- (none found by deterministic mapping)")
    lines.append("")

    lines.append("## Review note")
    lines.append("")
    lines.append("Prose fields need Buffy review; this script does not judge prose quality or exact wording.")
    lines.append("No quality verdict is provided.")
    lines.append("")

    report = "\n".join(lines)

    if args.out:
        out_dir = os.path.dirname(os.path.abspath(args.out))
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(report)
        print("Wrote %s (%d bytes)" % (os.path.abspath(args.out), len(report.encode("utf-8"))))
    else:
        sys.stdout.write(report)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        fail(exc)
