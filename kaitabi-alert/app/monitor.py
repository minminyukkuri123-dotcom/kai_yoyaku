"""
監視モジュール

Playwrightでヘッドレスブラウザを起動し、予約ページのカレンダーDOMを取得する。
日付セルをクリックせず、DOM情報のみを収集する。

DOM構造:
  div.calendar-set
    ├── div.c-calendar (月1: 例 2026年3月)
    │   ├── 月ラベルテキスト
    │   └── div.calender-cell (×31)
    └── div.c-calendar (月2: 例 2026年4月)
        ├── 月ラベルテキスト
        └── div.calender-cell (×30)
"""

import logging
import re
import time
from typing import Any

from playwright.sync_api import (
    Browser,
    BrowserContext,
    ElementHandle,
    Page,
    sync_playwright,
)

from app.config import (
    CALENDAR_WAIT_MS,
    GUEST_0_6,
    GUEST_4_6,
    GUEST_7_11,
    GUEST_ADULTS,
    MAX_RETRIES,
    NAVIGATION_WAIT_MS,
    PAGE_TIMEOUT_MS,
    RETRY_WAIT_SECONDS,
    SELECTOR_CALENDAR_CELL,
    SELECTOR_CALENDAR_CONTAINER,
    SELECTOR_DATE,
    SELECTOR_DROPDOWN_ACTIVATOR,
    SELECTOR_DROPDOWN_CHOICE,
    SELECTOR_GUEST_DROPDOWNS,
    SELECTOR_NOT_BOOKABLE,
    SELECTOR_PRICE,
    SELECTOR_SOLD_OUT,
)

logger = logging.getLogger("kaitabi")

# 各月カレンダーのセレクタ
SELECTOR_MONTH_CALENDAR = "div.c-calendar"


def _extract_year_month_from_element(calendar_el: ElementHandle) -> str:
    """
    個別の c-calendar 要素から年月テキストを取得する。
    例: "2026年 3月" → "2026-03"
    """
    try:
        text = calendar_el.inner_text()
        match = re.search(r"(\d{4})\s*年\s*(\d{1,2})\s*月", text)
        if match:
            year = match.group(1)
            month = match.group(2).zfill(2)
            return f"{year}-{month}"

        logger.warning(f"年月テキストの解析に失敗: {text[:100]}")
        return "不明"
    except Exception as e:
        logger.error(f"年月取得エラー: {e}")
        return "不明"


def _set_guest_dropdown(page: Page, dropdown_index: int, desired_value: int) -> None:
    """
    ゲスト数ドロップダウンを設定する。

    Args:
        page: Playwright Page
        dropdown_index: ドロップダウンのインデックス（0=大人, 1=7-11歳, 2=4-6歳, 3=添寝0-6歳）
        desired_value: 設定したい値
    """
    try:
        dropdowns = page.query_selector_all(SELECTOR_GUEST_DROPDOWNS)
        if dropdown_index >= len(dropdowns):
            logger.warning(f"ドロップダウン[{dropdown_index}]が見つかりません")
            return

        dropdown = dropdowns[dropdown_index]

        activator = dropdown.query_selector(SELECTOR_DROPDOWN_ACTIVATOR)
        if not activator:
            logger.warning(f"ドロップダウン[{dropdown_index}]のボタンが見つかりません")
            return

        current_text = activator.inner_text().strip()
        if current_text == str(desired_value):
            logger.debug(f"ドロップダウン[{dropdown_index}] は既に {desired_value} です")
            return

        # ドロップダウンを開く
        activator.click()
        page.wait_for_timeout(500)

        # 選択肢から目的の値を選ぶ
        choices = dropdown.query_selector_all(SELECTOR_DROPDOWN_CHOICE)
        for choice in choices:
            if choice.inner_text().strip() == str(desired_value):
                choice.click()
                page.wait_for_timeout(500)
                logger.info(
                    f"ドロップダウン[{dropdown_index}] を {desired_value} に設定しました"
                )
                return

        logger.warning(
            f"ドロップダウン[{dropdown_index}]で値 {desired_value} が見つかりません"
        )

    except Exception as e:
        logger.error(f"ドロップダウン設定エラー[{dropdown_index}]: {e}")


