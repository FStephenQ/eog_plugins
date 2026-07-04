# EOG Photo Sort Plugin — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build an EOG plugin that moves the current image to a configured subdirectory when a mapped key is pressed, then advances to the next image.

**Architecture:** A single Python file (`eog_photo_sort.py`) holds both pure-logic helpers (config loading, validation, path construction) and the EOG plugin class. Helpers are defined before the gi.repository imports so they can be unit-tested by mocking gi before import. The `.plugin` descriptor and `.py` file are the only two files required at install time — copy them to `~/.local/share/eog/plugins/`.

**Tech Stack:** Python 3, PyGObject (gi.repository — Eog, GObject, Gio), shutil, json, pytest / unittest

## Global Constraints

- Install target: `~/.local/share/eog/plugins/` — no build step
- Config file: `~/.config/eog/sort-plugin.json`
- Files use underscores (`eog_photo_sort.py`, `eog_photo_sort.plugin`) for Python importability in tests
- Subfolder values must not contain `/` — reject and warn at load time
- Subfolder values must be unique across entries — second duplicate is skipped with a warning
- On move failure: log error, do not advance, image stays current
- On "no next image" (last in list): skip advance, still move the file
- `Module=` in `.plugin` file must match the Python filename stem exactly (`eog_photo_sort`)

---

### Task 1: Config loader with unit tests

**Files:**
- Create: `eog_photo_sort.py` — pure-logic functions (no gi imports yet)
- Create: `tests/__init__.py` — empty
- Create: `tests/test_eog_photo_sort.py` — unit tests

**Interfaces:**
- Produces:
  - `load_config(path: str = CONFIG_PATH) -> dict[str, str]`
  - `validate_config(raw: object) -> dict[str, str]`
  - `make_dest_dir(src_path: str, subfolder: str) -> str`
  - `CONFIG_PATH: str` — `~/.config/eog/sort-plugin.json` (expanded)

- [ ] **Step 1: Create stub eog_photo_sort.py**

Create `eog_photo_sort.py` in the repo root with function stubs (no implementations yet):

```python
# eog_photo_sort.py
import json
import logging
import os

logger = logging.getLogger(__name__)

CONFIG_PATH = os.path.expanduser("~/.config/eog/sort-plugin.json")


def load_config(path=CONFIG_PATH):
    pass


def validate_config(raw):
    pass


def make_dest_dir(src_path, subfolder):
    pass
```

- [ ] **Step 2: Write tests**

Create `tests/__init__.py` as an empty file.

Create `tests/test_eog_photo_sort.py`:

