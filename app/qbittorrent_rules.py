#!/usr/bin/env python3
"""
qBittorrent Download Rules Manager for Guardian Shows

This script helps manage qBittorrent RSS download rules for shows
discovered by the Guardian Seven Best Shows Monitor.
"""

import json
import os
import shutil
import subprocess
import time
import gzip
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Set
import logging

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class QBittorrentRulesManager:
    def __init__(self, rules_file_path: Optional[str] = None):
        """Initialize the rules manager."""
        if rules_file_path is None:
            # Default qBittorrent config path
            home = Path.home()
            self.rules_file = home / ".config" / "qBittorrent" / "rss" / "download_rules.json"
            self.backup_dir = home / ".config" / "qBittorrent" / "rss" / "backups"
        else:
            self.rules_file = Path(rules_file_path)
            self.backup_dir = self.rules_file.parent / "backups"
        self.backup_dir.mkdir(exist_ok=True)
    
    def is_qbittorrent_running(self) -> bool:
        """Check if qBittorrent is currently running."""
        try:
            result = subprocess.run(['pgrep', '-x', 'qbittorrent'], 
                                  capture_output=True, text=True)
            if result.returncode == 0:
                return True
            # Also check for qbittorrent-nox (headless variant)
            result = subprocess.run(['pgrep', '-x', 'qbittorrent-nox'], 
                                  capture_output=True, text=True)
            return result.returncode == 0
        except Exception as e:
            logger.warning(f"Could not check qBittorrent status: {e}")
            return False
    
    def close_qbittorrent(self) -> bool:
        """Close qBittorrent gracefully."""
        if not self.is_qbittorrent_running():
            logger.info("qBittorrent is not running")
            return True
        
        try:
            logger.info("Closing qBittorrent...")
            # Try graceful shutdown first
            subprocess.run(['pkill', '-TERM', 'qbittorrent'], check=False)
            
            # Wait up to 10 seconds for graceful shutdown
            for i in range(10):
                time.sleep(1)
                if not self.is_qbittorrent_running():
                    logger.info("qBittorrent closed gracefully")
                    return True
                logger.info(f"Waiting for qBittorrent to close... ({i+1}/10)")
            
            # Force kill if still running
            logger.warning("Force closing qBittorrent...")
            subprocess.run(['pkill', '-KILL', 'qbittorrent'], check=False)
            time.sleep(2)
            
            if not self.is_qbittorrent_running():
                logger.info("qBittorrent force closed")
                return True
            else:
                logger.error("Failed to close qBittorrent")
                return False
                
        except Exception as e:
            logger.error(f"Error closing qBittorrent: {e}")
            return False
    
    def start_qbittorrent(self) -> bool:
        """Start qBittorrent."""
        if self.is_qbittorrent_running():
            logger.info("qBittorrent is already running")
            return True
        
        try:
            logger.info("Starting qBittorrent...")
            # Start qBittorrent in background
            subprocess.Popen(['qbittorrent'], 
                           stdout=subprocess.DEVNULL, 
                           stderr=subprocess.DEVNULL)
            
            # Wait up to 15 seconds for startup
            for i in range(15):
                time.sleep(1)
                if self.is_qbittorrent_running():
                    logger.info("qBittorrent started successfully")
                    return True
                logger.info(f"Waiting for qBittorrent to start... ({i+1}/15)")
            
            logger.error("qBittorrent failed to start within 15 seconds")
            return False
            
        except Exception as e:
            logger.error(f"Error starting qBittorrent: {e}")
            return False
        
    def backup_rules(self) -> Path:
        """Create a timestamped backup directory containing compressed copies of all
        three config files: download_rules.json, feeds.json, and categories.json."""
        if not self.rules_file.exists():
            raise FileNotFoundError(f"Rules file not found: {self.rules_file}")

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_snapshot_dir = self.backup_dir / timestamp
        backup_snapshot_dir.mkdir(parents=True, exist_ok=True)

        qbt_config = Path.home() / ".config" / "qBittorrent"
        files_to_backup = [
            self.rules_file,
            qbt_config / "rss" / "feeds.json",
            qbt_config / "categories.json",
        ]

        for src in files_to_backup:
            if src.exists():
                dest = backup_snapshot_dir / (src.name + ".gz")
                with open(src, 'rb') as f_in:
                    with gzip.open(dest, 'wb') as f_out:
                        shutil.copyfileobj(f_in, f_out)
                logger.info(f"Backed up {src.name} → {dest}")
            else:
                logger.warning(f"Skipping backup of missing file: {src}")

        # Clean up old backup snapshots - keep only 10 most recent
        self._cleanup_old_backups()

        return backup_snapshot_dir

    def _cleanup_old_backups(self, max_backups: int = 10) -> None:
        """Remove oldest backup snapshot directories beyond max_backups."""
        try:
            snapshots = sorted(
                [d for d in self.backup_dir.iterdir() if d.is_dir()],
                key=lambda d: d.stat().st_mtime,
                reverse=True,
            )

            to_delete = snapshots[max_backups:]
            for snapshot in to_delete:
                shutil.rmtree(snapshot)
                logger.info(f"Deleted old backup snapshot: {snapshot.name}")

            if to_delete:
                logger.info(f"Cleaned up {len(to_delete)} old snapshots, kept {min(len(snapshots), max_backups)}")

        except Exception as e:
            logger.warning(f"Error during backup cleanup: {e}")
    
    def show_backup_status(self) -> None:
        """Show status of backup snapshots."""
        try:
            snapshots = sorted(
                [d for d in self.backup_dir.iterdir() if d.is_dir()],
                key=lambda d: d.stat().st_mtime,
                reverse=True,
            )

            print("=== qBittorrent Config Backup Status ===")
            print(f"Backup directory: {self.backup_dir}")
            print(f"Snapshots: {len(snapshots)} (max 10 kept)")

            if not snapshots:
                print("No backups found")
                return

            if len(snapshots) > 10:
                print(f"⚠️  {len(snapshots) - 10} old snapshots can be cleaned up")
            else:
                print("✅ Snapshot count within limit")

            print("\nRecent snapshots:")
            for i, snapshot in enumerate(snapshots[:5]):
                files = list(snapshot.glob("*.gz"))
                total_kb = sum(f.stat().st_size for f in files) / 1024
                mtime = datetime.fromtimestamp(snapshot.stat().st_mtime)
                file_names = ", ".join(f.name for f in sorted(files))
                print(f"  {i+1}. {snapshot.name}  ({total_kb:.1f} KB, {mtime.strftime('%Y-%m-%d %H:%M:%S')})")
                print(f"       {file_names}")

            if len(snapshots) > 5:
                print(f"  ... and {len(snapshots) - 5} more")

        except Exception as e:
            logger.error(f"Error showing backup status: {e}")
    
    def cleanup_backups(self, max_backups: int = 10) -> None:
        """Manually remove old backup snapshots beyond max_backups."""
        try:
            snapshots = sorted(
                [d for d in self.backup_dir.iterdir() if d.is_dir()],
                key=lambda d: d.stat().st_mtime,
                reverse=True,
            )

            print("=== Cleaning Up Old Backup Snapshots ===")
            print(f"Found {len(snapshots)} snapshots")

            if len(snapshots) <= max_backups:
                print(f"✅ Only {len(snapshots)} snapshots found, no cleanup needed (max: {max_backups})")
                return

            to_keep = snapshots[:max_backups]
            to_delete = snapshots[max_backups:]

            print(f"Keeping {len(to_keep)} most recent, deleting {len(to_delete)}:")

            deleted_count = 0
            freed_space = 0
            for snapshot in to_delete:
                try:
                    freed_space += sum(f.stat().st_size for f in snapshot.glob("*.gz"))
                    shutil.rmtree(snapshot)
                    deleted_count += 1
                    print(f"  ✅ Deleted: {snapshot.name}")
                except Exception as e:
                    print(f"  ❌ Failed to delete {snapshot.name}: {e}")

            print(f"\n🎉 Cleanup complete: deleted {deleted_count} snapshots, freed {freed_space / 1024:.1f} KB")

        except Exception as e:
            logger.error(f"Error during manual backup cleanup: {e}")
    
    def load_rules(self) -> Dict:
        """Load existing qBittorrent rules."""
        try:
            with open(self.rules_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Error loading rules: {e}")
            raise
    
    def save_rules(self, rules: Dict) -> None:
        """Save rules back to qBittorrent config."""
        try:
            with open(self.rules_file, 'w', encoding='utf-8') as f:
                json.dump(rules, f, indent=4, ensure_ascii=False)
            logger.info(f"Rules saved to: {self.rules_file}")
        except Exception as e:
            logger.error(f"Error saving rules: {e}")
            raise
    
    def get_guardian_shows(self) -> List[Dict]:
        """Get shows from Guardian monitor data."""
        try:
            guardian_data_file = Path(__file__).parent.parent / "data" / "shows_history.json"
            
            if not guardian_data_file.exists():
                logger.warning("No Guardian data found")
                return []
            
            with open(guardian_data_file, 'r') as f:
                history = json.load(f)
            
            # Extract unique shows
            shows = {}
            for entry in history:
                for show in entry['shows']:
                    title = show['title']
                    if title not in shows:
                        shows[title] = {
                            'title': title,
                            'platform': show.get('platform', 'Unknown'),
                            'pick_of_the_week': show.get('pick_of_the_week', False),
                            'description': show.get('description', '')[:100] + '...' if show.get('description') else ''
                        }
            
            return list(shows.values())
            
        except Exception as e:
            logger.error(f"Error loading Guardian shows: {e}")
            return []
    
    def check_existing_rules(self, show_title: str, existing_rules: Dict) -> List[str]:
        """Check if a show already has rules (case-insensitive exact match)."""
        matches = []
        title_lower = show_title.lower()
        for key in existing_rules:
            if key.lower() == title_lower:
                matches.append(f"Exact: {key}")
        return matches
    
    def get_missing_categories(
        self,
        rules_to_add: Dict,
        categories_file: Optional[Path] = None,
    ) -> Set[str]:
        """Return the set of category names referenced by *rules_to_add* that do
        not exist in *categories_file* (defaults to the standard qBittorrent
        ``categories.json``).

        If *categories_file* is absent or unreadable, every referenced category
        is treated as missing so that callers fail safe rather than silently
        writing rules that qBittorrent cannot resolve.

        Args:
            rules_to_add:     Dict mapping rule names → rule dicts, exactly as
                              they would be written to ``download_rules.json``.
            categories_file:  Override the default path for testing.

        Returns:
            A (possibly empty) set of category name strings.
        """
        if categories_file is None:
            categories_file = Path.home() / ".config" / "qBittorrent" / "categories.json"

        try:
            with open(categories_file, "r", encoding="utf-8") as f:
                known: Set[str] = set(json.load(f).keys())
        except FileNotFoundError:
            logger.warning(f"categories.json not found at {categories_file} — treating all categories as missing")
            known = set()
        except Exception as e:
            logger.warning(f"Could not read categories.json: {e} — treating all categories as missing")
            known = set()

        referenced: Set[str] = set()
        for rule in rules_to_add.values():
            cat = rule.get("assignedCategory") or rule.get("torrentParams", {}).get("category")
            if cat:
                referenced.add(cat)

        return referenced - known

    def clean_title_for_search(self, title: str) -> str:
        """Clean a show title for use in search tokens, paths and tags.

        Apostrophes (straight and curly) are deleted so possessives stay
        glued ("Dad’s House" -> "Dads House"). Other punctuation becomes a
        space, hyphens are kept ("Sub-Title" stays "Sub-Title"), and runs of
        whitespace collapse to a single space. The raw title is only meant to
        survive as the rule's main key; every other rule field should use the
        cleaned form returned here.
        """
        import re
        # Delete apostrophes so possessives remain single tokens
        no_apostrophes = re.sub(r"['’`]", '', title)
        # Replace remaining punctuation with a space, keep word chars, spaces and hyphens
        spaced = re.sub(r'[^\w\s-]', ' ', no_apostrophes)
        # Collapse whitespace runs and strip
        cleaned = re.sub(r'\s+', ' ', spaced).strip()
        return cleaned
    
    def create_film_rule_template(self, film_title: str, tag: str = "Guardian Annual Film") -> Dict:
        """Create a new download rule template for a film.

        Args:
            film_title: The film title.
            tag:        Tag to apply, e.g. 'Guardian Pick of the Week' or
                        'Guardian Annual Film'.
        """
        clean_title = self.clean_title_for_search(film_title)
        must_contain = f"{clean_title} 1080 265"
        must_not_contain = ".exe|.zip|2160|4K|8K"

        category = "Films"
        # Path and tag use the cleaned title: punctuation only ever lives in the rule key
        save_path = str(Path.home() / "Torrents" / "Complete" / category / clean_title)
        tags = [tag]

        return {
            "addPaused": None,
            "affectedFeeds": [
                "https://www.torrentfunk.com/movies/rss.xml",
                "https://yts.pw/rss/0/all/all/0/all",
            ],
            "assignedCategory": category,
            "enabled": True,
            "episodeFilter": "",
            "ignoreDays": 0,
            "lastMatch": "",
            "mustContain": must_contain,
            "mustNotContain": must_not_contain,
            "previouslyMatchedEpisodes": [],
            "priority": 0,
            "savePath": save_path,
            "smartFilter": False,
            "torrentContentLayout": None,
            "torrentParams": {
                "category": category,
                "download_limit": -1,
                "download_path": "",
                "inactive_seeding_time_limit": 0,
                "operating_mode": "AutoManaged",
                "ratio_limit": 0,
                "save_path": save_path,
                "seeding_time_limit": 0,
                "share_limit_action": "Default",
                "skip_checking": False,
                "ssl_certificate": "",
                "ssl_dh_params": "",
                "ssl_private_key": "",
                "tags": tags,
                "upload_limit": -1,
                "use_auto_tmm": False,
            },
            "useRegex": False,
        }

    def create_rule_template(self, show_title: str, platform: str = "Unknown") -> Dict:
        """Create a new download rule template for a show."""
        # Clean title for mustContain (no punctuation + 1080)
        clean_title = self.clean_title_for_search(show_title)
        must_contain = f"{clean_title} 1080 265"
        must_not_contain = ".exe|.zip|2160|4K|8K"

        category = "AlexTV"
        # Path and tag use the cleaned title: punctuation only ever lives in the rule key
        save_path = str(Path.home() / "Torrents" / "Complete" / category / clean_title)
        tags = [clean_title]

        return {
            "addPaused": None,
            "affectedFeeds": [
                "https://eztv.re/ezrss.xml",
                "https://myrss.org/eztv",
                "https://www.torrentfunk.com/television/rss.xml"
            ],
            "assignedCategory": category,
            "enabled": True,
            "episodeFilter": "1x1-;",
            "ignoreDays": 0,
            "lastMatch": "",
            "mustContain": must_contain,
            "mustNotContain": must_not_contain,
            "previouslyMatchedEpisodes": [],
            "priority": 0,
            "savePath": save_path,
            "smartFilter": False,
            "torrentContentLayout": None,
            "torrentParams": {
                "category": category,
                "download_limit": -1,
                "download_path": "",
                "inactive_seeding_time_limit": 0,
                "operating_mode": "AutoManaged",
                "ratio_limit": 0,
                "save_path": save_path,
                "seeding_time_limit": 0,
                "share_limit_action": "Default",
                "skip_checking": False,
                "ssl_certificate": "",
                "ssl_dh_params": "",
                "ssl_private_key": "",
                "tags": tags,
                "upload_limit": -1,
                "use_auto_tmm": False
            },
            "useRegex": False
        }
    
    def analyze_shows(self) -> None:
        """Analyze Guardian shows against existing qBittorrent rules."""
        try:
            rules = self.load_rules()
            guardian_shows = self.get_guardian_shows()
            
            print("=" * 60)
            print("GUARDIAN SHOWS vs qBITTORRENT RULES ANALYSIS")
            print("=" * 60)
            
            if not guardian_shows:
                print("❌ No Guardian shows found. Run the monitor first.")
                return
            
            print(f"\n📊 Found {len(guardian_shows)} unique shows from Guardian data")
            print(f"📊 Found {len(rules)} existing qBittorrent rules")
            
            shows_with_rules = []
            shows_needing_rules = []
            
            for show in guardian_shows:
                title = show['title']
                matches = self.check_existing_rules(title, rules)
                
                if matches:
                    shows_with_rules.append((show, matches))
                else:
                    shows_needing_rules.append(show)
            
            # Shows with existing rules
            if shows_with_rules:
                print(f"\n✅ SHOWS WITH EXISTING RULES ({len(shows_with_rules)}):")
                for show, matches in shows_with_rules:
                    print(f"\n  📺 {show['title']}")
                    print(f"     Platform: {show['platform']}")
                    if show.get('pick_of_the_week'):
                        print(f"     ⭐ Pick of the week")
                    for match in matches[:3]:  # Show first 3 matches
                        print(f"     → {match}")
            
            # Shows needing rules
            if shows_needing_rules:
                print(f"\n❌ SHOWS NEEDING NEW RULES ({len(shows_needing_rules)}):")
                for show in shows_needing_rules:
                    print(f"\n  📺 {show['title']}")
                    print(f"     Platform: {show['platform']}")
                    if show['pick_of_the_week']:
                        print(f"     ⭐ Pick of the week")
                    if show['description']:
                        print(f"     Description: {show['description']}")
            
            print(f"\n📋 SUMMARY:")
            print(f"   ✅ Shows with rules: {len(shows_with_rules)}")
            print(f"   ❌ Shows needing rules: {len(shows_needing_rules)}")
            print(f"   📊 Total Guardian shows: {len(guardian_shows)}")
            
            if shows_needing_rules:
                print(f"\n💡 TIP: Use 'create-rules' command to generate templates for missing shows")
            
        except Exception as e:
            logger.error(f"Error analyzing shows: {e}")
    
    def create_missing_rules(self, dry_run: bool = True, auto_manage_qbt: bool = False) -> None:
        """Create rules for Guardian shows that don't have them."""
        try:
            rules = self.load_rules()
            guardian_shows = self.get_guardian_shows()
            
            shows_needing_rules = []
            for show in guardian_shows:
                matches = self.check_existing_rules(show['title'], rules)
                if not matches:
                    shows_needing_rules.append(show)
            
            if not shows_needing_rules:
                print("✅ All Guardian shows already have rules!")
                return
            
            if dry_run:
                print("🔍 DRY RUN - No changes will be made")
            else:
                print("🚀 LIVE RUN - Rules will be created")
                
                if auto_manage_qbt:
                    print("\n🔧 Managing qBittorrent process...")
                    
                    # Check if qBittorrent is running
                    was_running = self.is_qbittorrent_running()
                    if was_running:
                        print("📴 qBittorrent is running - closing it...")
                        if not self.close_qbittorrent():
                            print("❌ Failed to close qBittorrent. Please close it manually and try again.")
                            return
                    else:
                        print("✅ qBittorrent is not running")
                    
                    # Double-check it's closed
                    if self.is_qbittorrent_running():
                        print("❌ qBittorrent is still running. Please close it manually and try again.")
                        return
                else:
                    # Manual mode - just warn user
                    if self.is_qbittorrent_running():
                        print("⚠️  WARNING: qBittorrent is running!")
                        print("   Please close qBittorrent before continuing.")
                        response = input("   Continue anyway? (y/N): ").lower().strip()
                        if response != 'y':
                            print("❌ Aborted by user")
                            return
                
                # Create backup first
                backup_file = self.backup_rules()
                print(f"📁 Backup created: {backup_file}")
            
            print(f"\n🔧 {'Would create' if dry_run else 'Creating'} rules for {len(shows_needing_rules)} shows:")
            
            new_rules = rules.copy()
            
            for show in shows_needing_rules:
                title = show['title']
                rule = self.create_rule_template(title, show['platform'])
                clean_title = self.clean_title_for_search(title)
                
                print(f"\n  📺 {title}")
                print(f"     Platform: {show['platform']}")
                if show['pick_of_the_week']:
                    print(f"     ⭐ Pick of the week")
                print(f"     Clean title: '{clean_title}' ({len(clean_title.split())} words)")
                print(f"     Must contain: '{rule['mustContain']}'")
                print(f"     Episode filter: '{rule['episodeFilter']}'")
                print(f"     Category: '{rule['assignedCategory']}'")
                print(f"     Tags: {rule['torrentParams']['tags']}")
                print(f"     RSS feeds: {len(rule['affectedFeeds'])} feeds")
                print(f"     Seeding: Disabled (ratio_limit=0)")
                print(f"     Status: {'Would create' if dry_run else 'Created'} (enabled)")
                
                if not dry_run:
                    new_rules[title] = rule
            
            if not dry_run:
                # Verify all referenced categories exist before writing
                new_entries = {title: new_rules[title] for title in (show['title'] for show in shows_needing_rules)}
                missing_cats = self.get_missing_categories(new_entries)
                if missing_cats:
                    names = ", ".join(sorted(missing_cats))
                    print(f"\n❌ Cannot write rules — the following categories do not exist in "
                          f"categories.json: {names}")
                    print("   Create them in qBittorrent (Settings → Categories) and try again.")
                    return

                # Save the rules
                self.save_rules(new_rules)
                print(f"\n✅ Successfully added {len(shows_needing_rules)} new rules!")
                print("⚠️  Rules are created ENABLED - they will start downloading automatically")
                
                if auto_manage_qbt:
                    # Restart qBittorrent if it was running
                    if was_running:
                        print("\n🔄 Restarting qBittorrent...")
                        if self.start_qbittorrent():
                            print("✅ qBittorrent restarted successfully")
                            print("💡 New rules are available but disabled - enable them in the UI")
                        else:
                            print("❌ Failed to restart qBittorrent - please start it manually")
                    else:
                        print("💡 qBittorrent was not running - start it manually to see new rules")
                else:
                    print("💡 Restart qBittorrent to see new rules, then enable them in the UI")
            else:
                print(f"\n💡 Run with --apply to actually create the rules")
                if auto_manage_qbt:
                    print("💡 Add --auto-qbt to automatically manage qBittorrent process")
                
        except Exception as e:
            logger.error(f"Error creating rules: {e}")
            if not dry_run and auto_manage_qbt:
                print("🔄 Attempting to restart qBittorrent after error...")
                self.start_qbittorrent()


def main():
    """Main function with command line interface."""
    import sys
    
    manager = QBittorrentRulesManager()
    
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python qbittorrent_rules.py analyze                    # Analyze shows vs rules")
        print("  python qbittorrent_rules.py create                     # Dry run - show what would be created")
        print("  python qbittorrent_rules.py create --apply             # Create missing rules (manual qBittorrent management)")
        print("  python qbittorrent_rules.py create --apply --auto-qbt  # Create rules with automatic qBittorrent management")
        print("  python qbittorrent_rules.py status                     # Check qBittorrent process status")
        print("  python qbittorrent_rules.py backups                    # Show backup files status")
        print("  python qbittorrent_rules.py cleanup                    # Clean up old backup files")
        return
    
    command = sys.argv[1].lower()
    
    if command == "analyze":
        manager.analyze_shows()
    elif command == "create":
        apply = "--apply" in sys.argv
        auto_qbt = "--auto-qbt" in sys.argv
        manager.create_missing_rules(dry_run=not apply, auto_manage_qbt=auto_qbt)
    elif command == "status":
        print("=== qBittorrent Process Status ===")
        if manager.is_qbittorrent_running():
            print("✅ qBittorrent is running")
        else:
            print("❌ qBittorrent is not running")
    elif command == "backups":
        manager.show_backup_status()
    elif command == "cleanup":
        manager.cleanup_backups()
    else:
        print(f"Unknown command: {command}")


if __name__ == "__main__":
    main()