def _ensure_guest_settings(page: Page) -> None:
    """人数条件を確認し、必要であれば設定する。"""
    logger.info("人数条件を確認中...")

    desired = [GUEST_ADULTS, GUEST_7_11, GUEST_4_6, GUEST_0_6]
    labels = ["大人", "7-11歳", "4-6歳", "添寝/0-6歳"]

    for i, (value, label) in enumerate(zip(desired, labels)):
        _set_guest_dropdown(page, i, value)
        logger.debug(f"  {label}: {value}")

    # 設定変更後、カレンダーの再読み込みを待つ
    page.wait_for_timeout(NAVIGATION_WAIT_MS)
    logger.info("人数条件の設定完了")


def _collect_cells_from_calendar(
    calendar_el: ElementHandle,
) -> list[dict[str, Any]]:
    """
    1つの c-calendar 要素内のすべての日付セルからDOM情報を収集する。
    クリックは一切行わない。

    Args:
        calendar_el: div.c-calendar の ElementHandle

    Returns:
        セル情報の辞書リスト
    """
    cells_data: list[dict[str, Any]] = []

    cells = calendar_el.query_selector_all(SELECTOR_CALENDAR_CELL)

    for cell in cells:
        try:
            # セル全体のテキスト
            text = cell.inner_text().strip()

            # class属性
            classes = cell.get_attribute("class") or ""

            # aria-disabled
            aria_disabled = cell.get_attribute("aria-disabled")

            # disabled属性
            disabled = cell.get_attribute("disabled") is not None

            # data-*属性
            dataset = {}
            for attr_name in ["data-date", "data-day", "data-month", "data-year",
                              "data-status", "data-available"]:
                val = cell.get_attribute(attr_name)
                if val is not None:
                    dataset[attr_name] = val

            # 日付（div.date の中身）
            date_el = cell.query_selector(SELECTOR_DATE)
            day = date_el.inner_text().strip() if date_el else ""
            date_classes = date_el.get_attribute("class") or "" if date_el else ""

            # 満室マーク（span.batu）の有無
            has_batu = cell.query_selector(SELECTOR_SOLD_OUT) is not None

            # 予約不可マーク（span.haihun）の有無
            has_haihun = cell.query_selector(SELECTOR_NOT_BOOKABLE) is not None

            # 価格表示の有無
            has_price = cell.query_selector(SELECTOR_PRICE) is not None

            # 表示状態
            visible = cell.is_visible()

            cells_data.append({
                "day": day,
                "text": text,
                "classes": classes,
                "date_classes": date_classes,
                "aria_disabled": aria_disabled,
                "disabled": disabled,
                "dataset": dataset,
                "has_batu": has_batu,
                "has_haihun": has_haihun,
                "has_price": has_price,
                "visible": visible,
            })

        except Exception as e:
            logger.debug(f"セル情報の取得でエラー: {e}")
            continue

    return cells_data


def _close_popup_if_exists(page: Page) -> str:
    """
    満室ポップアップなどが表示されていたら閉じる。
    「OK」ボタンがあればクリックする。
    メッセージがあればテキストを返す。
    """
    msg = ""
    try:
        ok_button = page.query_selector("button:has-text('OK')")
        if ok_button and ok_button.is_visible():
            msg = ok_button.evaluate('el => { let root = el.closest("[role=\\"dialog\\"]") || el.closest(".v-dialog") || el.parentElement.parentElement; return root ? root.innerText : "" }')
            if msg:
                msg = msg.replace('OK', '').strip()
            ok_button.click()
            page.wait_for_timeout(500)
            logger.debug(f"ポップアップを閉じました: {msg}")
    except Exception:
        pass
    return msg


def monitor_hotel(
    hotel_name: str,
    url: str,
) -> tuple[dict[str, list[str]] | None, str]:
    """
    1施設の予約ページを開き、カレンダー情報を取得する。
    複数月のカレンダーが表示されている場合、すべての月を取得する。

    Args:
        hotel_name: 施設名
        url: 予約ページURL

    Returns:
        ({ "YYYY-MM": ["空席日", ...], ... }, エラー理由) または失敗時 (None, エラー理由)
    """
    logger.info(f"========== [{hotel_name}] 監視開始 ==========")
    logger.info(f"URL: {url}")

    last_error = ""
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            logger.info(f"試行 {attempt}/{MAX_RETRIES}")
            result, err_msg = _monitor_with_playwright(hotel_name, url)
            if result is not None:
                return result, ""
            last_error = err_msg or "理由不明"
        except Exception as e:
            logger.error(f"[{hotel_name}] 試行 {attempt}/{MAX_RETRIES} で例外: {e}")
            last_error = f"例外: {str(e)}"
            if attempt < MAX_RETRIES:
                logger.info(f"{RETRY_WAIT_SECONDS}秒後にリトライします...")
                time.sleep(RETRY_WAIT_SECONDS)

    logger.error(f"[{hotel_name}] {MAX_RETRIES}回すべて失敗しました")
    return None, last_error


