# eog_photo_sort.py
import json
import logging
import os
import shutil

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
        if not subfolder:
            logger.warning("Skipping key %r: subfolder name is empty", key)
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


from gi.repository import Eog, Gio, GObject


class PhotoSortPlugin(GObject.GObject, Eog.WindowActivatable):
    window = GObject.property(type=Eog.Window)

    def __init__(self):
        GObject.GObject.__init__(self)
        self._actions = []  # list of (action_name, key) registered by this instance

    def do_activate(self):
        config = load_config()
        app = Eog.Application.get_instance()
        for key, subfolder in config.items():
            action_name = "sort-to-{}".format(subfolder)
            action = Gio.SimpleAction(name=action_name)
            action.connect("activate", self._make_move_handler(subfolder))
            self.window.add_action(action)
            app.set_accels_for_action("win.{}".format(action_name), [key])
            self._actions.append((action_name, key))

    def do_deactivate(self):
        app = Eog.Application.get_instance()
        for action_name, _key in self._actions:
            app.set_accels_for_action("win.{}".format(action_name), [])
            self.window.remove_action(action_name)
        self._actions.clear()

    def _make_move_handler(self, subfolder):
        def handler(action, param):
            self._move_to(subfolder)
        return handler

    def _move_to(self, subfolder):
        img = self.window.get_image()
        if img is None:
            return

        file_obj = img.get_file()
        if file_obj is None:
            logger.warning("Image has no associated file, skipping move")
            return
        src = file_obj.get_path()
        if src is None:
            logger.warning("Image has no local path, skipping move")
            return
        if not img.is_file_writable():
            logger.warning("Image not writable, skipping move: %s", src)
            return

        dest_dir = make_dest_dir(src, subfolder)

        store = self.window.get_store()
        old_pos = store.get_pos_by_image(img)
        next_img = store.get_image_by_pos(old_pos + 1)
        if next_img is not None:
            self.window.get_thumb_view().set_current_image(next_img, True)

        try:
            os.makedirs(dest_dir, exist_ok=True)
            shutil.move(src, dest_dir)
            logger.debug("Moved %s -> %s", src, dest_dir)
        except Exception as e:
            logger.error("Failed to move %s: %s", src, e)
            if next_img is not None:
                self.window.get_thumb_view().set_current_image(img, True)
