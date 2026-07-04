# eog_photo_sort.py
import json
import logging
import os

logger = logging.getLogger(__name__)

CONFIG_PATH = os.path.expanduser("~/.config/eog/sort-plugin.json")


def load_config(path=CONFIG_PATH):
    try:
        with open(path) as f:
            raw = json.load(f)
    except FileNotFoundError:
        logger.warning("sort-plugin.json not found at %s", path)
        return {}
    except json.JSONDecodeError as e:
        logger.warning("sort-plugin.json is malformed: %s", e)
        return {}
    return validate_config(raw)


def validate_config(raw):
    if not isinstance(raw, dict):
        logger.warning("sort-plugin.json root must be a JSON object")
        return {}
    result = {}
    seen = set()
    for key, subfolder in raw.items():
        if not isinstance(subfolder, str):
            logger.warning("Skipping key %r: value must be a string", key)
            continue
        if "/" in subfolder:
            logger.warning("Skipping key %r: subfolder %r contains '/'", key, subfolder)
            continue
        if subfolder in seen:
            logger.warning("Skipping key %r: duplicate subfolder %r", key, subfolder)
            continue
        seen.add(subfolder)
        result[key] = subfolder
    return result


def make_dest_dir(src_path, subfolder):
    return os.path.join(os.path.dirname(src_path), subfolder)


import shutil

from gi.repository import Eog, Gio, GObject


class PhotoSortPlugin(GObject.GObject, Eog.WindowActivatable):
    window = GObject.property(type=Eog.Window)

    def __init__(self):
        GObject.GObject.__init__(self)
        self._actions = []  # list of (action_name, key) registered by this instance

    def do_activate(self):
        pass  # implemented in Task 3

    def do_deactivate(self):
        pass  # implemented in Task 3
