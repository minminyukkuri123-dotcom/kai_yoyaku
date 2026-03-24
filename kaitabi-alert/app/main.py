"""
界タビ20s 空席監視ツール - メインエントリポイント

targets.json から監視対象施設を読み込み、各施設を順番に監視。
空席があればメール通知する。
"""

import json
import sys
from datetime import datetime
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

from app.config import JST, TARGETS_FILE
from app.logger import setup_logger
from app.monitor import monitor_hotel
from app.notifier import send_notification
from app.storage import load_state, save_state

logger = setup_logger()


def load_targets() -> list[dict]:
    """
    targets.json から監視対象施設リストを読み込む。

    Returns:
        [ {"name": "施設名", "url": "URL", "enabled": true/false}, ... ]
    """
    if not TARGETS_FILE.exists():
        logger.error(f"targets.json が見つかりません: {TARGETS_FILE}")
        sys.exit(1)

    try:
        text = TARGETS_FILE.read_text(encoding="utf-8")
        targets = json.loads(text)
        if not isinstance(targets, list):
            logger.error("targets.json はリスト形式である必要があります")
            sys.exit(1)
        return targets
    except json.JSONDecodeError as e:
        logger.error(f"targets.json の解析に失敗: {e}")
        sys.exit(1)


def main() -> None:
    """メイン処理。"""
    now = datetime.now(JST)
    logger.info("=" * 60)
    logger.info(f"界タビ20s 空席監視ツール 実行開始")
    logger.info(f"実行時刻: {now.strftime('%Y-%m-%d %H:%M:%S JST')}")
    logger.info("=" * 60)


    # targets.json 読み込み
    targets = load_targets()
    enabled_targets = [t for t in targets if t.get("enabled", True)]
    logger.info(f"監視対象: {len(enabled_targets)} 施設")

    # 前回の状態を読み込み
    previous_state = load_state()

    # 全施設の監視結果
    current_state = dict(previous_state)  # 前回の状態をベースに更新
    url_map: dict[str, str] = {}
    pref_map: dict[str, str] = {}
    error_info: dict[str, str] = {}  # { "施設名": "エラー理由" }
    success_count = 0
    fail_count = 0

    # 1. 無効なターゲットのカウント
    for target in enabled_targets:
        name = target.get("name", "不明")
        url = target.get("url", "")
        pref = target.get("pref", "")
        url_map[name] = url
        pref_map[name] = pref
        if not url:
            logger.warning(f"[{name}] URL が空です。スキップします。")
            fail_count += 1

    valid_targets = [t for t in enabled_targets if t.get("url")]

    # 2. 有効なターゲットを並列実行 (最大5並列で負荷調整)
    with ThreadPoolExecutor(max_workers=5) as executor:
        future_to_target = {
            executor.submit(monitor_hotel, t.get("name", "不明"), t.get("url", "")): t
            for t in valid_targets
        }

        for future in as_completed(future_to_target):
            t = future_to_target[future]
            name = t.get("name", "不明")
            
            try:
                result, err_msg = future.result()

                if result is not None:
                    # 施設の結果をマージ（既存データを保持しつつ更新）
                    if name not in current_state:
                        current_state[name] = {}
                    current_state[name].update(result)
                    success_count += 1
                    logger.info(f"[{name}] 監視成功")
                else:
                    fail_count += 1
                    error_info[name] = err_msg
                    logger.error(f"[{name}] 監視失敗: {err_msg}")

            except Exception as e:
                fail_count += 1
                error_info[name] = f"予期しないエラー: {str(e)}"
                logger.error(f"[{name}] 予期しないエラー: {e}")

    logger.info(f"監視完了: 成功={success_count}, 失敗={fail_count}")

    # 状態を保存
    save_state(current_state)

    # 空室のある施設・月を抽出（差分に関係なく通知）
    available_dates: dict[str, dict[str, list[str]]] = {}
    for hotel, months in current_state.items():
        for month, dates in months.items():
            if dates:  # 空室日がある場合
                if hotel not in available_dates:
                    available_dates[hotel] = {}
                available_dates[hotel][month] = dates

    if available_dates or error_info:
        if available_dates:
            logger.info("空室のある施設:")
            for hotel, months in available_dates.items():
                for month, dates in months.items():
                    logger.info(f"  {hotel} {month}: {dates}")
        if error_info:
            logger.info("情報取得に失敗した施設:")
            for hotel, err in error_info.items():
                logger.info(f"  {hotel}: {err}")
        send_notification(available_dates, url_map, error_info, pref_map)
    else:
        logger.info("空室のある施設やエラーが発生した施設はありません。メール通知をスキップします。")

    logger.info("=" * 60)
    logger.info("全処理完了")
    logger.info("=" * 60)


if __name__ == "__main__":
    main()
