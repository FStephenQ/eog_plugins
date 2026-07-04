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
