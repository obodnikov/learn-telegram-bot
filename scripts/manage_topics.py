"""Topic management CLI for Telegram Learning Bot.

This script provides commands to manage learning topics in the database.

Commands:
    list        - Show all topics with detailed configuration
    show        - Show compact list of topics or specific topic details
    sync        - Sync topics from YAML to database (add new, update existing, deactivate removed)
    add         - Add only new topics from YAML (no updates or deactivations)
    update      - Update only existing topics from YAML (no additions or deactivations)
    delete      - Soft delete a topic (set is_active=False)
    activate    - Reactivate a deactivated topic
    export      - Export current database topics to YAML
    diff        - Show differences between YAML and database

Usage:
    python scripts/manage_topics.py list
    python scripts/manage_topics.py show [--id <topic_id>] [--name "Topic Name"]
    python scripts/manage_topics.py sync [--dry-run]
    python scripts/manage_topics.py add [--dry-run] [--name "Topic Name"]
    python scripts/manage_topics.py update [--dry-run] [--name "Topic Name"] [--id <topic_id>]
    python scripts/manage_topics.py delete [--dry-run] [--id <topic_id>] [--name "Topic Name"]
    python scripts/manage_topics.py activate [--dry-run] [--id <topic_id>] [--name "Topic Name"]
    python scripts/manage_topics.py export [--output topics_backup.yaml]
    python scripts/manage_topics.py diff
"""

import os
import sys
import argparse
from pathlib import Path
from typing import Dict, List, Tuple, Any
from datetime import datetime

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from dotenv import load_dotenv
from src.database.repository import Repository
from src.utils.config_loader import ConfigLoader
from src.utils.logger import setup_logger, get_logger

# Load environment
load_dotenv()

# Setup logger
setup_logger(log_level='INFO')
logger = get_logger(__name__)


def show_topics(repository: Repository, topic_id: int = None, topic_name: str = None) -> None:
    """Show compact list of topics or specific topic details.
    
    Args:
        repository: Database repository instance
        topic_id: Optional specific topic ID to show details
        topic_name: Optional specific topic name to show details
    """
    topics = repository.get_all_topics(active_only=False)

    if not topics:
        logger.info("No topics found in database.")
        return

    # Show specific topic details
    if topic_id or topic_name:
        topic = None
        if topic_id:
            topic = repository.get_topic(topic_id)
            if not topic:
                logger.error(f"Topic ID {topic_id} not found!")
                return
        elif topic_name:
            for t in topics:
                if t.name == topic_name:
                    topic = t
                    break
            if not topic:
                logger.error(f"Topic '{topic_name}' not found!")
                logger.info(f"\nAvailable topics: {', '.join(t.name for t in topics)}")
                return

        # Show detailed info for specific topic
        logger.info("=" * 80)
        logger.info(f"TOPIC DETAILS: {topic.name}")
        logger.info("=" * 80)
        
        status = "ACTIVE" if topic.is_active else "INACTIVE"
        logger.info(f"\nTopic ID: {topic.id}")
        logger.info(f"Name: {topic.name}")
        logger.info(f"Type: {topic.type}")
        logger.info(f"Status: {status}")
        logger.info(f"Created: {topic.created_at}")

        # Show config
        config = topic.config
        if config:
            logger.info(f"\nConfiguration:")
            for key, value in sorted(config.items()):
                logger.info(f"  {key}: {value}")

        # Show question count
        questions = repository.get_questions_for_topic(topic.id)
        logger.info(f"\nQuestions: {len(questions)}")
        logger.info("=" * 80)
        return

    # Show compact list of all topics
    logger.info("=" * 80)
    logger.info("ALL TOPICS (ID + NAME)")
    logger.info("=" * 80)
    logger.info(f"\n{'ID':<6} {'Status':<10} {'Name'}")
    logger.info("-" * 80)

    for topic in topics:
        status = "ACTIVE" if topic.is_active else "INACTIVE"
        logger.info(f"{topic.id:<6} {status:<10} {topic.name}")

    logger.info("\n" + "=" * 80)
    logger.info(f"Total: {len(topics)} topics ({sum(1 for t in topics if t.is_active)} active, {sum(1 for t in topics if not t.is_active)} inactive)")
    logger.info("=" * 80)
    logger.info("\nTip: Use 'show --id <id>' or 'show --name \"Topic Name\"' for detailed view")


