#!/usr/bin/env python3
"""
Guardian Seven Best Shows Monitor - Main Application
Checks for new Guardian show recommendations and sends Discord notifications.
Designed to run as a single execution (e.g., via cron job).
"""

import sys
import time
import argparse
import logging
from datetime import datetime
from typing import Optional, List, Dict, Any, Tuple

from .config import config
from .scraper import GuardianScraper
from .storage import ShowDataStorage
from .discord_bot import GuardianDiscordBot

# Import qBittorrent rules manager
try:
    from .qbittorrent_rules import QBittorrentRulesManager
    QBITTORRENT_AVAILABLE = True
except ImportError:
    QBITTORRENT_AVAILABLE = False

class GuardianMonitor:
    """Main application class that orchestrates all components."""
    
    def __init__(self):
        """Initialize the Guardian monitor with all components."""
        # Setup logging first
        config.setup_logging()
        self.logger = logging.getLogger(__name__)
        
        # Log configuration summary
        self.logger.info("Starting Guardian Seven Best Shows Monitor")
        self.logger.info(f"Configuration: {config.get_summary()}")
        
        # Initialize components
        try:
            self.scraper = GuardianScraper(
                series_urls=config.guardian_series_urls,
                timeout=config.request_timeout,
                user_agent=config.user_agent,
                retry_attempts=config.retry_attempts,
                retry_delay=config.retry_delay,
                api_key=config.guardian_api_key,
            )
            self.storage = ShowDataStorage(data_dir=str(config.get_data_directory_path()))
            self.discord_bot = GuardianDiscordBot() if config.is_discord_configured() else None
            
            # Initialize qBittorrent rules manager if available
            self.qbt_manager = None
            if QBITTORRENT_AVAILABLE:
                self.qbt_manager = QBittorrentRulesManager()
                self.logger.info("qBittorrent rules manager initialized")
            else:
                self.logger.warning("qBittorrent rules manager not available")
            
            if not self.discord_bot:
                self.logger.warning("Discord not configured - notifications will be disabled")
            
            self.logger.info("All components initialized successfully")
            
        except Exception as e:
            self.logger.error(f"Failed to initialize components: {e}")
            raise
    
    def check_for_new_shows(self) -> bool:
        """
        Check for new Guardian show recommendations and process them.
        
        Returns:
            True if new shows were found and processed, False otherwise
        """
        try:
            self.logger.info("Checking for new Guardian show recommendations...")
            
            # Get all articles from all series
            articles = self.scraper.get_series_articles()
            if not articles:
                self.logger.warning("No articles found in Guardian series")
                return False
            
            self.logger.info(f"Found {len(articles)} articles across all series")
            
            # Process all unprocessed articles
            processed_count = 0
            for article in articles:
                if self.storage.is_article_processed(article['url']):
                    continue
                
                self.logger.info(f"New article: {article['title']} ({article['date']})")
                
                shows = self.scraper.parse_show_recommendations(article["url"], article.get("body_html", ""))
                if not shows:
                    self.logger.warning(f"No shows found in: {article['title']}")
                    continue
                
                self.logger.info(f"Found {len(shows)} shows to process")
                
                # Save to storage
                if not self._save_shows_data(article, shows):
                    self.logger.error(f"Failed to save shows data for: {article['title']}")
                    continue
                
                # Send Discord notification
                if self.discord_bot:
                    if not self._send_discord_notifications(article, shows):
                        self.logger.error("Failed to send Discord notifications")
                
                # Create qBittorrent rules
                if self.qbt_manager:
                    try:
                        self._manage_qbittorrent_rules(shows, article.get('series_type', 'weekly'))
                    except Exception as e:
                        self.logger.error(f"Failed to manage qBittorrent rules: {e}")
                        if self.discord_bot and config.send_error_notifications:
                            try:
                                self.discord_bot.send_error_notification(
                                    f"qBittorrent rules error: {str(e)}",
                                    "Error occurred while managing qBittorrent download rules"
                                )
                            except Exception as discord_error:
                                self.logger.error(f"Failed to send qBittorrent error notification: {discord_error}")
                
                processed_count += 1
            
            if processed_count > 0:
                self.logger.info(f"Successfully processed {processed_count} new article(s)")
            else:
                self.logger.info("No new articles to process")
            return processed_count > 0
            
        except Exception as e:
            self.logger.error(f"Error checking for new shows: {e}")
            
            # Send error notification if configured
            if self.discord_bot and config.send_error_notifications:
                try:
                    self.discord_bot.send_error_notification(
                        str(e),
                        "Error occurred while checking for new Guardian show recommendations"
                    )
                except Exception as discord_error:
                    self.logger.error(f"Failed to send error notification: {discord_error}")
            
            return False
    
    def _save_shows_data(self, article: Dict[str, str], shows: List[Dict[str, str]]) -> bool:
        """
        Save shows data to storage.
        
        Args:
            article: Article information dictionary
            shows: List of show dictionaries
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Save shows data
            success = self.storage.save_shows_data(
                article['url'],
                article['title'],
                article['date'],
                shows
            )
            
            if not success:
                return False
            
            # Add to processed articles
            success = self.storage.add_processed_article(
                article['url'],
                article['title'],
                article['date'],
                len(shows)
            )
            
            if not success:
                return False
            
            # Update last checked
            success = self.storage.update_last_checked_article(
                article['url'],
                article['title'],
                article['date']
            )
            
            return success
            
        except Exception as e:
            self.logger.error(f"Error saving shows data: {e}")
            return False
    
    def _manage_qbittorrent_rules(self, shows: List[Dict[str, str]], series_type: str = 'weekly') -> None:
        """
        Check and create qBittorrent rules for new shows and films.

        - weekly:       Creates TV rules for all shows; film rules for pick-of-the-week only.
        - annual_tv:    Creates TV rules for all shows.
        - annual_film:  Creates film rules for all titles.

        Args:
            shows: List of show dictionaries from the Guardian article.
            series_type: 'weekly', 'annual_tv', or 'annual_film'.
        """
        self.logger.info(f"Checking qBittorrent rules for new shows (series_type={series_type})...")

        was_running = False

        try:
            existing_rules = self.qbt_manager.load_rules()

            shows_needing_rules: List[Tuple[Dict[str, Any], str, Optional[str]]] = []  # (show, rule_type, tag)

            for show in shows:
                title = show['title']
                matches = self.qbt_manager.check_existing_rules(title, existing_rules)
                if matches:
                    self.logger.info(f"Already has rule: {title}")
                    continue

                if series_type == 'annual_film':
                    shows_needing_rules.append((show, 'film', 'Guardian Annual Film'))
                elif series_type == 'annual_tv':
                    shows_needing_rules.append((show, 'tv', None))
                else:  # weekly
                    shows_needing_rules.append((show, 'tv', None))

            if not shows_needing_rules:
                self.logger.info("All shows already have qBittorrent rules")
                return

            self.logger.info(f"Creating qBittorrent rules for {len(shows_needing_rules)} shows/films")

            was_running = self.qbt_manager.is_qbittorrent_running()
            if was_running:
                self.logger.info("qBittorrent is running - closing it to add rules...")
                if not self.qbt_manager.close_qbittorrent():
                    raise Exception("Failed to close qBittorrent")

            backup_file = self.qbt_manager.backup_rules()
            self.logger.info(f"Created backup snapshot: {backup_file}")

            new_rules = existing_rules.copy()
            created_count = 0

            for show, rule_type, tag in shows_needing_rules:
                title = show['title']
                platform = show.get('platform', 'Unknown')
                if rule_type == 'film':
                    rule = self.qbt_manager.create_film_rule_template(title, tag)
                else:
                    rule = self.qbt_manager.create_rule_template(title, platform)
                new_rules[title] = rule
                created_count += 1
                self.logger.info(f"Created {rule_type} rule for: {title} (tag: {tag})")

            missing_cats = self.qbt_manager.get_missing_categories(
                {title: rule for title, rule in new_rules.items()
                 if title not in existing_rules}
            )
            if missing_cats:
                names = ", ".join(sorted(missing_cats))
                raise Exception(
                    f"Cannot write rules — categories missing from categories.json: {names}. "
                    "Create them in qBittorrent (Settings → Categories) first."
                )

            self.qbt_manager.save_rules(new_rules)
            self.logger.info(f"Successfully added {created_count} new qBittorrent rules")
            if was_running:
                self.logger.info("Restarting qBittorrent...")
                if self.qbt_manager.start_qbittorrent():
                    self.logger.info("qBittorrent restarted successfully")
                else:
                    self.logger.warning("Failed to restart qBittorrent - please start manually")

        except Exception as e:
            self.logger.error(f"Error managing qBittorrent rules: {e}")
            if was_running:
                try:
                    self.qbt_manager.start_qbittorrent()
                except Exception:
                    pass
            raise
    
    def _send_discord_notifications(self, article: Dict[str, str], shows: List[Dict[str, str]]) -> bool:
        """
        Send Discord notifications for new shows.
        
        Args:
            article: Article information dictionary
            shows: List of show dictionaries
            
        Returns:
            True if successful, False otherwise
        """
        try:
            series_type = article.get('series_type', 'weekly')
            if series_type in ('annual_tv', 'annual_film'):
                success = self.discord_bot.send_annual_roundup_alert(
                    article['title'],
                    article['date'],
                    article['url'],
                    shows,
                    series_type,
                )
            else:
                success = self.discord_bot.send_new_shows_alert(
                    article['title'],
                    article['date'],
                    article['url'],
                    shows,
                )
            return success
            
        except Exception as e:
            self.logger.error(f"Error sending Discord notifications: {e}")
            return False
    
    def run(self) -> bool:
        """
        Run a single check for new shows.
        
        Returns:
            True if new shows were found, False otherwise
        """
        self.logger.info("Running check for new shows")
        return self.check_for_new_shows()
    
    def get_status(self) -> Dict[str, Any]:
        """
        Get current status of the monitor.
        
        Returns:
            Dictionary with status information
        """
        try:
            # Get storage stats
            storage_stats = self.storage.get_storage_stats()
            
            # Get last checked info
            last_checked = self.storage.get_last_checked_article()
            
            status = {
                'timestamp': datetime.now().isoformat(),
                'components': {
                    'scraper': 'initialized',
                    'storage': 'initialized',
                    'discord': 'configured' if self.discord_bot else 'not configured',
                    'qbittorrent': 'available' if self.qbt_manager else 'not available'
                },
                'configuration': config.get_summary(),
                'storage': {
                    'processed_articles': storage_stats['processed_articles_count'],
                    'history_entries': storage_stats['shows_history_entries'],
                    'data_directory': storage_stats['data_directory']
                }
            }
            
            # Add qBittorrent status if available
            if self.qbt_manager:
                try:
                    status['qbittorrent'] = {
                        'process_running': self.qbt_manager.is_qbittorrent_running(),
                        'rules_file_exists': self.qbt_manager.rules_file.exists()
                    }
                except Exception as e:
                    status['qbittorrent'] = {
                        'error': str(e)
                    }
            
            if last_checked:
                status['last_checked'] = {
                    'title': last_checked['title'],
                    'date': last_checked['article_date'],
                    'checked_at': last_checked['checked_at']
                }
            
            return status
            
        except Exception as e:
            self.logger.error(f"Error getting status: {e}")
            return {'error': str(e)}
    
    def test_components(self) -> bool:
        """
        Test all components to ensure they're working correctly.
        
        Returns:
            True if all tests pass, False otherwise
        """
        self.logger.info("Testing all components...")
        
        try:
            # Test scraper
            self.logger.info("Testing scraper...")
            articles = self.scraper.get_series_articles()
            if not articles:
                self.logger.error("Scraper test failed - no articles found")
                return False
            self.logger.info(f"✅ Scraper test passed - found {len(articles)} articles")
            
            # Test storage
            self.logger.info("Testing storage...")
            stats = self.storage.get_storage_stats()
            self.logger.info(f"✅ Storage test passed - {stats['processed_articles_count']} processed articles")
            
            # Test Discord (if configured)
            if self.discord_bot:
                self.logger.info("Testing Discord...")
                success = self.discord_bot.send_test_message()
                if success:
                    self.logger.info("✅ Discord test passed - test message sent")
                else:
                    self.logger.error("Discord test failed - could not send test message")
                    return False
            else:
                self.logger.info("⚠️  Discord not configured - skipping test")
            
            self.logger.info("🎉 All component tests passed!")
            return True
            
        except Exception as e:
            self.logger.error(f"Component test failed: {e}")
            return False


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="Guardian Seven Best Shows Monitor")
    parser.add_argument('--test', action='store_true', help='Test all components')
    parser.add_argument('--status', action='store_true', help='Show current status')
    parser.add_argument('--config', action='store_true', help='Show configuration')
    
    args = parser.parse_args()
    
    try:
        # Show configuration if requested
        if args.config:
            print(config)
            return
        
        # Initialize monitor
        monitor = GuardianMonitor()
        
        # Show status if requested
        if args.status:
            status = monitor.get_status()
            print("Guardian Seven Best Shows Monitor Status:")
            print("=" * 45)
            for key, value in status.items():
                if isinstance(value, dict):
                    print(f"{key}:")
                    for sub_key, sub_value in value.items():
                        print(f"  {sub_key}: {sub_value}")
                else:
                    print(f"{key}: {value}")
            return
        
        # Test components if requested
        if args.test:
            success = monitor.test_components()
            sys.exit(0 if success else 1)
        
        # Default: run single check
        found_new = monitor.run()
        if found_new:
            print("✅ New shows found and processed")
        else:
            print("ℹ️  No new shows found")
            
    except KeyboardInterrupt:
        print("\n👋 Monitor stopped by user")
    except Exception as e:
        logging.error(f"Fatal error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
