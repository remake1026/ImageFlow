"""后台导出线程，UI 保持可响应且可取消。"""
from __future__ import annotations

from io import BytesIO
import re
import os
import unicodedata
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from app.qt.QtCore import QThread, Signal

from .image_processor import render_image
from .models import CropSettings, ExportSettings, PhotoItem, SizeTemplate, WatermarkSettings


@dataclass
class ExportJob:
    photo: PhotoItem
    template: SizeTemplate
    sequence: int


def safe_filename(value: str) -> str:
    value = re.sub(r'[\\/:*?"<>|]+', "_", value).strip(" ._")
    return value or "未命名"


def _sku_match_key(value: str) -> str:
    """匹配时忽略空白、横杠、下划线、大小写和全半角差异，不修改真实目录名。"""
    return "".join(unicodedata.normalize("NFKC", value).split()).replace("-", "").replace("_", "").casefold()


def shared_export_folder(root: str, sku: str, today: date | None = None) -> Path:
    """仅匹配直接子目录，原名优先；宽松匹配须唯一，访问异常交给界面。"""
    sku = sku.strip()
    if sku in (".", "..") or re.search(r'[\\/:*?"<>|\x00-\x1f]', sku) or sku.endswith((".", " ")):
        raise ValueError("请选择有效的 SKU，不能包含路径分隔符或文件夹非法字符。")
    root_path = Path(root)
    if not root:
        raise ValueError("请先选择共享根目录。")
    sku_key = _sku_match_key(sku)
    matches: list[str] = []
    with os.scandir(root_path) as entries:
        for entry in entries:
            if sku_key and _sku_match_key(entry.name) == sku_key and entry.is_dir():
                if entry.name == sku:
                    matches = [entry.name]
                    break
                matches.append(entry.name)
    if len(matches) > 1:
        names = "、".join(f"“{name}”" for name in sorted(matches))
        raise ValueError(f"SKU“{sku}”匹配到多个共享文件夹：{names}。请将 SKU 填写为目标文件夹的完整名称，或调整共享文件夹名称后重试。")
    if matches:
        day = today or date.today()
        return root_path / matches[0] / "图片" / f"{day:%y}-{day.month}-{day.day}"
    return root_path


class SharedDestinationWorker(QThread):
    ready = Signal(str)
    failed = Signal(str)

    def __init__(self, root: str, sku: str) -> None:
        super().__init__()
        self.root, self.sku = root, sku

    def run(self) -> None:
        try:
            self.ready.emit(str(shared_export_folder(self.root, self.sku)))
        except Exception as error:
            self.failed.emit(str(error))


def build_filename(settings: ExportSettings, template: SizeTemplate, sequence: int, original_filename: str) -> str:
    """根据命名开关组合导出名，绝不修改原始照片文件。"""
    del template
    if settings.replace_original_name:
        # 覆盖原名称时使用不补零的递增序号，确保批量导出不会同名。
        sequence_part = str(sequence)
        parts = [settings.brand.strip(), settings.product.strip(), settings.color.strip(), settings.date.strip(), sequence_part]
    else:
        original_name = Path(original_filename).stem
        sequence_part = str(sequence) if settings.start_sequence is not None else ""
        parts = [settings.brand.strip(), settings.product.strip(), settings.color.strip(), settings.date.strip(), sequence_part, original_name]
    return safe_filename(" ".join(part for part in parts if part))


def save_encoded_image(
    image,
    destination,
    settings: ExportSettings,
    icc: bytes | None,
    exif: bytes | None,
) -> None:
    """按当前导出设置写入文件或内存流。"""
    save_args: dict = {}
    if settings.keep_icc and icc:
        save_args["icc_profile"] = icc
    if settings.keep_exif and exif and settings.image_format in ("JPG", "WEBP"):
        save_args["exif"] = exif
    if settings.image_format == "JPG":
        image.convert("RGB").save(destination, "JPEG", quality=settings.jpg_quality, optimize=True, **save_args)
    elif settings.image_format == "PNG":
        image.save(destination, "PNG", **save_args)
    else:
        image.save(destination, "WEBP", quality=settings.jpg_quality, **save_args)


