"""Tải các file model.pt còn thiếu từ MODEL_DOWNLOAD_BASE_URL khi khởi động container."""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
import sys
import urllib.request

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("ensure_models")


def ensure_models() -> int:
    base_url = settings.MODEL_DOWNLOAD_BASE_URL.strip().rstrip("/")
    artifact_root = Path(settings.MODEL_ARTIFACT_ROOT).resolve()
    if not artifact_root.is_dir():
        logger.warning("Thư mục MODEL_ARTIFACT_ROOT không tồn tại: %s", artifact_root)
        return 0

    downloaded = 0
    for manifest_path in sorted(artifact_root.glob("*/manifest.json")):
        model_dir = manifest_path.parent
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        weights_name = manifest.get("weights", "model.pt")
        target = model_dir / weights_name
        if target.is_file() and target.stat().st_size > 0:
            continue
        if not base_url:
            logger.info("Thiếu %s nhưng chưa cấu hình MODEL_DOWNLOAD_BASE_URL, bỏ qua.", target)
            continue

        url = f"{base_url}/{model_dir.name}/{weights_name}"
        tmp = target.with_suffix(f"{target.suffix}.tmp")
        logger.info("Đang tải model %s từ %s ...", target.name, url)
        try:
            with urllib.request.urlopen(url, timeout=120) as resp, tmp.open("wb") as out:
                while chunk := resp.read(1024 * 1024):
                    out.write(chunk)
            os.replace(tmp, target)
            downloaded += 1
            logger.info("Đã tải xong %s (%.2f MB)", target, target.stat().st_size / (1024 * 1024))
        finally:
            tmp.unlink(missing_ok=True)
    return downloaded


if __name__ == "__main__":
    ensure_models()
