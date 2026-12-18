"""照片来源路径及导入、移除按钮。"""
from __future__ import annotations

import os

from app.qt.QtCore import QDir
from app.qt.QtWidgets import QFileDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget


def path_key(path: str) -> str:
    return os.path.normcase(os.path.abspath(path))


class FileBrowser(QWidget):
    def __init__(self, last_folder):
        super().__init__()
        self._folder = ""
        self.setObjectName("leftPanel")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        heading_row = QHBoxLayout()
        heading = QLabel("照片文件夹")
        heading.setObjectName("panelHeading")
        heading_row.addWidget(heading, 1)
        self.change_button = QPushButton("更改")
        self.change_button.setObjectName("secondaryButton")
        self.change_button.clicked.connect(self._choose_folder)
        heading_row.addWidget(self.change_button)
        layout.addLayout(heading_row)
        self.path_edit = QLineEdit()
        self.path_edit.setAccessibleName("照片文件夹路径")
        self.path_edit.setPlaceholderText("输入照片所在的文件夹路径")
        self.path_edit.editingFinished.connect(self._apply_path_edit)
        layout.addWidget(self.path_edit)
        self.message = QLabel()
        self.message.setObjectName("helperText")
        self.message.setWordWrap(True)
        self.message.hide()
        layout.addWidget(self.message)
        layout.addStretch(1)
        row = QHBoxLayout()
        self.add_button = QPushButton("导入")
        self.add_button.setObjectName("secondaryButton")
        self.add_button.setToolTip("选择照片并导入")
        self.delete_button = QPushButton("删除选中")
        self.delete_button.setObjectName("dangerButton")
        self.delete_button.setToolTip("从项目中移除底部预览条选中的照片，可撤销")
        row.addWidget(self.add_button)
        row.addWidget(self.delete_button)
        layout.addLayout(row)
        if isinstance(last_folder, str) and last_folder:
            self.set_folder(last_folder)

    def current_folder(self) -> str:
        self._apply_path_edit()
        return self._folder

    def _choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "设置照片文件夹", self.current_folder())
        if folder:
            self.set_folder(folder)

    def _apply_path_edit(self):
        if self.path_edit.isModified():
            self.set_folder(self.path_edit.text().strip().strip('"'))

    def set_folder(self, path):
        folder = os.path.abspath(os.path.expanduser(path)) if path else ""
        if folder and not os.path.isdir(folder):
            self.path_edit.setText(path)
            self.message.setText("文件夹不存在或无法访问，请重新输入路径。")
            self.message.show()
            return
        self._folder = folder
        self.path_edit.setText(QDir.toNativeSeparators(folder))
        self.path_edit.setToolTip(self.path_edit.text())
        self.message.hide()