def list_topics(repository: Repository) -> None:
    """List all topics with detailed configuration."""
    logger.info("=" * 80)
    logger.info("ALL TOPICS IN DATABASE (DETAILED)")
    logger.info("=" * 80)

    topics = repository.get_all_topics(active_only=False)

    if not topics:
        logger.info("No topics found in database.")
        return

    for topic in topics:
        status = "ACTIVE" if topic.is_active else "INACTIVE"
        logger.info(f"\nTopic ID: {topic.id}")
        logger.info(f"  Name: {topic.name}")
        logger.info(f"  Type: {topic.type}")
        logger.info(f"  Status: {status}")
        logger.info(f"  Created: {topic.created_at}")

        # Show key config parameters
        config = topic.config
        if config:
            logger.info(f"  Config:")
            for key in ['questions_per_batch', 'difficulty', 'target_language', 'native_language']:
                if key in config:
                    logger.info(f"    {key}: {config[key]}")

        # Show question count
        questions = repository.get_questions_for_topic(topic.id)
        logger.info(f"  Questions: {len(questions)}")

    logger.info("\n" + "=" * 80)
    logger.info(f"Total topics: {len(topics)}")
    logger.info(f"Active: {sum(1 for t in topics if t.is_active)}")
    logger.info(f"Inactive: {sum(1 for t in topics if not t.is_active)}")
    logger.info("=" * 80)


def get_yaml_topics(config_loader: ConfigLoader) -> Dict[str, Any]:
    """Load topics from YAML configuration."""
    config_loader.load_all()
    # ConfigLoader stores topics in self.topics dictionary
    return config_loader.topics


def compare_topics(
    yaml_topics: Dict[str, Any],
    db_topics: List[Any]
) -> Tuple[List[str], List[str], List[str]]:
    """
    Compare YAML topics with database topics.

    Returns:
        Tuple of (topics_to_add, topics_to_update, topics_to_deactivate)
    """
    yaml_names = {topic.name for topic_id, topic in yaml_topics.items()}
    db_topic_map = {topic.name: topic for topic in db_topics}
    db_names = set(db_topic_map.keys())

    topics_to_add = list(yaml_names - db_names)
    topics_to_update = list(yaml_names & db_names)
    topics_to_deactivate = list(db_names - yaml_names)

    return topics_to_add, topics_to_update, topics_to_deactivate


def show_diff(config_loader: ConfigLoader, repository: Repository) -> None:
    """Show differences between YAML and database."""
    logger.info("=" * 80)
    logger.info("YAML vs DATABASE DIFF")
    logger.info("=" * 80)

    yaml_topics = get_yaml_topics(config_loader)
    db_topics = repository.get_all_topics(active_only=False)

    to_add, to_update, to_deactivate = compare_topics(yaml_topics, db_topics)

    if to_add:
        logger.info(f"\n✓ Topics to ADD ({len(to_add)}):")
        for name in to_add:
            logger.info(f"  + {name}")

    if to_update:
        logger.info(f"\n↻ Topics to UPDATE ({len(to_update)}):")
        for name in to_update:
            logger.info(f"  ↻ {name}")

    if to_deactivate:
        logger.info(f"\n✗ Topics to DEACTIVATE ({len(to_deactivate)}):")
        for name in to_deactivate:
            logger.info(f"  ✗ {name} (will be set to inactive)")

    if not (to_add or to_update or to_deactivate):
        logger.info("\n✓ Database is in sync with YAML - no changes needed")

    logger.info("\n" + "=" * 80)


