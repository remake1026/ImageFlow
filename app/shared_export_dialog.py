"""统一导出确认界面；共享导出的拍摄主题只改变日期文件夹名。"""
from pathlib import Path
import re

from app.qt.QtCore import Qt
from app.qt.QtWidgets import QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout


class SharedExportDialog(QDialog):
    def __init__(self, folder: str, matched: bool, sku: str,
                 photo_count: int, file_count: int, preview: str, parent=None,
                 *, shared: bool = True, subfolders: bool = True) -> None:
        super().__init__(parent)
        self.setWindowTitle("确认共享导出" if shared else "确认本地导出")
        self.setMinimumSize(540, 406)
        self.base_folder = Path(folder)
        self.output_folder = folder
        self.matched = shared and matched
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        def label(text: str) -> QLabel:
            widget = QLabel(text)
            widget.setTextFormat(Qt.TextFormat.PlainText)
            widget.setWordWrap(True)
            layout.addWidget(widget)
            return widget

        label(f"将导出 {file_count} 个文件（共 {photo_count} 张照片）")
        if shared and not matched:
            warning_row = QHBoxLayout()
            warning_row.setSpacing(8)
            warning_icon = QLabel("!")
            warning_icon.setAccessibleName("提示")
            warning_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
            warning_icon.setFixedSize(20, 20)
            warning_icon.setStyleSheet(
                "color: #E8B84F; border: 2px solid #E8B84F; border-radius: 10px;"
                "font-size: 14px; font-weight: 700; padding: 0px;"
            )
            warning_text = QLabel("未找到同名 SKU 文件夹，将直接导出到共享目录，不建立日期和主题文件夹。")
            warning_text.setWordWrap(True)
            warning_text.setStyleSheet("color: #E8B84F;")
            warning_row.addWidget(warning_icon, 0, Qt.AlignmentFlag.AlignTop)
            warning_row.addWidget(warning_text, 1)
            layout.addLayout(warning_row)
        if shared:
            label("拍摄主题（可选）")
        self.topic_edit = QLineEdit(self)
        self.topic_edit.setMaxLength(100)
        self.topic_edit.setPlaceholderText("例如：万圣节桌搭；留空则只使用日期")
        self.topic_edit.setEnabled(self.matched)
        self.topic_edit.setVisible(shared)
        if shared:
            layout.addWidget(self.topic_edit)
        label("输出位置（按尺寸建立子文件夹）：" if subfolders else "输出位置：")
        self.path_label = label(folder)
        self.path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.error_label = label("")
        self.error_label.hide()
        label("文件名预览：\n" + preview)
        layout.addStretch()
        row = QHBoxLayout()
        row.setContentsMargins(0, 8, 0, 0)
        row.setSpacing(12)
        row.addStretch()
        cancel = QPushButton("取消")
        cancel.setObjectName("secondaryButton")
        cancel.clicked.connect(self.reject)
        self.export_button = QPushButton("开始导出")
        self.export_button.setObjectName("primaryButton")
        self.export_button.setDefault(True)
        self.export_button.clicked.connect(self.accept)
        for button in (cancel, self.export_button):
            button.setStyleSheet("min-width: 90px; max-width: 90px; min-height: 46px; max-height: 46px; padding: 0 12px; font-size: 14px; font-weight: 600; border-radius: 8px;")
        row.addWidget(cancel)
        row.addWidget(self.export_button)
        layout.addLayout(row)
        self.topic_edit.textChanged.connect(self._update_destination)

    def _update_destination(self) -> None:
        topic = self.topic_edit.text().strip() if self.matched else ""
        invalid = bool(re.search(r'[\\/:*?"<>|\x00-\x1f]', topic)) or topic.endswith(".")
        self.export_button.setEnabled(not invalid)
        self.error_label.setText("主题不能包含 \\ / : * ? \" < > | 等字符，也不能以句点结尾。" if invalid else "")
        self.error_label.setVisible(invalid)
        destination = self.base_folder.with_name(f"{self.base_folder.name} {topic}") if topic and not invalid else self.base_folder
        self.output_folder = str(destination)
        self.path_label.setText(self.output_folder)
