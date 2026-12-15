#!/usr/bin/env python3
"""Checker for SFW character cards. Exit 0 if all pass, 1 if any problem."""
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARDS_DIR = os.path.join(ROOT, "cards")
INDEX_PATH = os.path.join(ROOT, "index.html")
REFERENCE_PATH = os.path.join(CARDS_DIR, "Roushe_Luvis_Profile.json")

problems = []
per_file_problems = {}


def add_problem(file, field, message):
    problems.append((file, field, message))
    per_file_problems.setdefault(file, []).append((field, message))


def main():
    try:
        with open(REFERENCE_PATH, encoding="utf-8") as f:
            ref_raw = f.read()
        ref = json.loads(ref_raw)
    except Exception as e:
        print(f"ERROR: cannot load reference card {REFERENCE_PATH}: {e}")
        sys.exit(1)
    ref_data = ref["data"]
    ref_keys = list(ref_data.keys())
    ref_reminder = ref_data["reminderMessage"]
    if len(ref_reminder) != 194:
        print(f"WARNING: reference reminderMessage length is {len(ref_reminder)}, expected 194")

    card_paths = sorted(glob.glob(os.path.join(CARDS_DIR, "*.json")))
    card_files = [os.path.basename(p) for p in card_paths]

    card_info = []

    for path in card_paths:
        rel = os.path.relpath(path, ROOT)
        fname = os.path.basename(path)

        try:
            with open(path, encoding="utf-8") as f:
                raw = f.read()
            obj = json.loads(raw)
        except Exception as e:
            add_problem(rel, "(root)", f"invalid JSON: {e}")
            continue

        if not isinstance(obj, dict) or "data" not in obj or not isinstance(obj["data"], dict):
            add_problem(rel, "data", "missing or invalid 'data' object")
            continue
        data = obj["data"]

        if list(data.keys()) != ref_keys:
            add_problem(rel, "data", "key order/names do not match cards/Roushe_Luvis_Profile.json")

        if obj.get("type") != "urv-char":
            add_problem(rel, "type", f"expected 'urv-char', got {obj.get('type')!r}")
        if obj.get("version") != 2:
            add_problem(rel, "version", f"expected 2, got {obj.get('version')!r}")

        name = data.get("name")
        avatar = data.get("avatar")
        if not (isinstance(name, str) and name.strip()):
            add_problem(rel, "data.name", "name is empty")
        if not (isinstance(avatar, str) and avatar.strip()):
            add_problem(rel, "data.avatar", "avatar is empty")

        rm = data.get("reminderMessage")
        if rm != ref_reminder:
            add_problem(rel, "data.reminderMessage",
                        f"does not equal reference format line (length {len(rm) if isinstance(rm, str) else '?'})")
        if not (isinstance(rm, str) and len(rm) == 194):
            add_problem(rel, "data.reminderMessage",
                        f"length is {len(rm) if isinstance(rm, str) else '?'}, expected 194")

        desc = data.get("description")
        sp = data.get("systemPrompt")
        if not (isinstance(desc, str) and desc.strip()):
            add_problem(rel, "data.description", "description is empty or not a string")
        if not (isinstance(sp, str) and sp.strip()):
            add_problem(rel, "data.systemPrompt", "systemPrompt is empty or not a string")

        fm = data.get("firstMessage")
        if not (isinstance(fm, list) and len(fm) == 5):
            add_problem(rel, "data.firstMessage",
                        f"expected 5 items, got {len(fm) if isinstance(fm, list) else type(fm).__name__}")
        else:
            empties = sum(1 for item in fm if not (isinstance(item, str) and item.strip()))
            if empties:
                add_problem(rel, "data.firstMessage", f"has {empties} empty item(s)")

        lb = data.get("lorebook")
        if not (isinstance(lb, dict) and 3 <= len(lb) <= 5):
            add_problem(rel, "data.lorebook",
                        f"expected 3 to 5 entries, got {len(lb) if isinstance(lb, dict) else type(lb).__name__}")
        else:
            for key, entry in lb.items():
                if not isinstance(entry, dict):
                    add_problem(rel, "data.lorebook", f"entry {key!r} is not an object")
                    continue
                for req in ("name", "keys", "content"):
                    if req not in entry:
                        add_problem(rel, "data.lorebook", f"entry {key!r} missing '{req}'")

        uo = data.get("userOverride")
        if not isinstance(uo, dict):
            add_problem(rel, "data.userOverride", "userOverride is not an object")
        else:
            if "name" not in uo:
                add_problem(rel, "data.userOverride", "missing 'name' key")
            if "description" not in uo:
                add_problem(rel, "data.userOverride", "missing 'description' key")

        tags = data.get("tags")
        if not isinstance(tags, list):
            add_problem(rel, "data.tags", "tags is not a list")

        card_info.append({"file": fname, "name": name, "avatar": avatar})

    # index.html checks
    index_rel = "index.html"
    try:
        with open(INDEX_PATH, encoding="utf-8") as f:
            index_text = f.read()
    except Exception as e:
        add_problem(index_rel, "(root)", f"cannot read: {e}")
        index_text = ""

    index_map = {}  # file -> avatar (if present)
    index_names = {}
    if index_text:
        start = index_text.find("const SFW_CARDS = [")
        end = index_text.find("];", start)
        segment = index_text[start:end] if start != -1 and end != -1 else ""
        # split into entry blocks
        for block in re.findall(r"\{\s*\n(.*?)\n\s*\},?", segment, re.DOTALL):
            fm = re.search(r'file:\s*"([^"]+)"', block)
            am = re.search(r'avatar:\s*"([^"]+)"', block)
            nm = re.search(r'name:\s*"([^"]+)"', block)
            if fm:
                index_map[fm.group(1)] = am.group(1) if am else None
                index_names[fm.group(1)] = nm.group(1) if nm else None

    for info in card_info:
        fname = info["file"]
        cname = info["name"]
        cavatar = info["avatar"]
        if cname and isinstance(cname, str) and cname not in index_text:
            add_problem(index_rel, "SFW_CARDS", f"card name {cname!r} ({fname}) not found in index.html")
        if fname not in index_map:
            add_problem(index_rel, "SFW_CARDS", f"{fname} missing from SFW_CARDS array")
        else:
            idx_avatar = index_map.get(fname)
            if idx_avatar is not None and idx_avatar != cavatar:
                add_problem(index_rel, "SFW_CARDS",
                            f"avatar URL in index.html for {fname} ({idx_avatar!r}) "
                            f"!= card avatar ({cavatar!r})")

    # Print summary
    for path in card_paths:
        fname = os.path.basename(path)
        rel = os.path.relpath(path, ROOT)
        n = len(per_file_problems.get(rel, []))
        status = "OK" if n == 0 else f"FAIL ({n} problem{'s' if n != 1 else ''})"
        print(f"{rel}: {status}")

    idx_n = len([p for p in problems if p[0] == index_rel])
    print(f"{index_rel}: {'OK' if idx_n == 0 else f'FAIL ({idx_n} problems)'}")

    if problems:
        print("\nProblems found:")
        for file, field, msg in problems:
            print(f"  {file}: {field}: {msg}")
        print(f"\nTotal: {len(problems)} problem(s)")
        sys.exit(1)
    else:
        print("\nALL CHECKS PASSED")
        sys.exit(0)


if __name__ == "__main__":
    main()
