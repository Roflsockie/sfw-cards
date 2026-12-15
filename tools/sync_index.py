#!/usr/bin/env python3
"""Refresh name and avatar in index.html from the card files.

Usage:
    python3 tools/sync_index.py            # rewrite index.html
    python3 tools/sync_index.py --check    # report differences, write nothing

Only the `name` and `avatar` values inside each SFW_CARDS entry are touched;
the rest of index.html is copied byte for byte. The values are taken from the
card file matched by `file`: data.name and data.avatar. nameEn, category,
tags, description and other entries are never changed. Running it twice in a
row changes nothing.
"""
import argparse
import glob
import json
import os
import re
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARDS_DIR = os.path.join(ROOT, "cards")
INDEX_PATH = os.path.join(ROOT, "index.html")
FIELDS = ("name", "avatar")


def derived(card_path):
    with open(card_path, encoding="utf-8") as handle:
        data = json.load(handle)["data"]
    return {"name": data.get("name", ""), "avatar": data.get("avatar", "")}


def escape(value):
    return value.replace("\\", "\\\\").replace('"', '\\"')


def block_pattern():
    return re.compile(r"(\n  \{\n)(.*?)(\n  \}\s*,?)", re.S)


def process_block(body, cards):
    match = re.search(r'file:\s*"([^"]+)"', body)
    if not match:
        return body
    filename = match.group(1)
    values = cards.get(filename)
    if values is None:
        return body
    for field in FIELDS:
        value = values[field]
        if not value:
            continue
        pattern = re.compile(r"(?m)^([ \t]*" + field + r':\s*")[^"\n]*(",)')
        body = pattern.sub(lambda m: m.group(1) + escape(value) + m.group(2), body, count=1)
    return body


def main():
    parser = argparse.ArgumentParser(description="Sync index.html card lines from cards/*.json.")
    parser.add_argument("--check", action="store_true", help="report differences only")
    args = parser.parse_args()

    with open(INDEX_PATH, encoding="utf-8") as handle:
        text = handle.read()

    cards = {}
    for path in sorted(glob.glob(os.path.join(CARDS_DIR, "*.json"))):
        filename = os.path.basename(path)
        try:
            cards[filename] = derived(path)
        except Exception as exc:
            print(f"ERROR: {filename}: {exc}")
            return 1

    start = text.find("const SFW_CARDS = [")
    end = text.find("];", start)
    if start == -1 or end == -1:
        print("ERROR: SFW_CARDS array not found in index.html")
        return 1
    segment = text[start:end]

    differences = []
    for match in block_pattern().finditer(segment):
        body = match.group(2)
        file_match = re.search(r'file:\s*"([^"]+)"', body)
        if not file_match:
            continue
        filename = file_match.group(1)
        values = cards.get(filename)
        if values is None:
            continue
        for field in FIELDS:
            current = re.search(r'(?m)^[ \t]*' + field + r':\s*"([^"]*)"', body)
            old = current.group(1) if current else ""
            new = values[field]
            if new and old != new:
                differences.append((filename, field, old, new))

    if args.check:
        for filename, field, old, new in differences:
            print(f"{filename}: {field}")
            print(f"  - {old[:100]}")
            print(f"  + {new[:100]}")
        print(f"\n{len(differences)} difference(s)")
        return 1 if differences else 0

    new_segment = block_pattern().sub(lambda m: m.group(1) + process_block(m.group(2), cards) + m.group(3), segment)
    new_text = text[:start] + new_segment + text[end:]
    if new_text == text:
        print("index.html already in sync")
        return 0

    fd, tmp = tempfile.mkstemp(prefix=".sync-index-", suffix=".html", dir=ROOT)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
            handle.write(new_text)
        os.replace(tmp, INDEX_PATH)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    print(f"index.html updated: {len(differences)} line(s) changed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
