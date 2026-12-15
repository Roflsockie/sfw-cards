#!/usr/bin/env python3
"""Write source-gathered text into an existing SFW card, field by field.

Usage:
    python3 tools/assemble.py Roushe sources-roushe.json

The JSON file is produced by the assistant that read the sources. The script
copies values into cards/<Name>_Profile.json. It never invents text and never
touches id, name, avatar, reminderMessage, lastModified or the extra SFW
fields (imagePrefix, visualMap, preInstruction, chatBackground, bgBlur,
bgOpacity, npcs, customSections, exampleDialogue). After every field the file
is written, re-read and parsed; at the end tools/check_cards.py is executed.

Input schema (all keys optional, unknown keys are rejected):

{
  "description": "string",
  "systemPrompt": "string",
  "systemNoteDesc": "string",
  "firstMessage": ["five", "strings"],
  "profile": {"name": "", "age": "", "gender": "", "appearance": "",
              "personality": "", "background": "", "scenario": "", "systemNote": ""},
  "lorebook": [{"name": "entry name", "keys": ["keyword"], "content": "text",
                "priority": 10, "constant": true}],
  "userOverride": {"name": "", "description": ""},
  "tags": ["tag"]
}
"""
import argparse
import copy
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARDS_DIR = os.path.join(ROOT, "cards")
TEMPLATE_PATH = os.path.join(CARDS_DIR, "Roushe_Luvis_Profile.json")
CHECKER = os.path.join(ROOT, "tools", "check_cards.py")

PROFILE_KEYS = ("name", "age", "gender", "appearance", "personality",
                "background", "scenario", "systemNote")
TOP_KEYS = ("description", "systemPrompt", "systemNoteDesc", "profile", "firstMessage",
            "lorebook", "userOverride", "tags")
PROTECTED = ("id", "name", "avatar", "reminderMessage", "lastModified",
             "imagePrefix", "visualMap", "preInstruction", "chatBackground",
             "bgBlur", "bgOpacity", "npcs", "customSections", "exampleDialogue")
LORE_DEFAULTS = {
    "priority": 10,
    "constant": True,
    "vectorized": False,
    "enabled": True,
    "excludeRecursion": False,
    "scanDepth": None,
    "keyEmbedding": None,
}


def fail(message):
    print(f"ERROR: {message}")
    return 1


def load_json(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def save_verified(data, path):
    """Write JSON through a temp file, then parse it back. Raises on error."""
    directory = os.path.dirname(path)
    fd, tmp = tempfile.mkstemp(prefix=".assemble-", suffix=".json", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, separators=(",", ":"))
        with open(tmp, encoding="utf-8") as handle:
            json.load(handle)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def check_sources(sources):
    unknown = sorted(set(sources) - set(TOP_KEYS) - set(PROTECTED))
    if unknown:
        return f"unknown key(s): {', '.join(unknown)}"
    protected = sorted(set(sources) & set(PROTECTED))
    if protected:
        return f"protected key(s) not allowed: {', '.join(protected)}"
    return None


def build_lorebook(entries, data):
    current = None
    if isinstance(data.get("lorebook"), dict) and data["lorebook"]:
        current = next(iter(data["lorebook"].values()), None)
    base = copy.deepcopy(LORE_DEFAULTS)
    if isinstance(current, dict):
        for key in ("priority", "constant", "vectorized", "enabled", "excludeRecursion",
                    "scanDepth", "keyEmbedding"):
            if key in current:
                base[key] = current[key]
    ms = data["lastModified"]
    result = {}
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise ValueError(f"lorebook[{index}] is not an object")
        unknown = sorted(set(entry) - {"name", "keys", "content", "priority", "constant"})
        if unknown:
            raise ValueError(f"lorebook[{index}] unknown key(s): {', '.join(unknown)}")
        item = copy.deepcopy(base)
        item["id"] = f"lore_{ms}_{index}"
        item["name"] = entry.get("name", "")
        item["keys"] = entry.get("keys", [])
        item["content"] = entry.get("content", "")
        if "priority" in entry:
            item["priority"] = entry["priority"]
        if "constant" in entry:
            item["constant"] = entry["constant"]
        result[item["id"]] = item
    return result


def apply_field(data, field, value):
    if field == "description":
        if not isinstance(value, str):
            raise ValueError("description must be a string")
        data["description"] = value
    elif field == "systemPrompt":
        if not isinstance(value, str):
            raise ValueError("systemPrompt must be a string")
        data["systemPrompt"] = value
    elif field == "systemNoteDesc":
        if not isinstance(value, str):
            raise ValueError("systemNoteDesc must be a string")
        data["systemNoteDesc"] = value
    elif field == "firstMessage":
        if not (isinstance(value, list) and all(isinstance(item, str) for item in value)):
            raise ValueError("firstMessage must be a list of strings")
        data["firstMessage"] = value
    elif field == "profile":
        if not isinstance(value, dict):
            raise ValueError("profile must be an object")
        unknown = sorted(set(value) - set(PROFILE_KEYS))
        if unknown:
            raise ValueError(f"profile unknown key(s): {', '.join(unknown)}")
        for key in PROFILE_KEYS:
            if key in value:
                if not isinstance(value[key], str):
                    raise ValueError(f"profile.{key} must be a string")
                data["profile"][key] = value[key]
    elif field == "lorebook":
        if not isinstance(value, list):
            raise ValueError("lorebook must be a list")
        data["lorebook"] = build_lorebook(value, data)
    elif field == "userOverride":
        if not isinstance(value, dict):
            raise ValueError("userOverride must be an object")
        unknown = sorted(set(value) - {"name", "description"})
        if unknown:
            raise ValueError(f"userOverride unknown key(s): {', '.join(unknown)}")
        if "name" in value:
            if not isinstance(value["name"], str):
                raise ValueError("userOverride.name must be a string")
            data["userOverride"]["name"] = value["name"]
        if "description" in value:
            if not isinstance(value["description"], str):
                raise ValueError("userOverride.description must be a string")
            data["userOverride"]["description"] = value["description"]
    elif field == "tags":
        if not (isinstance(value, list) and all(isinstance(item, str) for item in value)):
            raise ValueError("tags must be a list of strings")
        data["tags"] = value
    else:
        raise ValueError(f"unsupported field {field}")


def main():
    parser = argparse.ArgumentParser(description="Fill an SFW card from a sources JSON file.")
    parser.add_argument("name", help="card file stem, e.g. Roushe")
    parser.add_argument("sources", help="sources-<name>.json produced from source reading")
    args = parser.parse_args()

    card_path = os.path.join(CARDS_DIR, f"{args.name}_Profile.json")
    if not os.path.exists(card_path):
        return fail(f"{card_path} does not exist (run tools/make_blank.py first)")

    try:
        card = load_json(card_path)
        sources = load_json(args.sources)
    except Exception as exc:
        return fail(f"cannot read JSON: {exc}")

    if not isinstance(sources, dict):
        return fail("sources file must contain a JSON object")
    problem = check_sources(sources)
    if problem:
        return fail(problem)

    data = card["data"]
    for field in TOP_KEYS:
        if field not in sources:
            continue
        try:
            apply_field(data, field, sources[field])
            save_verified(card, card_path)
        except Exception as exc:
            return fail(f"{field}: {exc}")
        print(f"set {field}", flush=True)

    print(f"\nchecking {card_path}", flush=True)
    result = subprocess.run([sys.executable, CHECKER], cwd=ROOT, text=True)
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