def sync_topics(
    config_loader: ConfigLoader,
    repository: Repository,
    dry_run: bool = False
) -> None:
    """
    Sync topics from YAML to database.

    Args:
        config_loader: Configuration loader instance
        repository: Database repository instance
        dry_run: If True, only show what would be done without making changes
    """
    logger.info("=" * 80)
    logger.info("SYNCING TOPICS FROM YAML TO DATABASE")
    if dry_run:
        logger.info("DRY RUN MODE - No changes will be made")
    logger.info("=" * 80)

    yaml_topics = get_yaml_topics(config_loader)
    db_topics = repository.get_all_topics(active_only=False)
    db_topic_map = {topic.name: topic for topic in db_topics}

    to_add, to_update, to_deactivate = compare_topics(yaml_topics, db_topics)

    changes_made = 0

    # Add new topics
    if to_add:
        logger.info(f"\nAdding {len(to_add)} new topics:")
        for name in to_add:
            # Find the topic in YAML
            yaml_topic = None
            yaml_topic_id = None
            for topic_id, topic in yaml_topics.items():
                if topic.name == name:
                    yaml_topic = topic
                    yaml_topic_id = topic_id
                    break

            if yaml_topic:
                logger.info(f"  + {name}")
                if not dry_run:
                    # Convert to dict and ensure 'id' field matches YAML key
                    config = vars(yaml_topic)
                    config['id'] = yaml_topic_id

                    repository.create_topic(
                        name=yaml_topic.name,
                        type=yaml_topic.type,
                        config=config,
                        is_active=True
                    )
                    changes_made += 1

    # Update existing topics
    if to_update:
        logger.info(f"\nUpdating {len(to_update)} existing topics:")
        for name in to_update:
            # Find the topic in YAML
            yaml_topic = None
            yaml_topic_id = None
            for topic_id, topic in yaml_topics.items():
                if topic.name == name:
                    yaml_topic = topic
                    yaml_topic_id = topic_id
                    break

            if yaml_topic:
                db_topic = db_topic_map[name]
                logger.info(f"  ↻ {name} (ID: {db_topic.id})")

                # Show what's changing
                old_config = db_topic.config
                new_config = vars(yaml_topic)
                # Ensure 'id' field matches YAML key
                new_config['id'] = yaml_topic_id

                changed_fields = []
                for key in new_config:
                    if key not in old_config or old_config[key] != new_config[key]:
                        changed_fields.append(key)

                if changed_fields:
                    logger.info(f"    Changed fields: {', '.join(changed_fields)}")

                if not dry_run:
                    repository.update_topic(
                        topic_id=db_topic.id,
                        config=new_config,
                        is_active=True  # Reactivate if it was inactive
                    )
                    changes_made += 1

    # Deactivate removed topics
    if to_deactivate:
        logger.info(f"\nDeactivating {len(to_deactivate)} removed topics:")
        for name in to_deactivate:
            db_topic = db_topic_map[name]
            if db_topic.is_active:
                logger.info(f"  ✗ {name} (ID: {db_topic.id}) - setting to inactive")
                if not dry_run:
                    repository.update_topic(
                        topic_id=db_topic.id,
                        config=db_topic.config,
                        is_active=False
                    )
                    changes_made += 1
            else:
                logger.info(f"  - {name} (ID: {db_topic.id}) - already inactive")

    logger.info("\n" + "=" * 80)
    if dry_run:
        logger.info(f"DRY RUN complete - {len(to_add) + len(to_update) + len(to_deactivate)} changes would be made")
        logger.info("Run without --dry-run to apply changes")
    else:
        logger.info(f"Sync complete - {changes_made} changes made")
    logger.info("=" * 80)


