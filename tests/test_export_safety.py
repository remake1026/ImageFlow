import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import Mock, patch

from PIL import Image

from app.exporter import ExportJob, ExportWorker, shared_export_folder
from app.models import ExportSettings, PhotoItem, SizeTemplate


class ExportSafetyTests(unittest.TestCase):
    def test_shared_export_uses_existing_sku_and_date(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "SKU-1").mkdir()
            destination = shared_export_folder(directory, "SKU-1", date(2026, 11, 4))
            self.assertEqual(destination, root / "SKU-1" / "图片" / "26-11-4")
            self.assertEqual(shared_export_folder(directory, "sku-1", date(2026, 11, 4)), destination)
            for sku in ("", "missing"):
                self.assertEqual(shared_export_folder(directory, sku), root)
            for sku in ("..", "../SKU-1"):
                with self.subTest(sku=sku), self.assertRaises(ValueError):
                    shared_export_folder(directory, sku)

    def test_shared_sku_ignores_spaces_case_and_character_width(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "Demo 75").mkdir()
            expected = root / "Demo 75" / "图片" / "26-11-26"
            for sku in ("Demo75", " demo  75 ", "DEMO75", "Demo\u300075", "Ｄｅｍｏ７５", "Demo\u00a075",
                        "Demo-75", "Demo_75", "Ｄｅｍｏ－７５", "Ｄｅｍｏ＿７５", "demo -_ 75"):
                with self.subTest(sku=sku):
                    self.assertEqual(shared_export_folder(directory, sku, date(2026, 11, 26)), expected)
            self.assertEqual(list(root.iterdir()), [root / "Demo 75"])

    def test_shared_sku_normalizes_existing_folder_name(self):
        for folder_name in ("Demo75", "Demo  75", "Demo\u300075", "Demo\u00a075", "ＤＥＭＯ７５",
                            "Demo-75", "Demo_75", "Ｄｅｍｏ－７５", "Ｄｅｍｏ＿７５"):
            with self.subTest(folder=folder_name), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                (root / folder_name).mkdir()
                expected = root / folder_name / "图片" / "26-11-26"
                for sku in ("Demo75", "Demo 75", "Demo-75", "Demo_75"):
                    with self.subTest(sku=sku):
                        self.assertEqual(shared_export_folder(directory, sku, date(2026, 11, 26)), expected)

    def test_shared_sku_exact_match_takes_priority(self):
        for names in (("Demo 75", "Demo75"), ("Demo75", "Demo 75"),
                      ("Demo-75", "Demo_75", "Demo75"), ("Demo75", "Demo_75", "Demo-75")):
            with self.subTest(names=names), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                for name in names:
                    (root / name).mkdir()
                for sku in names:
                    expected = root / sku / "图片" / "26-11-26"
                    self.assertEqual(shared_export_folder(directory, sku, date(2026, 11, 26)), expected)

    def test_shared_sku_ambiguous_matches_stop_export(self):
        for names in (("Demo 75", "Demo  75"), ("Demo-75", "Demo_75")):
            with self.subTest(names=names), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                for name in names:
                    (root / name).mkdir()
                with self.assertRaises(ValueError) as caught:
                    shared_export_folder(directory, "Demo75")
                for name in names:
                    self.assertIn(name, str(caught.exception))
                self.assertEqual(len(list(root.iterdir())), 2)

    def test_shared_sku_does_not_guess_other_models_or_search_nested_folders(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("Demo 750", "Demo75 Pro", "Demo-750", "Demo_75_Pro", "Demo7",
                         "Demo-75-V2", "Demo_75_Plus", "Other/Demo75"):
                (root / name).mkdir(parents=True)
            (root / "Demo 75").write_text("not a directory")
            for sku in ("Demo75", "Demo-75", "Demo_75", "", "\u3000\u00a0", "- _"):
                with self.subTest(sku=sku):
                    self.assertEqual(shared_export_folder(directory, sku), root)

    def test_shared_sku_match_access_errors_do_not_fall_back(self):
        with patch('app.exporter.os.scandir') as scandir:
            entry = Mock()
            entry.name = "Demo 75"
            entry.is_dir.side_effect = PermissionError("access denied")
            scandir.return_value.__enter__.return_value = [entry]
            with self.assertRaises(PermissionError):
                shared_export_folder("share", "Demo75")

    def test_shared_access_errors_do_not_fall_back(self):
        with patch('app.exporter.os.scandir', side_effect=PermissionError("access denied")):
            with self.assertRaises(PermissionError):
                shared_export_folder("share", "sku")
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(FileNotFoundError):
                shared_export_folder(str(Path(directory) / "missing"), "sku")

    def test_shared_outputs_and_same_day_reuse(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "photo.jpg"
            Image.new("RGB", (20, 20), "red").save(source)
            original = source.read_bytes()
            (root / "SKU-1").mkdir()
            (root / "Demo 75").mkdir()
            template = SizeTemplate("square", "1:1", 10, 10)
            for sku, topic in (("SKU-1", ""), ("SKU-1", "万圣节桌搭"), ("Demo75", "空格匹配"),
                               ("Demo-75", "横杠匹配"), ("Demo_75", "下划线匹配"), ("missing", "")):
                destination = shared_export_folder(directory, sku, date(2026, 11, 5))
                if topic:
                    destination = destination.with_name(destination.name + " " + topic)
                settings = ExportSettings(output_folder=str(destination), shared_folder=directory,
                                          shared_export=True, subfolders=True)
                for _ in range(2):
                    worker = ExportWorker([ExportJob(PhotoItem(str(source)), template, 1)], "", settings)
                    errors, completed = [], []
                    worker.failed.connect(errors.append)
                    worker.completed.connect(completed.append)
                    worker.run()
                    self.assertEqual(errors, [])
                    self.assertEqual(completed, [str(destination)])
                folder = destination / template.folder_name
                self.assertTrue((folder / "photo.jpg").is_file())
                self.assertTrue((folder / "photo_2.jpg").is_file())
            self.assertEqual(source.read_bytes(), original)
            for topic in ("空格匹配", "横杠匹配", "下划线匹配"):
                self.assertTrue((root / "Demo 75" / "图片" / f"26-11-5 {topic}" / template.folder_name / "photo.jpg").is_file())
            for sku in ("Demo75", "Demo-75", "Demo_75"):
                self.assertFalse((root / sku).exists())

    def test_shared_export_does_not_recreate_missing_sku(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "missing" / "图片" / "26-11-4"
            worker = ExportWorker([], "", ExportSettings(output_folder=str(destination), shared_export=True))
            errors = []
            worker.failed.connect(errors.append)
            worker.run()
            self.assertTrue(errors)
            self.assertFalse(destination.exists())

    def test_overwrite_does_not_replace_source_or_another_output(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "photo.jpg"
            Image.new("RGB", (20, 20), "red").save(source)
            original = source.read_bytes()
            photo = PhotoItem(str(source))
            templates = [SizeTemplate("a", "1:1", 10, 10), SizeTemplate("b", "2:1", 20, 10)]
            settings = ExportSettings(output_folder=directory, image_format="JPG", brand="",
                                      start_sequence=None, subfolders=False, overwrite=True)
            worker = ExportWorker([ExportJob(photo, template, 1) for template in templates], "", settings)
            errors = []
            worker.failed.connect(errors.append)
            worker.run()
            self.assertEqual(errors, [])
            self.assertEqual(source.read_bytes(), original)
            self.assertTrue((Path(directory) / "photo_2.jpg").is_file())
            self.assertTrue((Path(directory) / "photo_3.jpg").is_file())


if __name__ == "__main__":
    unittest.main()
