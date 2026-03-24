"""
ログ設定モジュール

ファイルとコンソールの両方にログを出力する。
ログファイルは data/logs/monitor_YYYYMMDD.log に日付ごとに生成される。
"""

import logging
from datetime import datetime
from pathlib import Path

from app.config import JST, LOG_DIR


def setup_logger(name: str = "kaitabi") -> logging.Logger:
    """アプリケーション用のロガーを設定して返す。"""
    logger = logging.getLogger(name)

    # 既にハンドラがあれば追加しない
    if logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG)

    # ログファイル名（日付ごと）
    today = datetime.now(JST).strftime("%Y%m%d")
    log_file = LOG_DIR / f"monitor_{today}.log"

    # ファイルハンドラ（DEBUG以上すべて記録）
    try:
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
    except (PermissionError, OSError):
        # 権限エラー時は /tmp にフォールバック
        fallback_dir = Path("/tmp/kaitabi-logs")
        fallback_dir.mkdir(parents=True, exist_ok=True)
        log_file = fallback_dir / f"monitor_{today}.log"
        file_handler = logging.FileHandler(log_file, encoding="utf-8")

    file_handler.setLevel(logging.DEBUG)

    # コンソールハンドラ（INFO以上を表示）
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)

    # フォーマット
    formatter = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    file_handler.setFormatter(formatter)
    console_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    return logger
