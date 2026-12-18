import unittest
from unittest.mock import patch

from app.qt.QtCore import Qt
from app.qt.QtWidgets import QApplication
from qt_test_support import QTest
from main import MainWindow


class NamingUndoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_clear_naming_can_be_undone_with_custom_values(self):
        with patch('main.load_presets', return_value={}), patch('main.save_presets'):
            window = MainWindow()
            try:
                window.show()
                window.settings_tabs.setCurrentIndex(3)
                window.brand_edit.setText('Demo Brand')
                window.sku_combo.setEditText('Custom SKU')
                window.color_combo.setEditText('Custom Color')
                window.date_edit.setText('26-11-5')
                window.sequence_spin.setValue(7)
                window.replace_original_name_check.setChecked(True)
                preview = window.naming_preview_label.text()
                window.clear_naming_button.click()
                self.assertEqual(window.brand_edit.text(), '')
                self.assertFalse(window.replace_original_name_check.isChecked())
                window.activateWindow()
                window.clear_naming_button.setFocus()
                self.app.processEvents()
                QTest.keyClick(window.clear_naming_button, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
                self.assertEqual(window.brand_edit.text(), 'Demo Brand')
                self.assertEqual(window.sku_combo.currentText(), 'Custom SKU')
                self.assertEqual(window.color_combo.currentText(), 'Custom Color')
                self.assertEqual(window.date_edit.text(), '26-11-5')
                self.assertEqual(window.sequence_spin.value(), 7)
                self.assertTrue(window.replace_original_name_check.isChecked())
                self.assertEqual(window.naming_preview_label.text(), preview)
                self.assertEqual(window.export_settings.product, 'Custom SKU')
            finally:
                with patch.object(window, '_save_last_session'):
                    window.close()
                window.deleteLater()
                self.app.processEvents()
