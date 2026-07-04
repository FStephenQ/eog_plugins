# EOG Photo Sort Plugin — Design Spec

**Date:** 2026-07-03
**Status:** Approved

## Overview

A plugin for the Eye of GNOME image viewer that lets the user sort images into
subdirectories by pressing a single key. Pressing a configured key moves the
currently viewed image into a named subfolder of its own directory, then
automatically advances to the next image.

## Goals

- Move (not copy) the current image into a subdirectory of its own parent directory
- Advance to the next image automatically after a move
- Map arbitrary keys to subfolder names via a plain JSON config file
- Zero build steps — install by copying two files

## Non-goals

- Per-directory config overrides (can be added later)
- A preferences UI inside EOG
- Absolute-path destinations
- Undo / move history

---

## File Structure

Two plugin files, installed to `~/.local/share/eog/plugins/`:

```
eog-photo-sort.plugin   ← EOG metadata descriptor
eog-photo-sort.py       ← all plugin logic
```

Config file (user-created):

```
~/.config/eog/sort-plugin.json
```

A README in the repo documents installation and config format.

---

## Configuration Format

`~/.config/eog/sort-plugin.json` is a flat JSON object mapping accelerator keys
to subfolder names:

```json
{
  "1": "keep",
  "2": "discard",
  "3": "maybe"
}
```

- **Keys** — GTK accelerator strings (e.g. `"1"`, `"a"`, `"F2"`, `"<Shift>s"`).
  Single unmodified characters are the common case.
- **Values** — subfolder names only; `/` is not allowed (enforces relative-path
  constraint); any value containing `/` is rejected at load time with a logged
  warning. Values must be unique across all entries — duplicate subfolder names
  cause a collision in action naming and the second entry is skipped with a warning.

Config is loaded once at `do_activate()`. To reload, disable and re-enable the
plugin in EOG Preferences → Plugins, or restart EOG.

---

## Core Logic

### `do_activate()`

1. Read and parse `~/.config/eog/sort-plugin.json`.
   - If the file is missing or malformed, log a warning and register no actions
     (plugin loads silently with no effect).
2. For each valid `key → subfolder` pair:
   - Create a `Gio.SimpleAction` named `sort-to-<subfolder>`.
   - Connect its `activate` signal to the move handler.
   - Add the action to the window via `window.add_action()`.
   - Register the accelerator via
     `Eog.Application.get_instance().set_accels_for_action()`.

### Move handler (on keypress)

1. Get current image via `window.get_image()` — bail silently if `None`.
2. Derive source path: `img.get_file().get_path()`.
3. Derive destination directory: `os.path.join(os.path.dirname(src), subfolder)`.
4. If image is not file-writable, log a warning and bail.
5. Create destination directory with `os.makedirs(dest_dir, exist_ok=True)`.
6. Advance EOG to the next image *before* moving:
   - `store = window.get_store()`
   - `old_pos = store.get_pos_by_image(img)`
   - `img2 = store.get_image_by_pos(old_pos + 1)`
   - `window.get_thumb_view().set_current_image(img2, True)`
7. Move the file: `shutil.move(src, dest_dir)`.
8. On any exception from steps 5–7: log the error, revert to the original image
   (do not advance), so the user sees the image is still present.

### `do_deactivate()`

- Remove all registered actions from the window.
- Clear all accelerators set by this plugin via
  `app.set_accels_for_action("win.sort-to-<subfolder>", [])`.

---

## Error Handling

| Situation | Behaviour |
|---|---|
| Config file missing | Log warning; no actions registered; plugin silently inactive |
| Config file malformed JSON | Log warning; no actions registered |
| Value contains `/` | Log warning for that entry; skip it; other entries still load |
| Image not file-writable | Log warning; do not move; do not advance |
| `shutil.move()` fails | Log error; do not advance; image remains current |
| No next image (at end of list) | Advance step is skipped; file is still moved |

---

## Installation

```bash
mkdir -p ~/.local/share/eog/plugins
cp eog-photo-sort.plugin eog-photo-sort.py ~/.local/share/eog/plugins/
```

Then in EOG: **Edit → Preferences → Plugins**, tick **Photo Sort**.

Create the config file:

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

Disable and re-enable the plugin (or restart EOG) whenever you edit the config.

---

## README requirements

The project README must document:

- What the plugin does (one paragraph)
- Installation steps (copy two files)
- Config file location and format (with example)
- How to reload config (disable/re-enable or restart EOG)
- Key naming: GTK accelerator string syntax (`"1"`, `"a"`, `"F2"`, `"<Shift>s"`, etc.)
