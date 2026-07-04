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
