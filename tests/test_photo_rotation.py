"""Exercise photo rotation through previews, persistence and real exports."""
import copy
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageChops, ImageDraw, ImageOps
from app.qt.QtCore import QPoint, Qt
from app.qt.QtWidgets import QApplication, QDialog, QWidget
from qt_test_support import QTest

from app.detail_preview import DetailPreviewLoader, load_detail_image
from app.exporter import ExportJob, ExportWorker, OutputSizeEstimateWorker, encoded_image_size
from app.image_processor import render_image
from app.models import CropSettings, ExportSettings, PhotoItem, SizeTemplate, WatermarkSettings
from app.project_io import load_project, save_project
from main import MainWindow


class PhotoRotationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = self.root / 'photo.png'
        self.source = Image.new('RGBA', (80, 40), 'white')
        draw = ImageDraw.Draw(self.source)
        draw.rectangle((0, 0, 39, 19), fill='red')
        draw.rectangle((40, 0, 79, 19), fill='green')
        draw.rectangle((0, 20, 39, 39), fill='blue')
        draw.rectangle((40, 20, 79, 39), fill='yellow')
        self.source.save(self.path)
        self.original_bytes = self.path.read_bytes()
        self.template = SizeTemplate('original', '原图比例', 0, 0, True)

    def assert_image(self, actual, expected):
        self.assertEqual(actual.size, expected.size)
        self.assertEqual(actual.convert('RGBA').tobytes(), expected.convert('RGBA').tobytes())

    def window(self):
        with patch('main.load_presets', return_value={}), patch('main.load_product_catalog', return_value={}):
            window = MainWindow()
        def close():
            with patch.object(window, '_save_last_session'):
                window.close()
            window.deleteLater()
            self.app.processEvents()
        self.addCleanup(close)
        return window

    def import_photos(self, window):
        window.photos = [PhotoItem(str(self.path)), PhotoItem(str(self.path))]
        window.thumbnail_cache[str(self.path)] = self.source.copy()
        window.current_photo_index = 0
        window.templates[0].selected = True
        window._refresh_photo_list()
        window._refresh_all()
        window._size_estimate_timer.stop()

    def test_export_is_lossless_in_both_directions_and_keeps_source(self):
        for angle, transpose in ((90, Image.Transpose.ROTATE_270), (270, Image.Transpose.ROTATE_90), (180, Image.Transpose.ROTATE_180)):
            with self.subTest(angle=angle):
                folder = self.root / str(angle)
                settings = ExportSettings(output_folder=str(folder), image_format='PNG', subfolders=False)
                photo = PhotoItem(str(self.path), rotation=angle)
                worker = ExportWorker([ExportJob(photo, self.template, 1)], '', settings)
                errors = []
                worker.failed.connect(errors.append)
                worker.run()
                self.assertEqual(errors, [])
                with Image.open(folder / 'photo.png') as exported:
                    self.assert_image(exported, self.source.transpose(transpose))
        self.assertEqual(self.path.read_bytes(), self.original_bytes)

    def test_rotation_precedes_crop_and_watermark(self):
        mark_path = self.root / 'mark.png'
        Image.new('RGBA', (10, 10), 'magenta').save(mark_path)
        template = SizeTemplate('square', '1:1', 40, 40)
        mark = WatermarkSettings(enabled=True, size_percent=25, margin_percent=0)
        actual, _, _ = render_image(str(self.path), template, CropSettings(), str(mark_path), mark, rotation=90)
        expected = self.source.transpose(Image.Transpose.ROTATE_270).crop((0, 20, 40, 60))
        expected.paste('magenta', (30, 30, 40, 40))
        self.assert_image(actual, expected)

    def test_exif_orientation_is_applied_once_before_manual_rotation(self):
        exif = self.source.getexif()
        exif[274] = 6
        exif[315] = 'Rotation test'
        self.source.save(self.path, exif=exif)
        with Image.open(self.path) as raw:
            expected = ImageOps.exif_transpose(raw).transpose(Image.Transpose.ROTATE_270)
        actual, _, metadata = render_image(str(self.path), self.template, CropSettings(), '', WatermarkSettings(), rotation=90)
        self.assert_image(actual, expected)
        restored = Image.Exif()
        restored.load(metadata)
        self.assertNotIn(274, restored)
        self.assertEqual(restored[315], 'Rotation test')

    def test_project_roundtrip_and_legacy_default(self):
        photo = PhotoItem(str(self.path), rotation=270)
        project = self.root / 'test.imageflowproject'
        save_project(str(project), [photo], [self.template], '', ExportSettings())
        photos, _, _, _ = load_project(str(project))
        self.assertEqual(photos[0].rotation, 270)
        self.assertEqual(PhotoItem.from_dict({'path': str(self.path)}).rotation, 0)

    def test_buttons_rotate_current_photo_and_support_undo(self):
        window = self.window()
        left, right = window._photo_rotation_buttons
        self.assertFalse(left.isEnabled())
        self.assertFalse(right.isEnabled())
        self.import_photos(window)
        window.size_preview_list.item(1).setSelected(True)
        window.show()
        self.app.processEvents()
        self.assertLess(left.mapTo(window, QPoint()).x(), right.mapTo(window, QPoint()).x())
        self.assertLess(right.mapTo(window, QPoint()).x(), window.restore_composition_preview_button.mapTo(window, QPoint()).x())
        for button in (left, right):
            self.assertTrue(button.isEnabled())
            self.assertFalse(button.icon().isNull())
        other = copy.deepcopy(window.photos[1].to_dict())
        for preview in (False, True):
            window.canvas.set_result_preview(preview)
            right.click()
            self.assertEqual(window.current_photo().rotation, 90)
            self.assertEqual((window.canvas._pixmap.width(), window.canvas._pixmap.height()), (40, 80))
            self.assertEqual(window.canvas._pixmap.toImage().pixelColor(0, 0).name(), '#0000ff')
            left.click()
            self.assert_image(window._photo_thumbnail(window.current_photo()), self.source)
        self.assertEqual(window.photos[1].to_dict(), other)
        self.assertEqual(len(window.size_preview_list.selectedItems()), 2)
        for _ in range(4):
            right.click()
        self.assertEqual(window.current_photo().rotation, 0)
        self.assert_image(window._photo_thumbnail(window.current_photo()), self.source)
        left.click()
        self.assertEqual(window.current_photo().rotation, 270)
        self.assertEqual(window._session_payload()['photos'][0]['rotation'], 270)
        window.next_photo()
        self.assertEqual(window.current_photo().rotation, 0)
        window.previous_photo()
        self.assertEqual(window.current_photo().rotation, 270)
        window.undo_last_action()
        self.assertEqual(window.current_photo().rotation, 0)
        self.assertEqual(self.path.read_bytes(), self.original_bytes)

    def test_rotated_original_crop_tracks_photo_and_undo_restores_it(self):
        # A smooth gradient avoids clipping differences between Lanczos pass orders.
        self.source.putdata([(40 + x * 2, 40 + y * 4, 60 + x + y, 255) for y in range(40) for x in range(80)])
        self.source.save(self.path)
        window = self.window()
        self.import_photos(window)
        photo = window.current_photo()
        photo.crop('original').zoom = 2
        photo.crop('original').offset_x = .5
        photo.crop('original').offset_y = -.3
        before = copy.deepcopy(photo.to_dict())
        original, _, _ = render_image(photo.path, self.template, photo.crop('original'), '', WatermarkSettings())
        window._photo_rotation_buttons[1].click()
        rotated, _, _ = render_image(photo.path, self.template, photo.crop('original'), '', WatermarkSettings(), rotation=photo.rotation)
        expected = original.transpose(Image.Transpose.ROTATE_270)
        self.assertEqual(rotated.size, expected.size)
        # Lanczos horizontal/vertical pass order can differ by two levels.
        self.assertLessEqual(max(high for low, high in ImageChops.difference(rotated, expected).getextrema()), 2)
        window.undo_last_action()
        self.assertEqual(window.current_photo().to_dict(), before)

    def test_preview_dialogs_and_size_estimate_use_rotated_photo(self):
        window = self.window()
        self.import_photos(window)
        window._photo_rotation_buttons[1].click()
        expected = self.source.transpose(Image.Transpose.ROTATE_270)
        for name, method in (('main.CropPreviewDialog', window.open_crop_preview), ('main.WatermarkEditorDialog', window.open_watermark_editor)):
            with patch(name) as dialog:
                dialog.return_value.exec.return_value = QDialog.DialogCode.Rejected
                method()
                self.assert_image(dialog.call_args.args[0], expected)
        settings = ExportSettings(image_format='PNG')
        worker = OutputSizeEstimateWorker(1, str(self.path), self.template, CropSettings(), '', WatermarkSettings(), settings, rotation=90)
        estimates = []
        worker.estimated.connect(lambda request, size: estimates.append((request, size)))
        worker.run()
        self.assertEqual(estimates, [(1, encoded_image_size(expected, settings, None, None))])

    def test_detail_preview_uses_latest_rotation_during_and_after_decode(self):
        owner = QWidget()
        loader = DetailPreviewLoader(owner)
        self.addCleanup(owner.deleteLater)
        self.addCleanup(loader.shutdown)
        started, release = threading.Event(), threading.Event()
        def decode(path, max_pixels):
            started.set()
            release.wait(3)
            return load_detail_image(path, max_pixels)
        def wait_for(predicate):
            for _ in range(300):
                self.app.processEvents()
                if predicate():
                    return
                QTest.qWait(10)
            self.fail('Detail preview timed out')
        with patch('app.detail_preview.load_detail_image', side_effect=decode) as decoder:
            loader.set_source(str(self.path))
            loader.request()
            try:
                wait_for(started.is_set)
                loader.set_source(str(self.path), 90)
                loader.set_source(str(self.path), 270)
            finally:
                release.set()
            wait_for(lambda: not loader.image.isNull())
            self.assertEqual((loader.image.width(), loader.image.height()), (40, 80))
            self.assertEqual(loader.image.pixelColor(0, 0).name(), '#008000')
            loader.set_source(str(self.path), 90)
            loader.request()
            self.assertEqual(loader.image.pixelColor(0, 0).name(), '#0000ff')
            self.assertEqual(decoder.call_count, 1)
            self.assertIsNone(loader._worker)
            loader.set_source(str(self.path), 0)
            self.assertEqual((loader.image.width(), loader.image.height()), (80, 40))
            self.assertEqual(loader.image.pixelColor(0, 0).name(), '#ff0000')


if __name__ == '__main__':
    unittest.main()