def delete_topic(repository: Repository, topic_id: int = None, topic_name: str = None, dry_run: bool = False) -> None:
    """Soft delete a topic (set is_active=False).
    
    Args:
        repository: Database repository instance
        topic_id: Optional topic ID to delete
        topic_name: Optional topic name to delete
        dry_run: If True, only show what would be done without making changes
    """
    logger.info("=" * 80)
    logger.info("DEACTIVATING TOPIC")
    if dry_run:
        logger.info("DRY RUN MODE - No changes will be made")
    logger.info("=" * 80)

    # Find topic
    topic = None
    if topic_id:
        topic = repository.get_topic(topic_id)
        if not topic:
            logger.error(f"Topic ID {topic_id} not found!")
            return
    elif topic_name:
        topics = repository.get_all_topics(active_only=False)
        for t in topics:
            if t.name == topic_name:
                topic = t
                break
        if not topic:
            logger.error(f"Topic '{topic_name}' not found!")
            logger.info(f"\nAvailable topics: {', '.join(t.name for t in topics)}")
            return

    if not topic.is_active:
        logger.info(f"\nTopic '{topic.name}' (ID: {topic.id}) is already inactive")
        logger.info("=" * 80)
        return

    # Show topic info
    logger.info(f"\nTopic to deactivate:")
    logger.info(f"  ID: {topic.id}")
    logger.info(f"  Name: {topic.name}")
    logger.info(f"  Type: {topic.type}")

    questions = repository.get_questions_for_topic(topic.id)
    logger.info(f"  Questions: {len(questions)}")

    logger.info(f"\nNote: This will set is_active=False. The topic and its questions will be preserved.")
    logger.info(f"      You can reactivate it later with: python scripts/manage_topics.py activate --id {topic.id}")

    # Deactivate
    if not dry_run:
        repository.update_topic(
            topic_id=topic.id,
            config=topic.config,
            is_active=False
        )
        logger.info(f"\n✓ Topic '{topic.name}' has been deactivated")
    else:
        logger.info(f"\n✓ DRY RUN: Would deactivate topic '{topic.name}'")
    
    logger.info("=" * 80)


def activate_topic(repository: Repository, topic_id: int = None, topic_name: str = None, dry_run: bool = False) -> None:
    """Reactivate a deactivated topic.
    
    Args:
        repository: Database repository instance
        topic_id: Optional topic ID to activate
        topic_name: Optional topic name to activate
        dry_run: If True, only show what would be done without making changes
    """
    logger.info("=" * 80)
    logger.info("ACTIVATING TOPIC")
    if dry_run:
        logger.info("DRY RUN MODE - No changes will be made")
    logger.info("=" * 80)

    # Find topic
    topic = None
    if topic_id:
        topic = repository.get_topic(topic_id)
        if not topic:
            logger.error(f"Topic ID {topic_id} not found!")
            return
    elif topic_name:
        topics = repository.get_all_topics(active_only=False)
        for t in topics:
            if t.name == topic_name:
                topic = t
                break
        if not topic:
            logger.error(f"Topic '{topic_name}' not found!")
            logger.info(f"\nAvailable topics: {', '.join(t.name for t in topics)}")
            return

    if topic.is_active:
        logger.info(f"\nTopic '{topic.name}' (ID: {topic.id}) is already active")
        logger.info("=" * 80)
        return

    # Show topic info
    logger.info(f"\nTopic to activate:")
    logger.info(f"  ID: {topic.id}")
    logger.info(f"  Name: {topic.name}")
    logger.info(f"  Type: {topic.type}")

    questions = repository.get_questions_for_topic(topic.id)
    logger.info(f"  Questions: {len(questions)}")

    # Activate
    if not dry_run:
        repository.update_topic(
            topic_id=topic.id,
            config=topic.config,
            is_active=True
        )
        logger.info(f"\n✓ Topic '{topic.name}' has been activated")
    else:
        logger.info(f"\n✓ DRY RUN: Would activate topic '{topic.name}'")
    
    logger.info("=" * 80)