def _monitor_with_playwright(
    hotel_name: str,
    url: str,
) -> tuple[dict[str, list[str]] | None, str]:
    """
    Playwrightの起動からページアクセス、DOM取得、パース、終了まで。
    div.c-calendar ごとに月を分けてセルを取得する。
    """
    from app.parser import parse_calendar_cells

    with sync_playwright() as pw:
        browser: Browser = pw.chromium.launch(headless=True)
        context: BrowserContext = browser.new_context(
            locale="ja-JP",
            timezone_id="Asia/Tokyo",
            viewport={"width": 1280, "height": 900},
        )
        page: Page = context.new_page()

        try:
            # ページアクセス
            logger.info(f"[{hotel_name}] ページアクセス中...")
            page.goto(url, timeout=PAGE_TIMEOUT_MS, wait_until="networkidle")
            logger.info(f"[{hotel_name}] ページ読み込み完了")

            # ポップアップがあれば閉じる
            popup_msg1 = _close_popup_if_exists(page)
            if popup_msg1 and ("休館" in popup_msg1 or "メンテナンス" in popup_msg1):
                logger.warning(f"[{hotel_name}] 休館・メンテナンスポップアップを検出: {popup_msg1}")
                return None, popup_msg1

            # カレンダーの表示を待つ
            try:
                page.wait_for_selector(
                    SELECTOR_CALENDAR_CONTAINER,
                    timeout=CALENDAR_WAIT_MS,
                )
                logger.info(f"[{hotel_name}] カレンダー表示確認")
            except Exception:
                logger.error(f"[{hotel_name}] カレンダーが表示されませんでした")
                return None, popup_msg1 or "カレンダーが表示されませんでした"

            # 人数条件の確認・設定
            _ensure_guest_settings(page)

            # ポップアップが出たら再度閉じる
            popup_msg2 = _close_popup_if_exists(page)
            if popup_msg2 and ("休館" in popup_msg2 or "メンテナンス" in popup_msg2):
                logger.warning(f"[{hotel_name}] 休館・メンテナンスポップアップを検出: {popup_msg2}")
                return None, popup_msg2

            # カレンダーを再度待つ（人数変更で再読み込みされる可能性）
            page.wait_for_timeout(NAVIGATION_WAIT_MS)

            # === 月ごとにカレンダーを処理 ===
            month_calendars = page.query_selector_all(SELECTOR_MONTH_CALENDAR)
            if not month_calendars:
                logger.error(f"[{hotel_name}] 月別カレンダー(c-calendar)が見つかりません")
                return None, "カレンダー要素が見つかりません"

            logger.info(f"[{hotel_name}] {len(month_calendars)} ヶ月分のカレンダーを検出")

            result: dict[str, list[str]] = {}

            for i, cal_el in enumerate(month_calendars):
                # 年月を取得
                year_month = _extract_year_month_from_element(cal_el)
                logger.info(f"[{hotel_name}] カレンダー{i+1}: {year_month}")

                # この月のセルを収集
                cells = _collect_cells_from_calendar(cal_el)
                if not cells:
                    logger.warning(
                        f"[{hotel_name}] {year_month} のセルが取得できませんでした"
                    )
                    continue

                logger.info(f"[{hotel_name}] {year_month}: {len(cells)} セルを取得")

                # パース
                classified = parse_calendar_cells(cells, year_month, hotel_name)
                available = classified.get("available", [])

                logger.info(
                    f"[{hotel_name}] {year_month} 空席日: "
                    f"{available if available else 'なし'}"
                )

                # 結果をマージ（同じ月が複数回出る場合はユニオン）
                if year_month in result:
                    existing = set(result[year_month])
                    existing.update(available)
                    result[year_month] = sorted(existing, key=lambda d: int(d))
                else:
                    result[year_month] = available

            if not result:
                logger.warning(f"[{hotel_name}] 空席データが取得できませんでした")
                return None, "空席データが取得できませんでした"

            return result, ""

        except Exception as e:
            logger.error(f"[{hotel_name}] 処理中にエラー: {e}")
            raise
        finally:
            context.close()
            browser.close()
