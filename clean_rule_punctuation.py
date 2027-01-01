#!/usr/bin/env python3
"""
One-off cleanup: remove title punctuation that leaked into qBittorrent rule fields.

Raw Guardian titles (curly apostrophes, colons, ampersands, etc.) should only
ever appear as a rule's main key in download_rules.json. Older versions of the
monitor also wrote the raw title into savePath, torrentParams.save_path,
torrentParams.tags and, for the oldest rules, mustContain. This script rewrites
those fields to the cleaned title form while leaving rule keys and any
hand-crafted mustContain values (pipes, regex variants) untouched.

Usage:
  python clean_rule_punctuation.py                     # dry run, no changes
  python clean_rule_punctuation.py --apply             # backup + write changes
  python clean_rule_punctuation.py --apply --auto-qbt  # also close/restart qBittorrent
"""

import argparse
import sys
from typing import Dict, List, Tuple

from app.qbittorrent_rules import QBittorrentRulesManager

LEGACY_MUST_CONTAIN_SUFFIXES = (" 1080", " 1080 265")


def clean_path_suffix(value: str, key: str, clean: str) -> str:
    """Replace a trailing raw-title path segment with the cleaned title."""
    suffix = "/" + key
    if value.endswith(suffix):
        return value[: len(value) - len(suffix)] + "/" + clean
    return value


def fix_rule(key: str, rule: Dict, manager: QBittorrentRulesManager) -> List[Tuple[str, str, str]]:
    """Return planned (field, old, new) fixes for a single rule dict (mutating it)."""
    clean = manager.clean_title_for_search(key)
    fixes: List[Tuple[str, str, str]] = []
    if clean == key:
        return fixes

    old_path = rule.get("savePath", "")
    new_path = clean_path_suffix(old_path, key, clean)
    if new_path != old_path:
        rule["savePath"] = new_path
        fixes.append(("savePath", old_path, new_path))

    params = rule.get("torrentParams", {})

    old_pp = params.get("save_path", "")
    new_pp = clean_path_suffix(old_pp, key, clean)
    if new_pp != old_pp:
        params["save_path"] = new_pp
        fixes.append(("torrentParams.save_path", old_pp, new_pp))

    tags = params.get("tags", [])
    for i, tag in enumerate(tags):
        if tag == key:
            tags[i] = clean
            fixes.append((f"torrentParams.tags[{i}]", tag, clean))

    old_mc = rule.get("mustContain", "")
    for suffix in LEGACY_MUST_CONTAIN_SUFFIXES:
        if old_mc == key + suffix:
            new_mc = clean + " 1080 265"
            rule["mustContain"] = new_mc
            fixes.append(("mustContain", old_mc, new_mc))
            break

    return fixes


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true',
                        help='Write changes (default is dry run)')
    parser.add_argument('--auto-qbt', action='store_true',
                        help='With --apply, close/restart qBittorrent automatically')
    args = parser.parse_args()

    manager = QBittorrentRulesManager()
    rules = manager.load_rules()

    all_fixes: List[Tuple[str, str, str, str]] = []
    for key in sorted(rules):
        all_fixes.extend((key, *fix) for fix in fix_rule(key, rules[key], manager))

    if not all_fixes:
        print("No punctuation leaks found in rule fields.")
        return 0

    print(f"{'Would fix' if not args.apply else 'Fixing'} "
          f"{len(all_fixes)} field(s) across rules:\n")
    current_key = None
    for key, field, old, new in all_fixes:
        if key != current_key:
            print(f"  {key!r}")
            current_key = key
        print(f"    {field}:")
        print(f"      old: {old!r}")
        print(f"      new: {new!r}")

    if not args.apply:
        print("\nDry run only - re-run with --apply to write these changes.")
        return 0

    was_running = manager.is_qbittorrent_running()
    if was_running:
        if not args.auto_qbt:
            print("\nqBittorrent is running - it will overwrite this file on exit.")
            print("Close it first, or re-run with --auto-qbt to manage it automatically.")
            return 1
        print("\nClosing qBittorrent to write rules...")
        if not manager.close_qbittorrent():
            print("Failed to close qBittorrent - aborting.")
            return 1

    try:
        backup_dir = manager.backup_rules()
        print(f"Backup snapshot: {backup_dir}")
        manager.save_rules(rules)
        print(f"Wrote cleaned rules to: {manager.rules_file}")
    except Exception as e:  # noqa: BLE001 - report and still try to restore process state
        print(f"Failed to write rules: {e}")
        if was_running and args.auto_qbt:
            manager.start_qbittorrent()
        return 1

    if was_running and args.auto_qbt:
        print("Restarting qBittorrent...")
        if not manager.start_qbittorrent():
            print("Failed to restart qBittorrent - please start it manually.")
            return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