def add_topics(
    config_loader: ConfigLoader,
    repository: Repository,
    topic_name: str = None,
    dry_run: bool = False
) -> None:
    """
    Add only new topics from YAML to database.

    Args:
        config_loader: Configuration loader instance
        repository: Database repository instance
        topic_name: Optional specific topic name to add
        dry_run: If True, only show what would be done without making changes
    """
    logger.info("=" * 80)
    logger.info("ADDING NEW TOPICS FROM YAML TO DATABASE")
    if dry_run:
        logger.info("DRY RUN MODE - No changes will be made")
    logger.info("=" * 80)

    yaml_topics = get_yaml_topics(config_loader)
    db_topics = repository.get_all_topics(active_only=False)

    to_add, _, _ = compare_topics(yaml_topics, db_topics)

    # Filter by specific topic name if provided
    if topic_name:
        if topic_name not in to_add:
            logger.error(f"\nTopic '{topic_name}' not found in list of topics to add")
            logger.info(f"\nAvailable topics to add: {', '.join(to_add) if to_add else 'None'}")
            return
        to_add = [topic_name]
        logger.info(f"\nFiltering to specific topic: {topic_name}")

    if not to_add:
        logger.info("\n✓ No new topics to add - all YAML topics already exist in database")
        logger.info("=" * 80)
        return

    changes_made = 0

    logger.info(f"\nAdding {len(to_add)} new topic(s):")
    for name in to_add:
        # Find the topic in YAML
        yaml_topic = None
        yaml_topic_id = None
        for topic_id, topic in yaml_topics.items():
            if topic.name == name:
                yaml_topic = topic
                yaml_topic_id = topic_id
                break

        if yaml_topic:
            logger.info(f"  + {name}")
            if not dry_run:
                # Convert to dict and ensure 'id' field matches YAML key
                config = vars(yaml_topic)
                config['id'] = yaml_topic_id

                repository.create_topic(
                    name=yaml_topic.name,
                    type=yaml_topic.type,
                    config=config,
                    is_active=True
                )
                changes_made += 1

    logger.info("\n" + "=" * 80)
    if dry_run:
        logger.info(f"DRY RUN complete - {len(to_add)} topic(s) would be added")
        logger.info("Run without --dry-run to apply changes")
    else:
        logger.info(f"Add complete - {changes_made} topic(s) added")
    logger.info("=" * 80)


def update_topics(
    config_loader: ConfigLoader,
    repository: Repository,
    topic_name: str = None,
    topic_id: int = None,
    dry_run: bool = False
) -> None:
    """
    Update only existing topics from YAML.

    Args:
        config_loader: Configuration loader instance
        repository: Database repository instance
        topic_name: Optional specific topic name to update
        topic_id: Optional specific topic ID to update
        dry_run: If True, only show what would be done without making changes
    """
    logger.info("=" * 80)
    logger.info("UPDATING EXISTING TOPICS FROM YAML")
    if dry_run:
        logger.info("DRY RUN MODE - No changes will be made")
    logger.info("=" * 80)

    yaml_topics = get_yaml_topics(config_loader)
    db_topics = repository.get_all_topics(active_only=False)
    db_topic_map = {topic.name: topic for topic in db_topics}
    db_topic_id_map = {topic.id: topic for topic in db_topics}

    _, to_update, _ = compare_topics(yaml_topics, db_topics)

    # Filter by specific topic name or ID if provided
    if topic_name:
        if topic_name not in to_update:
            logger.error(f"\nTopic '{topic_name}' not found in list of topics to update")
            logger.info(f"\nAvailable topics to update: {', '.join(to_update) if to_update else 'None'}")
            return
        to_update = [topic_name]
        logger.info(f"\nFiltering to specific topic: {topic_name}")
    elif topic_id:
        if topic_id not in db_topic_id_map:
            logger.error(f"\nTopic ID {topic_id} not found in database")
            return
        db_topic = db_topic_id_map[topic_id]
        if db_topic.name not in to_update:
            logger.error(f"\nTopic ID {topic_id} ('{db_topic.name}') is not in YAML configuration")
            logger.info(f"\nAvailable topics to update: {', '.join(to_update) if to_update else 'None'}")
            return
        to_update = [db_topic.name]
        logger.info(f"\nFiltering to specific topic ID {topic_id}: {db_topic.name}")

    if not to_update:
        logger.info("\n✓ No topics to update - no matching topics found in both YAML and database")
        logger.info("=" * 80)
        return

    changes_made = 0

    logger.info(f"\nUpdating {len(to_update)} existing topic(s):")
    for name in to_update:
        # Find the topic in YAML
        yaml_topic = None
        yaml_topic_id = None
        for topic_id_key, topic in yaml_topics.items():
            if topic.name == name:
                yaml_topic = topic
                yaml_topic_id = topic_id_key
                break

        if yaml_topic:
            db_topic = db_topic_map[name]
            logger.info(f"  ↻ {name} (ID: {db_topic.id})")

            # Show what's changing
            old_config = db_topic.config
            new_config = vars(yaml_topic)
            # Ensure 'id' field matches YAML key
            new_config['id'] = yaml_topic_id

            changed_fields = []
            for key in new_config:
                if key not in old_config or old_config[key] != new_config[key]:
                    changed_fields.append(key)

            if changed_fields:
                logger.info(f"    Changed fields: {', '.join(changed_fields)}")
            else:
                logger.info(f"    No changes detected")

            if not dry_run:
                repository.update_topic(
                    topic_id=db_topic.id,
                    config=new_config,
                    is_active=db_topic.is_active  # Preserve current active status
                )
                changes_made += 1

    logger.info("\n" + "=" * 80)
    if dry_run:
        logger.info(f"DRY RUN complete - {len(to_update)} topic(s) would be updated")
        logger.info("Run without --dry-run to apply changes")
    else:
        logger.info(f"Update complete - {changes_made} topic(s) updated")
    logger.info("=" * 80)


