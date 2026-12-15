#!/usr/bin/env python3
"""Create an empty v2 SFW card skeleton for a character.

Usage:
    python3 tools/make_blank.py <Name> --avatar <url> [--force]

The file is built from cards/Roushe_Luvis_Profile.json: the same top-level keys,
the same data key order, the exact reminderMessage value. Only id, name, avatar
and lastModified are filled; every text field is empty. The avatar URL is given
by Ogi and inserted verbatim.

Refuses to overwrite an existing card unless --force is given.
Prints the path of the created file.
"""
import argparse
import copy
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARDS_DIR = os.path.join(ROOT, "cards")
TEMPLATE_PATH = os.path.join(CARDS_DIR, "Roushe_Luvis_Profile.json")


def empty_lorebook(ms):
    entry = {
        "id": "",
        "name": "",
        "keys": [],
        "content": "",
        "priority": 10,
        "constant": True,
        "vectorized": False,
        "enabled": True,
        "excludeRecursion": False,
        "scanDepth": None,
        "keyEmbedding": None,
    }
    result = {}
    for index in range(3):
        item = copy.deepcopy(entry)
        item["id"] = f"lore_{ms}_{index}"
        result[item["id"]] = item
    return result


def build(name, avatar):
    with open(TEMPLATE_PATH, encoding="utf-8") as handle:
        template = json.load(handle)

    ms = int(time.time() * 1000)
    data = copy.deepcopy(template["data"])

    data["id"] = f"char_imported_{ms}"
    data["name"] = name
    data["avatar"] = avatar
    data["description"] = ""
    data["systemPrompt"] = ""
    data["systemNoteDesc"] = ""
    data["profile"] = {
        "name": name,
        "age": "",
        "gender": "",
        "appearance": "",
        "personality": "",
        "background": "",
        "scenario": "",
        "systemNote": "",
    }
    data["firstMessage"] = ["", "", "", "", ""]
    data["imagePrefix"] = ""
    data["visualMap"] = ""
    data["userOverride"] = {"name": "", "description": "", "avatar": None}
    data["preInstruction"] = template["data"].get("preInstruction", "roleplay")
    data["chatBackground"] = ""
    data["bgBlur"] = "0"
    data["bgOpacity"] = "1"
    data["lorebook"] = empty_lorebook(ms)
    data["tags"] = ["TAVERN", "ROOT", "Multiple Greetings"]
    data["npcs"] = {}
    data["lastModified"] = ms
    data["customSections"] = []
    data["exampleDialogue"] = []

    return {"type": template["type"], "version": template["version"], "data": data}


def main():
    parser = argparse.ArgumentParser(description="Create an empty SFW card skeleton.")
    parser.add_argument("name", help="character name")
    parser.add_argument("--avatar", required=True, help="avatar URL given by Ogi")
    parser.add_argument("--force", action="store_true", help="overwrite an existing card")
    args = parser.parse_args()

    path = os.path.join(CARDS_DIR, f"{args.name}_Profile.json")
    if os.path.exists(path) and not args.force:
        print(f"ERROR: {path} already exists (use --force to overwrite)")
        return 1

    card = build(args.name, args.avatar)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(card, handle, ensure_ascii=False, separators=(",", ":"))

    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
