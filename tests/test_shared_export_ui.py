import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from app.models import PhotoItem
from app.shared_export_dialog import SharedExportDialog
from app.qt.QtWidgets import QApplication, QMessageBox
from main import MainWindow


class SharedExportUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        with patch('main.load_presets', return_value={}):
            self.window = MainWindow()

    def tearDown(self):
        with patch.object(self.window, '_save_last_session'):
            self.window.close()
        self.window.deleteLater()
        self.app.processEvents()

    def test_shared_path_is_independent_and_forces_size_folders(self):
        with tempfile.TemporaryDirectory() as directory:
            w = self.window
            w.templates[0].selected = True
            w.photos = [PhotoItem(str(Path(directory) / 'photo.jpg'))]
            w.output_edit.setText('ordinary-output')
            w.shared_output_edit.setText(directory)
            w.subfolder_check.setChecked(False)
            with patch.object(w, '_confirm_export') as confirm:
                w.start_export(shared=True)
                w._destination_worker.wait(5000)
                self.app.processEvents()
                settings = confirm.call_args.args[2]
                self.assertTrue(settings.shared_export)
                self.assertTrue(settings.subfolders)
                self.assertEqual(Path(settings.output_folder), Path(directory))
                self.assertEqual(w.output_edit.text(), 'ordinary-output')
                w.start_export()
                settings = confirm.call_args.args[2]
                self.assertFalse(settings.shared_export)
                self.assertFalse(settings.subfolders)
                self.assertEqual(settings.output_folder, 'ordinary-output')

    def test_completion_copies_only_shared_path(self):
        w = self.window
        w.progress = Mock()
        w.worker = Mock()
        with patch('main.QApplication.clipboard') as clipboard, patch('main.QMessageBox.question', return_value=QMessageBox.StandardButton.No):
            w.worker.settings.shared_export = False
            w._on_export_completed('ordinary-output')
            clipboard.assert_not_called()
            w.worker.settings.shared_export = True
            w._on_export_completed('shared-output')
            clipboard.return_value.setText.assert_called_once_with('shared-output')
        w.worker = None

    def test_space_tolerant_sku_match_reaches_confirmation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'Demo 75').mkdir()
            w = self.window
            w.templates[0].selected = True
            w.photos = [PhotoItem(str(root / 'photo.jpg'))]
            w.shared_output_edit.setText(directory)
            w.sku_combo.setEditText('Demo75')
            with patch.object(w, '_confirm_export') as confirm:
                w.start_export(shared=True)
                self.assertTrue(w._destination_worker.wait(5000))
                self.app.processEvents()
                settings = confirm.call_args.args[2]
            destination = Path(settings.output_folder)
            self.assertEqual(destination.parent.parent, root / 'Demo 75')
            dialog = SharedExportDialog(str(destination), True, settings.product, 1, 1, '1.jpg', w)
            self.assertTrue(dialog.topic_edit.isEnabled())
            dialog.topic_edit.setText('桌搭')
            self.assertEqual(Path(dialog.output_folder).parent.parent, root / 'Demo 75')

    def test_ambiguous_sku_stops_before_confirmation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ('Demo 75', 'Demo  75'):
                (root / name).mkdir()
            w = self.window
            w.templates[0].selected = True
            w.photos = [PhotoItem(str(root / 'photo.jpg'))]
            w.shared_output_edit.setText(directory)
            w.sku_combo.setEditText('Demo75')
            with patch.object(w, '_confirm_export') as confirm, patch.object(w, '_error') as error:
                w.start_export(shared=True)
                self.assertTrue(w._destination_worker.wait(5000))
                self.app.processEvents()
                confirm.assert_not_called()
                error.assert_called_once()
                self.assertIn('Demo 75', error.call_args.args[1])
                self.assertIn('Demo  75', error.call_args.args[1])
            self.assertIsNone(w._pending_shared_export)
            self.assertIsNone(w.worker)

    def test_topic_preview_validation_and_clear(self):
        base = Path('share') / 'SKU' / '图片' / '26-11-5'
        dialog = SharedExportDialog(str(base), True, 'SKU', 2, 2, 'SKU 1.jpg', self.window)
        dialog.topic_edit.setText(' 万圣节桌搭 ')
        self.assertEqual(Path(dialog.output_folder), base.with_name('26-11-5 万圣节桌搭'))
        self.assertEqual(dialog.path_label.text(), dialog.output_folder)
        dialog.topic_edit.setText('../other')
        self.assertFalse(dialog.export_button.isEnabled())
        self.assertEqual(Path(dialog.output_folder), base)
        dialog.topic_edit.clear()
        self.assertTrue(dialog.export_button.isEnabled())
        self.assertEqual(Path(dialog.output_folder), base)

    def test_unmatched_sku_cannot_add_topic(self):
        dialog = SharedExportDialog('share', False, '', 1, 1, '1.jpg', self.window)
        self.assertFalse(dialog.topic_edit.isEnabled())
        dialog.topic_edit.setText('主题')
        self.assertEqual(Path(dialog.output_folder), Path('share'))
