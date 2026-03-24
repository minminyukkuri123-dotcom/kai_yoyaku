"""
状態管理モジュール

state.json の読み書きを行う。
施設名 → 月 → 空席日リスト の構造で管理する。
"""

import json
import logging
from pathlib import Path
from typing import Any

from app.config import STATE_FILE

logger = logging.getLogger("kaitabi")

# 状態データの型: { "施設名": { "YYYY-MM": ["日", ...] } }
StateData = dict[str, dict[str, list[str]]]


def load_state() -> StateData:
    """
    state.json を読み込んで返す。
    ファイルが存在しない場合や破損している場合は空辞書を返す。
    """
    try:
        if not STATE_FILE.exists():
            logger.info("state.json が存在しません（初回実行）")
            return {}
    except (PermissionError, OSError):
        logger.warning("state.json のアクセスに権限がありません。空状態として扱います。")
        return {}

    try:
        text = STATE_FILE.read_text(encoding="utf-8")
        data = json.loads(text)
        if not isinstance(data, dict):
            logger.warning("state.json の形式が不正です。空状態として扱います。")
            return {}
        logger.info("state.json を読み込みました")
        return data
    except json.JSONDecodeError as e:
        logger.error(f"state.json のJSON解析に失敗しました: {e}")
        return {}
    except Exception as e:
        logger.error(f"state.json の読み込みに失敗しました: {e}")
        return {}


def save_state(data: StateData) -> None:
    """
    state.json に状態データを保存する。
    UTF-8で整形して書き込む。
    """
    text = json.dumps(data, ensure_ascii=False, indent=2)
    try:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        STATE_FILE.write_text(text, encoding="utf-8")
        logger.info("state.json を保存しました")
    except (PermissionError, OSError):
        # 権限エラー時は /tmp にフォールバック
        fallback = Path("/tmp/kaitabi-state.json")
        fallback.write_text(text, encoding="utf-8")
        logger.warning(f"state.json の保存に権限がないため {fallback} に保存しました")
    except Exception as e:
        logger.error(f"state.json の保存に失敗しました: {e}")
        raise


def is_first_run() -> bool:
    """初回実行（state.json が存在しない）かどうかを判定する。"""
    return not STATE_FILE.exists()


def compute_new_dates(
    previous: StateData,
    current: StateData,
) -> dict[str, dict[str, list[str]]]:
    """
    前回と今回の状態を比較し、新しく空いた日付のみを抽出する。

    戻り値: { "施設名": { "YYYY-MM": ["新しく空いた日", ...] } }
    空の施設・月はキーごと省略される。
    """
    new_dates: dict[str, dict[str, list[str]]] = {}

    for hotel, months in current.items():
        for month, dates in months.items():
            current_set = set(dates)
            previous_set = set(previous.get(hotel, {}).get(month, []))
            diff = sorted(current_set - previous_set, key=lambda d: int(d))

            if diff:
                if hotel not in new_dates:
                    new_dates[hotel] = {}
                new_dates[hotel][month] = diff

    return new_dates