```python
import json
import os
import sys
import tempfile
import unittest
from unittest.mock import MagicMock

# Mock gi.repository before importing the plugin so gi is not required
for mod in ['gi', 'gi.repository', 'gi.repository.GObject',
            'gi.repository.Eog', 'gi.repository.Gio']:
    sys.modules[mod] = MagicMock()

import eog_photo_sort


class TestValidateConfig(unittest.TestCase):

    def test_valid_config_passes_through(self):
        self.assertEqual(
            eog_photo_sort.validate_config({"1": "keep", "2": "discard"}),
            {"1": "keep", "2": "discard"},
        )

    def test_slash_in_subfolder_is_skipped(self):
        self.assertEqual(
            eog_photo_sort.validate_config({"1": "bad/path", "2": "keep"}),
            {"2": "keep"},
        )

    def test_duplicate_subfolder_second_entry_skipped(self):
        result = eog_photo_sort.validate_config({"1": "keep", "2": "keep"})
        self.assertEqual(len(result), 1)
        self.assertIn("keep", result.values())

    def test_non_string_value_is_skipped(self):
        self.assertEqual(
            eog_photo_sort.validate_config({"1": 42, "2": "keep"}),
            {"2": "keep"},
        )

    def test_non_dict_returns_empty(self):
        self.assertEqual(eog_photo_sort.validate_config([1, 2, 3]), {})
        self.assertEqual(eog_photo_sort.validate_config("bad"), {})
        self.assertEqual(eog_photo_sort.validate_config(None), {})


class TestLoadConfig(unittest.TestCase):

    def test_missing_file_returns_empty(self):
        self.assertEqual(
            eog_photo_sort.load_config("/nonexistent/does-not-exist.json"),
            {},
        )

    def test_malformed_json_returns_empty(self):
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            f.write("{not: valid json")
            path = f.name
        try:
            self.assertEqual(eog_photo_sort.load_config(path), {})
        finally:
            os.unlink(path)

    def test_valid_json_file_returns_validated_mapping(self):
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump({"1": "keep", "2": "discard"}, f)
            path = f.name
        try:
            self.assertEqual(
                eog_photo_sort.load_config(path),
                {"1": "keep", "2": "discard"},
            )
        finally:
            os.unlink(path)

    def test_file_with_invalid_entries_filters_them(self):
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump({"1": "bad/path", "2": "keep"}, f)
            path = f.name
        try:
            self.assertEqual(eog_photo_sort.load_config(path), {"2": "keep"})
        finally:
            os.unlink(path)


class TestMakeDestDir(unittest.TestCase):

    def test_sibling_subdirectory(self):
        self.assertEqual(
            eog_photo_sort.make_dest_dir("/photos/vacation/img.jpg", "keep"),
            "/photos/vacation/keep",
        )

    def test_deeply_nested_file(self):
        self.assertEqual(
            eog_photo_sort.make_dest_dir("/a/b/c/d.png", "sorted"),
            "/a/b/c/sorted",
        )


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 3: Run tests — confirm failures**

```bash
python -m pytest tests/test_eog_photo_sort.py -v
```

Expected: all 11 tests FAIL (stubs return `None` instead of dicts/strings).

- [ ] **Step 4: Implement the three functions**

Replace the stub bodies in `eog_photo_sort.py` with the full implementations:

```python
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
```

- [ ] **Step 5: Run tests — confirm all pass**

```bash
python -m pytest tests/test_eog_photo_sort.py -v
```

Expected output:
```
tests/test_eog_photo_sort.py::TestValidateConfig::test_valid_config_passes_through PASSED
tests/test_eog_photo_sort.py::TestValidateConfig::test_slash_in_subfolder_is_skipped PASSED
tests/test_eog_photo_sort.py::TestValidateConfig::test_duplicate_subfolder_second_entry_skipped PASSED
tests/test_eog_photo_sort.py::TestValidateConfig::test_non_string_value_is_skipped PASSED
tests/test_eog_photo_sort.py::TestValidateConfig::test_non_dict_returns_empty PASSED
tests/test_eog_photo_sort.py::TestLoadConfig::test_missing_file_returns_empty PASSED
tests/test_eog_photo_sort.py::TestLoadConfig::test_malformed_json_returns_empty PASSED
tests/test_eog_photo_sort.py::TestLoadConfig::test_valid_json_file_returns_validated_mapping PASSED
tests/test_eog_photo_sort.py::TestLoadConfig::test_file_with_invalid_entries_filters_them PASSED
tests/test_eog_photo_sort.py::TestMakeDestDir::test_sibling_subdirectory PASSED
tests/test_eog_photo_sort.py::TestMakeDestDir::test_deeply_nested_file PASSED

11 passed in 0.XXs
```

- [ ] **Step 6: Commit**

```bash
git add eog_photo_sort.py tests/__init__.py tests/test_eog_photo_sort.py
git commit -m "feat: add config loader and path helper with unit tests"
```

---

### Task 2: Plugin descriptor + class shell

**Files:**
- Create: `eog_photo_sort.plugin`
- Modify: `eog_photo_sort.py` — append gi imports + plugin class skeleton at the bottom

**Interfaces:**
- Consumes (from Task 1):
  - `load_config()`, `validate_config()`, `make_dest_dir()` — all defined at module level above the gi import block
- Produces:
  - `PhotoSortPlugin(GObject.GObject, Eog.WindowActivatable)` class with stub `do_activate` / `do_deactivate`

- [ ] **Step 1: Create eog_photo_sort.plugin**

Create `eog_photo_sort.plugin` in the repo root:

```ini
[Plugin]
Module=eog_photo_sort
IAge=2
Loader=python3
Name=Photo Sort
Icon=folder-symbolic
Description=Move the current image to a subdirectory by pressing a configured key.
Authors=
Copyright=GPLv2+
Website=
```

- [ ] **Step 2: Append gi imports and class shell to eog_photo_sort.py**

Add the following block at the bottom of `eog_photo_sort.py` (after `make_dest_dir`):

```python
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
```

- [ ] **Step 3: Run unit tests — confirm still passing**

The gi mock at the top of the test file covers the new gi imports:

```bash
python -m pytest tests/test_eog_photo_sort.py -v
```

Expected: 11 passed (same as Task 1).

- [ ] **Step 4: Install and manually verify EOG loads the plugin without error**

```bash
mkdir -p ~/.local/share/eog/plugins
cp eog_photo_sort.plugin eog_photo_sort.py ~/.local/share/eog/plugins/
eog &
```

In EOG: **Edit → Preferences → Plugins**. Tick **Photo Sort**.  
Expected: no crash, no error printed to the terminal.

- [ ] **Step 5: Commit**

```bash
git add eog_photo_sort.plugin eog_photo_sort.py
git commit -m "feat: add plugin descriptor and class shell"
```

---

### Task 3: do_activate, do_deactivate, and move handler

**Files:**
- Modify: `eog_photo_sort.py` — replace `do_activate` / `do_deactivate` stubs; add `_make_move_handler` and `_move_to` methods

**Interfaces:**
- Consumes (from Task 1):
  - `load_config() -> dict[str, str]`
  - `make_dest_dir(src_path: str, subfolder: str) -> str`
- Consumes (from Task 2):
  - `PhotoSortPlugin` class with `self.window` (Eog.Window) and `self._actions` (list)

- [ ] **Step 1: Replace the PhotoSortPlugin class body with the full implementation**

In `eog_photo_sort.py`, replace the entire `PhotoSortPlugin` class (everything from `class PhotoSortPlugin` to the end of the file) with:

```python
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

        src = img.get_file().get_path()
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
```

- [ ] **Step 2: Run unit tests — confirm still passing**

```bash
python -m pytest tests/test_eog_photo_sort.py -v
```

Expected: 11 passed.

- [ ] **Step 3: Install the updated plugin**

```bash
cp eog_photo_sort.plugin eog_photo_sort.py ~/.local/share/eog/plugins/
```

- [ ] **Step 4: Create a test config**

```bash
mkdir -p ~/.config/eog
cat > ~/.config/eog/sort-plugin.json << 'EOF'
{
  "1": "keep",
  "2": "discard"
}
EOF
```

- [ ] **Step 5: Set up a test image folder**

```bash
mkdir -p /tmp/sort-test
# Copy a few images in, or create dummy ones with ImageMagick if available:
for i in 1 2 3 4 5; do
  convert -size 100x100 "xc:rgb($((RANDOM % 255)),$((RANDOM % 255)),$((RANDOM % 255)))" \
    /tmp/sort-test/test${i}.jpg 2>/dev/null \
  || cp "$(find ~/Pictures -name '*.jpg' | head -1)" /tmp/sort-test/test${i}.jpg 2>/dev/null