def export_topics(repository: Repository, output_file: str = None) -> None:
    """Export current database topics to YAML format."""
    logger.info("=" * 80)
    logger.info("EXPORTING TOPICS TO YAML")
    logger.info("=" * 80)

    topics = repository.get_all_topics(active_only=False)

    if not topics:
        logger.error("No topics found in database!")
        return

    # Build YAML content
    yaml_lines = ["# Topics exported from database", f"# Export date: {datetime.utcnow()}", "", "topics:"]

    for topic in topics:
        # Create topic ID from name (lowercase, replace spaces with underscores)
        topic_id = topic.name.lower().replace(' ', '_').replace('-', '_')

        yaml_lines.append(f"  {topic_id}:")
        yaml_lines.append(f"    name: \"{topic.name}\"")
        yaml_lines.append(f"    type: {topic.type}")

        # Export config fields
        config = topic.config
        for key, value in sorted(config.items()):
            if isinstance(value, str):
                yaml_lines.append(f"    {key}: \"{value}\"")
            elif isinstance(value, (int, float, bool)):
                yaml_lines.append(f"    {key}: {value}")
            elif isinstance(value, dict):
                yaml_lines.append(f"    {key}:")
                for sub_key, sub_value in value.items():
                    if isinstance(sub_value, str):
                        yaml_lines.append(f"      {sub_key}: \"{sub_value}\"")
                    else:
                        yaml_lines.append(f"      {sub_key}: {sub_value}")

        # Note if inactive
        if not topic.is_active:
            yaml_lines.append(f"    # NOTE: This topic is currently INACTIVE in database")

        yaml_lines.append("")

    yaml_content = "\n".join(yaml_lines)

    # Determine output file
    if not output_file:
        output_file = f"topics_export_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.yaml"

    # Write to file
    output_path = Path(output_file)
    output_path.write_text(yaml_content, encoding='utf-8')

    logger.info(f"\n✓ Exported {len(topics)} topics to: {output_file}")
    logger.info("=" * 80)


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description='Manage learning topics for Telegram Learning Bot',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Commands:
  list                    List all topics with detailed configuration
  show                    Show compact list of topics or specific topic details
  sync                    Sync topics from YAML to database (add + update + deactivate)
  add                     Add only new topics from YAML (no updates or deactivations)
  update                  Update only existing topics from YAML (no additions or deactivations)
  delete                  Deactivate a topic (soft delete)
  activate                Reactivate a deactivated topic
  export                  Export current database topics to YAML
  diff                    Show differences between YAML and database

