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


# --- Profile read/write helpers ---
def _load_profile(profile_path):
    """Load raw profile JSON. Returns the dict or None on error."""
    if not profile_path:
        logger.error("No profile path provided")
        return None
    profile_path = Path(profile_path)
    if not profile_path.exists():
        logger.error(f"Profile not found: {profile_path}")
        return None
    try:
        with open(profile_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        logger.error(f"Failed to load profile {profile_path}: {e}")
        return None


def _save_profile(profile_path, data):
    """Save raw profile JSON, updating metadata modified timestamps."""
    now = datetime.now()  # noqa: DTZ005
    if "metadata" in data and isinstance(data["metadata"], dict):
        data["metadata"]["modified_date"] = now.strftime("%Y-%m-%d")
        data["metadata"]["modified_time"] = now.strftime("%H:%M:%S")
    try:
        with open(Path(profile_path), "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)
        return True
    except OSError as e:
        logger.error(f"Failed to save profile: {e}")
        return False


def _save_preferences_field(profile_path, key, value):
    """Write a single field inside preferences. Returns the stored value or None."""
    data = _load_profile(profile_path)
    if data is None:
        return None
    preferences = data.get("preferences")
    if not isinstance(preferences, dict):
        logger.error("Field 'preferences' is missing or not a dict")
        return None
    preferences[key] = value
    if not _save_profile(profile_path, data):
        return None
    return preferences[key]


# --- Metadata (read-only) ---
def load_metadata(profile_path):
    """Read profile metadata (read-only). Returns dict or {} on error."""
    data = _load_profile(profile_path)
    if data is None:
        return {}
    metadata = data.get("metadata", {})
    return metadata if isinstance(metadata, dict) else {}


# --- Settings (preferences) ---
def load_settings(profile_path):
    """Read the profile preferences (settings). Returns dict or {} on error."""
    data = _load_profile(profile_path)
    if data is None:
        return {}
    preferences = data.get("preferences", {})
    return preferences if isinstance(preferences, dict) else {}


def save_settings(profile_path, settings):
    """
    Write the profile preferences (settings) dict.

    Replaces the whole `preferences` object. Returns the saved dict or None.
    """
    if not isinstance(settings, dict):
        logger.error("Settings must be a dict")
        return None
    data = _load_profile(profile_path)
    if data is None:
        return None
    data["preferences"] = settings
    if not _save_profile(profile_path, data):
        return None
    return data["preferences"]


# --- Categories CRUD (list of dicts) ---
def load_categories(profile_path):
    """Read the preferences.categories list of dicts. Returns [] on error."""
    settings = load_settings(profile_path)
    categories = settings.get("categories", [])
    return categories if isinstance(categories, list) else []


def add_category(profile_path, category):
    """
    Add a category dict (e.g. {"name": ..., "bind_patterns": [...]}).

    Deduplicates by `name`. Returns the updated list of dicts.
    """
    categories = load_categories(profile_path)
    if not isinstance(category, dict):
        logger.error("Category must be a dict")
        return categories
    name = category.get("name")
    if not name:
        logger.error("Category must have a 'name'")
        return categories
    if any(isinstance(c, dict) and c.get("name") == name for c in categories):
        logger.warning(f"Category already exists: {name}")
        return categories
    categories.append(category)
    saved = _save_preferences_field(profile_path, "categories", categories)
    return saved if isinstance(saved, list) else categories


def update_category(profile_path, old_name, new_category):
    """
    Replace the category matching `old_name` with `new_category` (dict).

    Returns the updated list of dicts.
    """
    categories = load_categories(profile_path)
    if isinstance(old_name, dict):
        old_name = old_name.get("name")
    if not isinstance(new_category, dict):
        logger.error("New category must be a dict")
        return categories

    for idx, existing in enumerate(categories):
        if isinstance(existing, dict) and existing.get("name") == old_name:
            categories[idx] = new_category
            saved = _save_preferences_field(profile_path, "categories", categories)
            return saved if isinstance(saved, list) else categories
    logger.warning(f"Category not found for update: {old_name}")
    return categories


def remove_category(profile_path, category):
    """
    Remove a category by name (a string or a dict with a 'name' key).

    Returns the updated list of dicts.
    """
    categories = load_categories(profile_path)
    name = category.get("name") if isinstance(category, dict) else category

    for idx, existing in enumerate(categories):
        if isinstance(existing, dict) and existing.get("name") == name:
            categories.pop(idx)
            saved = _save_preferences_field(profile_path, "categories", categories)
            return saved if isinstance(saved, list) else categories
    logger.warning(f"Category not found for removal: {name}")
    return categories


# --- Blacklist CRUD (list of strings) ---
def load_blacklist(profile_path):
    """Read the preferences.blacklist list of strings. Returns [] on error."""
    settings = load_settings(profile_path)
    blacklist = settings.get("blacklist", [])
    return blacklist if isinstance(blacklist, list) else []


def add_blacklist_item(profile_path, item):
    """Add a string to the blacklist (deduplicated). Returns the updated list."""
    blacklist = load_blacklist(profile_path)
    if not isinstance(item, str):
        logger.error("Blacklist item must be a string")
        return blacklist
    if item in blacklist:
        logger.warning(f"Blacklist item already exists: {item}")
        return blacklist
    blacklist.append(item)
    saved = _save_preferences_field(profile_path, "blacklist", blacklist)
    return saved if isinstance(saved, list) else blacklist


def update_blacklist_item(profile_path, old_item, new_item):
    """Replace `old_item` with `new_item` in the blacklist. Returns updated list."""
    blacklist = load_blacklist(profile_path)
    if not isinstance(new_item, str):
        logger.error("Blacklist item must be a string")
        return blacklist
    if old_item in blacklist:
        idx = blacklist.index(old_item)
        blacklist[idx] = new_item
        saved = _save_preferences_field(profile_path, "blacklist", blacklist)
        return saved if isinstance(saved, list) else blacklist
    logger.warning(f"Blacklist item not found for update: {old_item}")
    return blacklist


def remove_blacklist_item(profile_path, item):
    """Remove a string from the blacklist. Returns the updated list."""
    blacklist = load_blacklist(profile_path)
    if item in blacklist:
        blacklist.remove(item)
        saved = _save_preferences_field(profile_path, "blacklist", blacklist)
        return saved if isinstance(saved, list) else blacklist
    logger.warning(f"Blacklist item not found for removal: {item}")
    return blacklist
