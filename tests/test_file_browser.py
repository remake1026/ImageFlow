import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from app.qt.QtCore import Qt
from app.qt.QtWidgets import QApplication, QTreeView
from qt_test_support import QTest
from main import MainWindow


class FileBrowserTests(unittest.TestCase):
    def test_change_folder_and_import_shortcuts_keep_the_preset(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            other = folder / "其他照片"
            other.mkdir()
            photos = [folder / "first.png", folder / "second.png"]
            for photo in photos:
                Image.new("RGB", (100, 64), "red").save(photo)
            third = other / "third.png"
            Image.new("RGB", (64, 100), "blue").save(third)
            with patch("main.load_presets", return_value={"browser_folder": temp}):
                window = MainWindow()
            window.show()
            browser = window.file_browser
            strip = window.size_preview_list

            def wait_for(condition):
                for _ in range(300):
                    app.processEvents()
                    if condition():
                        return
                    QTest.qWait(10)
                self.fail("Timed out waiting for import")

            def enter_path(path):
                browser.path_edit.setFocus()
                browser.path_edit.selectAll()
                browser.path_edit.insert(str(path))
                QTest.keyClick(browser.path_edit, Qt.Key.Key_Return)

            try:
                self.assertEqual(browser.findChildren(QTreeView), [])
                self.assertEqual(Path(browser.current_folder()), folder)
                self.assertEqual(browser.change_button.text(), "更改")
                with patch("app.file_browser.QFileDialog.getExistingDirectory", return_value=str(other)) as folders:
                    with patch("main.QFileDialog.getOpenFileNames") as chooser:
                        browser.change_button.click()
                        chooser.assert_not_called()
                self.assertEqual(Path(folders.call_args.args[2]), folder)
                self.assertEqual(Path(browser.current_folder()), other)
                self.assertEqual(Path(browser.path_edit.text()), other)
                self.assertEqual(strip.count(), 0)
                with patch("app.file_browser.QFileDialog.getExistingDirectory", return_value=""):
                    browser.change_button.click()
                self.assertEqual(Path(browser.current_folder()), other)

                # 在选图窗口切换到其他目录导入后，两个快捷入口仍打开预设目录。
                for target in (browser, window.canvas):
                    with patch("main.QFileDialog.getOpenFileNames", return_value=([], "")) as chooser:
                        QTest.mouseDClick(target, Qt.MouseButton.LeftButton, pos=target.rect().center())
                    self.assertEqual(Path(chooser.call_args.args[2]), other)
                with patch("main.QFileDialog.getOpenFileNames", return_value=([str(p) for p in photos], "")) as chooser:
                    browser.add_button.click()
                self.assertEqual(Path(chooser.call_args.args[2]), other)
                wait_for(lambda: window.import_worker is None and strip.count() == 2)
                self.assertEqual([photo.filename for photo in window.photos], ["first.png", "second.png"])
                self.assertFalse(strip.item(0).icon().isNull())
                self.assertEqual(browser.add_button.text(), "导入")
                self.assertEqual(browser.delete_button.text(), "删除选中")

                self.assertEqual(Path(browser.current_folder()), other)
                with patch("main.QFileDialog.getOpenFileNames", return_value=([], "")) as chooser:
                    QTest.mouseDClick(browser, Qt.MouseButton.LeftButton, pos=browser.rect().center())
                self.assertEqual(Path(chooser.call_args.args[2]), other)
                self.assertEqual(strip.count(), 2)

                enter_path(folder / "不存在")
                self.assertTrue(browser.message.isVisible())
                self.assertEqual(Path(browser.current_folder()), other)
                with patch("main.QFileDialog.getOpenFileNames", return_value=([str(third)], "")):
                    browser.add_button.click()
                wait_for(lambda: window.import_worker is None and strip.count() == 3)
                self.assertEqual(Path(browser.current_folder()), other)
                enter_path(other)
                self.assertFalse(browser.message.isVisible())
                self.assertEqual(Path(browser.path_edit.text()), other)
                with patch("main.save_presets") as save:
                    window._save_last_session()
                self.assertEqual(Path(save.call_args.args[0]["browser_folder"]), other)

                strip.setCurrentRow(2)
                browser.delete_button.click()
                self.assertEqual(strip.count(), 2)
                self.assertTrue(third.exists())
                window.undo_last_action()
                self.assertEqual(strip.count(), 3)
            finally:
                with patch.object(window, "_save_last_session"):
                    window.close()
                window.deleteLater()
                app.processEvents()
