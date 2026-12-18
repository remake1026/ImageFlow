"""JFIF photos work through both import entry points and the export pipeline."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from app.detail_preview import load_detail_image
from app.exporter import ExportJob, ExportWorker
from app.models import ExportSettings, SizeTemplate
from app.qt.QtCore import QMimeData, QPoint, QPointF, Qt, QUrl
from app.qt.QtGui import QDragEnterEvent, QDropEvent
from app.qt.QtWidgets import QApplication
from qt_test_support import QTest
from main import MainWindow


class JfifImportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_dialog_and_drop_import_preview_and_export(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            paths = [root / f'照片{index}{suffix}'
                     for index, suffix in enumerate(('.jfif', '.JFIF', '.JfIf'), 1)]
            for path in paths:
                Image.new('RGB', (120, 80), 'red').save(path, 'JPEG')
            originals = [path.read_bytes() for path in paths]
            with patch('main.load_presets', return_value={'browser_folder': temp}), \
                    patch('main.load_product_catalog', return_value={}):
                window = MainWindow()

            def finish_import(expected_count):
                worker = window.import_worker
                self.assertIsNotNone(worker)
                self.assertTrue(worker.wait(5000))
                for _ in range(300):
                    self.app.processEvents()
                    if window.import_worker is None:
                        break
                    QTest.qWait(10)
                self.assertIsNone(window.import_worker)
                self.assertEqual(len(window.photos), expected_count)
                self.assertEqual(window.size_preview_list.count(), expected_count)

            try:
                with patch('main.QFileDialog.getOpenFileNames', return_value=([str(paths[0])], '')) as chooser:
                    window.import_photos()
                self.assertIn('*.jfif', chooser.call_args.args[3].split(';;')[0])
                finish_import(1)

                mime = QMimeData()
                mime.setUrls([QUrl.fromLocalFile(str(path)) for path in paths[1:]] +
                             [QUrl.fromLocalFile(str(root / 'ignored.txt'))])
                drag = QDragEnterEvent(QPoint(10, 10), Qt.DropAction.CopyAction, mime,
                                       Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
                window.dragEnterEvent(drag)
                self.assertTrue(drag.isAccepted())
                drop = QDropEvent(QPointF(10, 10), Qt.DropAction.CopyAction, mime,
                                  Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
                window.dropEvent(drop)
                self.assertTrue(drop.isAccepted())
                finish_import(3)
                self.assertEqual([Path(photo.path) for photo in window.photos], paths)

                for index, path in enumerate(paths):
                    self.assertFalse(window.size_preview_list.item(index).icon().isNull())
                    detail = load_detail_image(str(path))
                    self.assertEqual((detail.width(), detail.height()), (120, 80))
                    self.assertGreater(detail.pixelColor(10, 10).red(), 240)

                template = SizeTemplate('original', '原图比例', 0, 0, True)
                jobs = [ExportJob(photo, template, index) for index, photo in enumerate(window.photos, 1)]
                for image_format in ('JPG', 'PNG', 'WEBP'):
                    with self.subTest(image_format=image_format):
                        output = root / image_format
                        settings = ExportSettings(output_folder=str(output), image_format=image_format,
                                                  subfolders=False)
                        worker = ExportWorker(jobs, '', settings)
                        errors = []
                        worker.failed.connect(errors.append)
                        worker.run()
                        self.assertEqual(errors, [])
                        exports = list(output.iterdir())
                        self.assertEqual(len(exports), 3)
                        for exported in exports:
                            with Image.open(exported) as image:
                                self.assertEqual(image.size, (120, 80))
                                self.assertGreater(image.convert('RGB').getpixel((10, 10))[0], 240)
                self.assertEqual([path.read_bytes() for path in paths], originals)
            finally:
                if window.import_worker is not None:
                    window.import_worker.wait(5000)
                    self.app.processEvents()
                with patch.object(window, '_save_last_session'):
                    window.close()
                window.deleteLater()
                self.app.processEvents()
