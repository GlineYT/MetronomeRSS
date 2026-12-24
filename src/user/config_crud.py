import json
import logging
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)


def _append_unique(field, data, value):
    """
    Append value to data[field], deduplicating by 'link' for feeds.
    Returns True if appended, False if duplicate.
    """
    if field == "feeds" and isinstance(value, dict):
        existing = [f.get("link") for f in data[field]]
        if value.get("link") in existing:
            logger.warning(f"Feed already exists in '{field}': {value.get('link')}")
            return False
        data[field].append(value)
        logger.info(f"Appended feed to '{field}': {value.get('link')}")
        return True

    if value not in data[field]:
        data[field].append(value)
        logger.info(f"Appended to '{field}': {value}")
        return True
    logger.warning(f"'{value}' already exists in '{field}' — skipping")
    return False


def update_user_data(profile_path, field, action, value=None):
    """Generic CRUD for list fields in a profile."""
    profile_path = Path(profile_path)
    if not profile_path.exists():
        logger.error(f"Profile not found: {profile_path}")
        return None

    # --- Load ---
    try:
        with open(profile_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        logger.error(f"Failed to load profile {profile_path}: {e}")
        return None

    # --- Validate field ---
    if field not in data:
        logger.error(f"Field '{field}' does not exist in {profile_path}")
        return None
    if not isinstance(data[field], list):
        logger.error(f"Field '{field}' is not a list")
        return None

    # --- Perform action ---
    if action == "read":
        return data[field]

    elif action == "create":
        _append_unique(field, data, value)

    elif action == "delete":
        if value in data[field]:
            data[field].remove(value)
            logger.info(f"Removed from '{field}': {value}")
        else:
            logger.warning(f"'{value}' not found in '{field}'")
            return data[field]

    elif action == "update":
        if not isinstance(value, (tuple, list)) or len(value) != 2:
            logger.error("Action 'update' requires value to be a tuple (old, new)")
            return None
        old_value, new_value = value
        if old_value in data[field]:
            idx = data[field].index(old_value)
            data[field][idx] = new_value
            logger.info(f"Updated '{field}': {old_value} -> {new_value}")
        else:
            logger.warning(f"'{old_value}' not found in '{field}'")
            return data[field]

    else:
        logger.error(f"Unknown action '{action}'")
        return None

    # --- Metadata ---
    now = datetime.now()  # noqa: DTZ005
    if "metadata" in data:
        data["metadata"]["modified_date"] = now.strftime("%Y-%m-%d")
        data["metadata"]["modified_time"] = now.strftime("%H:%M:%S")

    # --- Save ---
    try:
        with open(profile_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)
    except OSError as e:
        logger.error(f"Failed to save profile: {e}")
        return None

    return data[field]


def add_feed_to_profile(profile_path, url, category="", language=""):
    """Add a feed object to the profile's feed list."""
    new_feed = {
        "link": url,
        "category": category,
        "language": language,
        "items": [],
    }
    logger.info(f"Saving {new_feed} to user file")
    return update_user_data(profile_path, "feeds", "create", new_feed)

def save_item_to_profile(profile_path,name,desc,meta):
    new_item = {
        "name":name,
        "description":desc,
        "metadata":meta
    }
    logger.info(f"Saving {new_item} to user file")
    return update_user_data(profile_path, "saved_items", "create", new_item)


def load_saved_items(profile_path):
    """
    Load all saved items from a profile.

    Returns:
        list of (name, description, metadata) tuples, or [] if none/on error.
    """
    saved_items = update_user_data(profile_path, "saved_items", "read")
    if not saved_items:
        return []

    items = []
    for item in saved_items:
        if not isinstance(item, dict):
            continue
        items.append((
            item.get("name", ""),
            item.get("description", ""),
            item.get("metadata", {}),
        ))
    return items


def load_feed_sources(profile_path):
    """
    Load the full feed entries from a profile.

    Returns:
        list of feed dicts (link, category, language, items), or [] on
        none/error.
    """
    feeds = update_user_data(profile_path, "feeds", "read")
    if not feeds:
        return []
    return feeds


def load_feed_link_sources(profile_path):
    """
    Load only the feed links from a profile (lighter than load_feed_sources).

    Returns:
        list of feed link strings, or [] on none/error.
    """
    feeds = load_feed_sources(profile_path)
    links = []
    for feed in feeds:
        if isinstance(feed, dict):
            link = feed.get("link")
        elif isinstance(feed, str):
            link = feed
        else:
            continue
        if link:
            links.append(link)
    return links


def update_feed_source(profile_path, old_link, new_link, category, language):
    """
    Update a feed's link, category and language (matched by old_link).

    Preserves the feed's other fields (e.g. items). Returns True on success.
    """
    feeds = load_feed_sources(profile_path)
    if not feeds:
        return False

    target = None
    for feed in feeds:
        if isinstance(feed, dict) and feed.get("link") == old_link:
            target = feed
            break
    if target is None:
        logger.warning(f"Feed source not found for update: {old_link}")
        return False

    if new_link != old_link:
        for feed in feeds:
            if isinstance(feed, dict) and feed.get("link") == new_link:
                logger.warning(f"Feed link already exists: {new_link}")
                return False

    updated = dict(target)
    updated["link"] = new_link
    updated["category"] = category
    updated["language"] = language

    result = update_user_data(profile_path, "feeds", "update", (target, updated))
    return result is not None


def remove_feed_source(profile_path, link):
    """Remove a feed from the profile by its link. Returns True on success."""
    feeds = load_feed_sources(profile_path)
    if not feeds:
        return False

    for feed in feeds:
        if isinstance(feed, dict) and feed.get("link") == link:
            result = update_user_data(profile_path, "feeds", "delete", feed)
            return result is not None

    logger.warning(f"Feed source not found for removal: {link}")
    return False