Examples:
  # List and show topics
  python scripts/manage_topics.py list
  python scripts/manage_topics.py show
  python scripts/manage_topics.py show --id 3
  python scripts/manage_topics.py show --name "Hungarian Vocabulary"
  
  # Show what would change
  python scripts/manage_topics.py diff
  
  # Full sync (add + update + deactivate)
  python scripts/manage_topics.py sync --dry-run
  python scripts/manage_topics.py sync
  
  # Add only new topics
  python scripts/manage_topics.py add --dry-run
  python scripts/manage_topics.py add
  python scripts/manage_topics.py add --name "Alkotmányos alapismeretek - Tudomány"
  
  # Update only existing topics
  python scripts/manage_topics.py update --dry-run
  python scripts/manage_topics.py update
  python scripts/manage_topics.py update --name "Hungarian Vocabulary - Everyday Life"
  python scripts/manage_topics.py update --id 1
  
  # Deactivate/activate topics
  python scripts/manage_topics.py delete --id 3 --dry-run
  python scripts/manage_topics.py delete --id 3
  python scripts/manage_topics.py delete --name "Old Topic"
  python scripts/manage_topics.py activate --id 3 --dry-run
  python scripts/manage_topics.py activate --name "Old Topic"
  
  # Export topics
  python scripts/manage_topics.py export --output backup.yaml
        """
    )

    parser.add_argument(
        'command',
        choices=['list', 'show', 'sync', 'add', 'update', 'delete', 'activate', 'export', 'diff'],
        help='Command to execute'
    )

    parser.add_argument(
        '--id',
        type=int,
        dest='topic_id',
        help='Topic ID (for show/update/delete/activate commands)'
    )

    parser.add_argument(
        '--name',
        type=str,
        help='Topic name (for show/add/update/delete/activate commands)'
    )

    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Show what would be done without making changes'
    )

    parser.add_argument(
        '--output',
        type=str,
        help='Output file path (export only)'
    )

    args = parser.parse_args()

    # Validate arguments
    if args.command in ['delete', 'activate'] and not args.topic_id and not args.name:
        logger.error(f"Either --id or --name is required for '{args.command}' command")
        parser.print_help()
        sys.exit(1)

    if args.command == 'add' and args.topic_id:
        logger.error("--id argument is not supported for 'add' command (use --name instead)")
        sys.exit(1)

    if args.command == 'update' and args.name and args.topic_id:
        logger.error("Cannot use both --name and --id arguments together")
        sys.exit(1)

    # Initialize database
    db_url = os.getenv('DATABASE_URL', 'sqlite:///./learning_bot.db')
    repository = Repository(db_url)

    # Initialize config loader for commands that need it
    config_loader = None
    if args.command in ['sync', 'add', 'update', 'diff']:
        config_dir = os.getenv('CONFIG_DIR', 'config')
        config_loader = ConfigLoader(config_dir)

    try:
        # Execute command
        if args.command == 'list':
            list_topics(repository)

        elif args.command == 'show':
            show_topics(repository, topic_id=args.topic_id, topic_name=args.name)

        elif args.command == 'sync':
            sync_topics(config_loader, repository, dry_run=args.dry_run)

        elif args.command == 'add':
            add_topics(config_loader, repository, topic_name=args.name, dry_run=args.dry_run)

        elif args.command == 'update':
            update_topics(config_loader, repository, topic_name=args.name, topic_id=args.topic_id, dry_run=args.dry_run)

        elif args.command == 'delete':
            delete_topic(repository, topic_id=args.topic_id, topic_name=args.name, dry_run=args.dry_run)

        elif args.command == 'activate':
            activate_topic(repository, topic_id=args.topic_id, topic_name=args.name, dry_run=args.dry_run)

        elif args.command == 'export':
            export_topics(repository, output_file=args.output)

        elif args.command == 'diff':
            show_diff(config_loader, repository)

        sys.exit(0)

    except Exception as e:
        logger.error(f"Error executing command: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