done
```

If neither `convert` nor `~/Pictures` is available, copy any 5 image files manually into `/tmp/sort-test/`.

- [ ] **Step 6: Manually test all scenarios in EOG**

```bash
eog /tmp/sort-test/ &
```

Restart EOG if the plugin was previously loaded with the stub implementation (disable then re-enable in Edit → Preferences → Plugins, or kill and relaunch).

Run through each scenario:

1. **Normal move:** View the first image, press `1`. Expected: image disappears from the current view, EOG advances to the next image, file appears in `/tmp/sort-test/keep/`.
2. **Second bucket:** On the now-current image, press `2`. Expected: same behaviour, file in `/tmp/sort-test/discard/`.
3. **Last image:** Navigate to the last image in the folder, press `1`. Expected: file moves to `keep/`, EOG shows the window in whatever state it uses for "no images left" — no crash.
4. **Unmapped key:** Press `3` (not in config). Expected: nothing happens.

- [ ] **Step 7: Commit**

```bash
git add eog_photo_sort.py
git commit -m "feat: implement move handler and EOG action wiring"
```

---

### Task 4: README

**Files:**
- Create: `README.md`

- [ ] **Step 1: Write README.md**

Create `README.md` in the repo root:

```markdown
# eog-photo-sort

A plugin for [Eye of GNOME](https://wiki.gnome.org/Apps/EyeOfGnome) that lets
you sort images into subdirectories with a single keypress. Each key is mapped
to a subfolder name; pressing it moves the current image into that subfolder
(relative to the image's own directory) and automatically advances to the next
image.

## Requirements

- Eye of GNOME (eog) 3.8 or later
- Python 3 with PyGObject (`python3-gi` on Debian/Ubuntu)

## Installation

1. Copy the two plugin files into your EOG plugins directory:

   ```bash
   mkdir -p ~/.local/share/eog/plugins
   cp eog_photo_sort.plugin eog_photo_sort.py ~/.local/share/eog/plugins/
   ```

2. Open EOG and go to **Edit → Preferences → Plugins**.

3. Tick **Photo Sort** to enable it.

## Configuration

Create `~/.config/eog/sort-plugin.json` with a JSON object mapping keys to
subfolder names:

```bash
mkdir -p ~/.config/eog
cat > ~/.config/eog/sort-plugin.json << 'EOF'
{
  "1": "keep",
  "2": "discard",
  "3": "maybe"
}
EOF
```

- **Keys** use GTK accelerator string syntax:
  - `"1"` — digit 1
  - `"a"` — the A key
  - `"F2"` — the F2 function key
  - `"<Shift>s"` — Shift+S
- **Values** are subfolder names. They must not contain `/` and must be unique
  across all entries.

Subfolders are created automatically inside the image's own directory when
first used.

## Reloading the config

The config is read once when the plugin activates. After editing the JSON file:

1. Open EOG → **Edit → Preferences → Plugins**
2. Untick **Photo Sort**, then tick it again

Or restart EOG.

## Running tests

```bash
python -m pytest tests/ -v
```
```

- [ ] **Step 2: Commit**

```bash
git add README.md
git commit -m "docs: add README with installation and config instructions"
```
