import json
import os
import sys
import tempfile
import unittest
from unittest.mock import MagicMock

# Create mock classes that can be inherited from without metaclass conflicts
class MockGObjectMeta(type):
    pass

class MockGObject(metaclass=MockGObjectMeta):
    def __init__(self):
        pass

class MockEogWindowActivatable(metaclass=MockGObjectMeta):
    pass

# Mock gi.repository before importing the plugin so gi is not required
gi_mock = MagicMock()
gi_repo_mock = MagicMock()

# Set up GObject mock with proper class
gi_repo_mock.GObject = MagicMock()
gi_repo_mock.GObject.GObject = MockGObject
gi_repo_mock.GObject.property = lambda **kwargs: None

# Set up Eog mock with proper class
gi_repo_mock.Eog = MagicMock()
gi_repo_mock.Eog.WindowActivatable = MockEogWindowActivatable
gi_repo_mock.Eog.Window = MagicMock()

# Set up Gio mock
gi_repo_mock.Gio = MagicMock()

gi_mock.repository = gi_repo_mock

sys.modules['gi'] = gi_mock
sys.modules['gi.repository'] = gi_repo_mock
sys.modules['gi.repository.GObject'] = gi_repo_mock.GObject
sys.modules['gi.repository.Eog'] = gi_repo_mock.Eog
sys.modules['gi.repository.Gio'] = gi_repo_mock.Gio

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