def encoded_image_size(
    image,
    settings: ExportSettings,
    icc: bytes | None,
    exif: bytes | None,
) -> int:
    """按实际导出相同编码规则写入内存，返回输出字节数。"""
    stream = BytesIO()
    save_encoded_image(image, stream, settings, icc, exif)
    return stream.tell()


class OutputSizeEstimateWorker(QThread):
    """后台编码当前照片，避免质量滑杆拖动阻塞界面。"""

    estimated = Signal(int, int)
    failed = Signal(int)

    def __init__(
        self,
        request_id: int,
        photo_path: str,
        template: SizeTemplate,
        crop: CropSettings,
        watermark_path: str,
        watermark: WatermarkSettings,
        settings: ExportSettings,
        rotation: int = 0,
    ) -> None:
        super().__init__()
        self.request_id = request_id
        self.photo_path = photo_path
        self.template = template
        self.crop = crop
        self.watermark_path = watermark_path
        self.watermark = watermark
        self.settings = settings
        self.rotation = rotation

    def run(self) -> None:
        try:
            image, icc, exif = render_image(
                self.photo_path,
                self.template,
                self.crop,
                self.watermark_path,
                self.watermark,
                self.settings.preserve_source_resolution,
                self.rotation,
            )
            self.estimated.emit(self.request_id, encoded_image_size(image, self.settings, icc, exif))
        except Exception:
            self.failed.emit(self.request_id)


class ExportWorker(QThread):
    progress = Signal(int, int, str)
    failed = Signal(str)
    completed = Signal(str)
    cancelled = Signal()

    def __init__(self, jobs: list[ExportJob], watermark_path: str, settings: ExportSettings,
                 source_paths: list[str] | None = None) -> None:
        super().__init__()
        self.jobs, self.watermark_path, self.settings = jobs, watermark_path, settings
        self.source_paths = {os.path.normcase(str(Path(path).resolve())) for path in
                             (source_paths if source_paths is not None else [job.photo.path for job in jobs])}
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def run(self) -> None:
        output_root = Path(self.settings.output_folder)
        try:
            if self.settings.shared_export:
                # 共享连接失效时不能递归创建根目录，避免写入意外的位置。
                if output_root == Path(self.settings.shared_folder):
                    if not output_root.is_dir():
                        raise ValueError(f"共享目录不存在或无法访问：{output_root}")
                else:
                    sku_folder = output_root.parent.parent
                    if not sku_folder.is_dir():
                        raise ValueError(f"SKU 文件夹不存在或无法访问：{sku_folder}")
                    output_root.parent.mkdir(exist_ok=True)
                    output_root.mkdir(exist_ok=True)
            else:
                output_root.mkdir(parents=True, exist_ok=True)
            total = len(self.jobs)
            written_paths: set[str] = set()
            for index, job in enumerate(self.jobs, start=1):
                if self._cancelled:
                    self.cancelled.emit()
                    return
                folder = output_root / job.template.folder_name if self.settings.subfolders else output_root
                folder.mkdir(exist_ok=True)
                extension = {"JPG": "jpg", "PNG": "png", "WEBP": "webp"}[self.settings.image_format]
                destination = folder / f"{build_filename(self.settings, job.template, job.sequence, job.photo.filename)}.{extension}"
                def conflicts(path: Path) -> bool:
                    key = os.path.normcase(str(path.resolve()))
                    return key in self.source_paths or key in written_paths or (path.exists() and not self.settings.overwrite)

                if conflicts(destination):
                    stem, suffix, counter = destination.stem, destination.suffix, 2
                    while conflicts(destination):
                        destination = folder / f"{stem}_{counter}{suffix}"
                        counter += 1
                image, icc, exif = render_image(
                    job.photo.path,
                    job.template,
                    job.photo.crop(job.template.id),
                    self.watermark_path,
                    job.photo.watermark(job.template.id),
                    self.settings.preserve_source_resolution,
                    job.photo.rotation,
                )
                save_encoded_image(image, destination, self.settings, icc, exif)
                written_paths.add(os.path.normcase(str(destination.resolve())))
                self.progress.emit(index, total, destination.name)
            self.completed.emit(str(output_root))
        except Exception as error:  # 导出错误交给界面以友好方式展示
            self.failed.emit(str(error))
