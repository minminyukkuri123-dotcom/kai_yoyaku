"""
カレンダーDOM解析モジュール

monitor.py が取得したカレンダーセル情報を解析し、
各日付を available / sold_out / not_bookable に分類する。
"""

import logging
from typing import Any

logger = logging.getLogger("kaitabi")

# 分類結果の型
ClassifiedDates = dict[str, list[str]]  # {"available": [...], "sold_out": [...], "not_bookable": [...]}


def classify_cell(cell: dict[str, Any]) -> str:
    """
    1つの日付セルを分類する。

    判定優先順位:
    1. haihun（ー）クラスがあれば not_bookable
    2. batu（×）クラスがあれば sold_out
    3. 上記に当てはまらず、有効な日付があれば available

    Args:
        cell: セル情報の辞書
            - day: 日付文字列（例: "23"）
            - text: セル内全テキスト
            - classes: セルのclass属性
            - has_batu: span.batu が存在するか
            - has_haihun: span.haihun が存在するか
            - has_price: 価格表示があるか
            - date_classes: div.date のclass属性

    Returns:
        "available" / "sold_out" / "not_bookable"
    """
    day = cell.get("day", "").strip()

    # 日付が取得できなければ対象外
    if not day or not day.isdigit():
        logger.debug(f"  日付なしセル: text={cell.get('text', '')!r} → not_bookable")
        return "not_bookable"

    # --- 判定1: 予約不可（ー） ---
    if cell.get("has_haihun", False):
        logger.debug(f"  {day}日: haihun検出 → not_bookable")
        return "not_bookable"

    # --- 判定2: 満室（×） ---
    if cell.get("has_batu", False):
        logger.debug(f"  {day}日: batu検出 → sold_out")
        return "sold_out"

    # --- 判定3: 空室 ---
    # 価格表示がある、または batu/haihun どちらもなければ available
    if cell.get("has_price", False):
        logger.debug(f"  {day}日: 価格表示あり → available")
        return "available"

    # batu も haihun もない場合（▲マークのみなど）
    logger.debug(f"  {day}日: batu/haihun なし → available（デフォルト）")
    return "available"


def parse_calendar_cells(
    cells: list[dict[str, Any]],
    year_month: str,
    hotel_name: str,
) -> ClassifiedDates:
    """
    カレンダーセル一覧を解析し、分類結果を返す。

    Args:
        cells: monitor.py から受け取ったセル情報リスト
        year_month: 対象年月（例: "2026-03"）
        hotel_name: 施設名（ログ用）

    Returns:
        {
            "available": ["23", "24", ...],
            "sold_out": ["2", "3", ...],
            "not_bookable": ["16", "17", ...]
        }
    """
    result: ClassifiedDates = {
        "available": [],
        "sold_out": [],
        "not_bookable": [],
    }

    logger.info(f"[{hotel_name}] {year_month} のセル解析開始（{len(cells)}セル）")

    for cell in cells:
        status = classify_cell(cell)
        day = cell.get("day", "").strip()
        if day and day.isdigit():
            result[status].append(day)

    # ソート（数値順）
    for key in result:
        result[key] = sorted(result[key], key=lambda d: int(d))

    logger.info(
        f"[{hotel_name}] {year_month} 解析結果: "
        f"空室={result['available']}, "
        f"満室={result['sold_out']}, "
        f"予約不可={result['not_bookable']}"
    )

    return result
