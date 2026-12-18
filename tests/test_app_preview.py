"""Exercise thumbnail hit testing after the empty startup items have been laid out."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from PIL import Image

from app.models import PhotoItem
from app.qt.QtCore import QEvent, QPoint, Qt
from app.qt.QtGui import QHelpEvent
from app.qt.QtWidgets import QApplication, QDialog, QToolTip
from main import ThumbnailToolTipFilter, MainWindow, _load_stylesheet
from qt_test_support import QTest


class PreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.tooltip_filter = ThumbnailToolTipFilter(cls.app)
        cls.app.installEventFilter(cls.tooltip_filter)
        cls.addClassCleanup(cls.app.removeEventFilter, cls.tooltip_filter)
        cls.app.setStyle("Fusion")
        cls.app.setStyleSheet(_load_stylesheet())

    def setUp(self):
        with patch("main.load_presets", return_value={}):
            self.window = MainWindow()
        self.strip = self.window.size_preview_list
        self.viewport = self.strip.viewport()
        self.window.photos = [PhotoItem("portrait.jpg"), PhotoItem("landscape.jpg")]
        self.window._refresh_photo_list()
        self.window.show()
        self.app.processEvents()
        for photo, size in zip(self.window.photos, [(200, 300), (400, 200)]):
            self.window._on_startup_thumbnail_ready(photo.path, Image.new("RGBA", size, "gray"))
            self.app.processEvents()
        self.window._size_estimate_timer.stop()

    def tearDown(self):
        QToolTip.hideText()
        with patch.object(self.window, "_save_last_session"):
            self.window.close()
        self.window.deleteLater()
        self.app.processEvents()

    def test_restored_thumbnails_respond_across_image_and_after_ratio_changes(self):
        for ratio in ("original", "9x16", "16x9"):
            if ratio != "original":
                self.window.set_current_template(ratio)
                self.app.processEvents()
            for row in (1, 0):
                item = self.strip.item(row)
                rect = self.strip.visualItemRect(item)
                for point in (rect.center(), rect.topLeft() + QPoint(5, 5), rect.bottomRight() - QPoint(5, 5)):
                    self.assertEqual(self.strip.itemAt(point), item, (ratio, row, point))
                QTest.mouseClick(self.viewport, Qt.MouseButton.LeftButton, pos=rect.center())
                self.assertEqual(self.window.current_photo_index, row)
                self.assertEqual(self.window._selected_photos_for_export(), [self.window.photos[row]])

    def test_hover_highlights_selected_and_unselected_photos_without_switching(self):
        # Route moves through the window, independent of the virtual screen size.
        def move_to(point):
            QTest.mouseMove(self.window.windowHandle(), self.viewport.mapTo(self.window, point))

        for row in (0, 1):
            item = self.strip.item(row)
            rect = self.strip.visualItemRect(item)
            move_to(QPoint(2, self.viewport.height() - 2))
            before = self.viewport.grab(rect).toImage()
            point = rect.center()
            move_to(point)
            self.assertNotEqual(before, self.viewport.grab(rect).toImage())
            event = QHelpEvent(QEvent.Type.ToolTip, point, self.viewport.mapToGlobal(point))
            self.app.sendEvent(self.viewport, event)
            self.assertEqual(QToolTip.text(), item.toolTip())
            self.assertIn(self.window.photos[row].filename, QToolTip.text())
            self.assertEqual(self.strip.currentRow(), 0)
            self.assertEqual(self.strip.selectedItems(), [self.strip.item(0)])

    def test_waiting_for_photo_and_deleting_last_photo_clear_previous_preview(self):
        photo = self.window.photos[1]
        thumbnail = self.window.thumbnail_cache.pop(photo.path)
        old_request = self.window._size_estimate_request
        with patch.object(self.window, "startup_worker", Mock()):
            self.strip.setCurrentRow(1)
            self.window._on_output_size_estimated(old_request, 123)
            self.assertTrue(self.window.canvas._pixmap.isNull())
            self.assertTrue(self.window._editing_status_widget.isHidden())
            self.window._on_startup_thumbnail_ready(photo.path, thumbnail)
            self.assertFalse(self.window.canvas._pixmap.isNull())
            self.assertEqual(self.window._editing_photo_label.text(), photo.filename)
        self.strip.selectAll()
        self.window.delete_selected_photos()
        self.assertTrue(self.window._editing_status_widget.isHidden())
        self.assertFalse(self.window.export_selected_button.isEnabled())

    def test_unchecked_ratio_matches_canvas_without_enabling_export(self):
        self.window.template_list.setCurrentRow(3)
        self.assertEqual(self.window.size_preview_selector.currentData(), "3x4")
        self.assertEqual(self.window.canvas._template.id, "3x4")
        self.assertFalse(self.window.current_template().selected)

    def test_recreated_size_does_not_inherit_deleted_crop(self):
        with patch("main.CustomSizeDialog") as dialog:
            dialog.return_value.exec.return_value = QDialog.DialogCode.Accepted
            dialog.return_value.values.return_value = ("Square", 800, 800)
            self.window.add_custom_template()
            old_id = self.window.current_template_id
            self.window.current_photo().crop(old_id).zoom = 2
            self.window.delete_custom_template()
            self.window.add_custom_template()
        new_id = self.window.current_template_id
        self.assertNotEqual(new_id, old_id)
        self.assertEqual(self.window.current_photo().crop(new_id).zoom, 1)

    def test_missing_files_do_not_shift_restored_photo_or_break_naming(self):
        with tempfile.TemporaryDirectory() as directory:
            paths = [Path(directory) / name for name in ("missing.jpg", "keep.jpg", "last.jpg")]
            for path in paths[1:]:
                path.touch()
            session = {"photos": [PhotoItem(str(path)).to_dict() for path in paths]}
            self.window.presets["last_session"] = session
            for index in (1, 2):
                session["current_photo_index"] = index
                self.window._restore_last_session()
                self.window._write_export_controls()
                self.assertEqual(self.window.current_photo().path, str(paths[index]))
