"""
メール通知モジュール

新しく空いた日付をまとめてメール送信する。
1回の実行につき1通のサマリーメールを送信する。
"""

import logging
import smtplib
from datetime import datetime
from email.mime.text import MIMEText

from app.config import (
    EMAIL_TO,
    JST,
    SMTP_FROM,
    SMTP_HOST,
    SMTP_PASS,
    SMTP_PORT,
    SMTP_USER,
)

logger = logging.getLogger("kaitabi")

# targets の URL マップ型
UrlMap = dict[str, str]  # { "施設名": "URL" }


def build_email_body(
    new_dates: dict[str, dict[str, list[str]]],
    url_map: UrlMap,
    check_time: datetime,
    error_info: dict[str, str] = None,
    pref_map: dict[str, str] = None,
) -> str:
    """
    メール本文を組み立てる。

    Args:
        new_dates: { "施設名": { "YYYY-MM": ["日", ...] } }
        url_map: { "施設名": "予約URL" }
        check_time: チェック時刻
        error_info: { "施設名": "エラー理由" }
        pref_map: { "施設名": "都道府県" }

    Returns:
        メール本文文字列
    """
    lines = ["界タビ20s の監視結果です。", ""]

    for hotel, months in sorted(new_dates.items()):
        pref = (pref_map or {}).get(hotel, "")
        hotel_display = f"{hotel}（{pref}）" if pref else hotel
        
        lines.append(f"施設: {hotel_display}")
        url = url_map.get(hotel, "（URL不明）")
        lines.append(f"予約ページ: {url}")
        lines.append("")
        
        for month, dates in sorted(months.items()):
            lines.append(f"【{month}】")
            for d in dates:
                try:
                    dt = datetime.strptime(f"{month}-{d}", "%Y-%m-%d")
                    weekday_str = ["月", "火", "水", "木", "金", "土", "日"][dt.weekday()]
                    lines.append(f"  - {d}日({weekday_str})")
                except ValueError:
                    lines.append(f"  - {d}日")
            lines.append("")
            
        lines.append("-" * 40)
        lines.append("")

    if error_info:
        lines.append("【情報が取得できなかった施設・エラー理由】")
        for hotel, err in sorted(error_info.items()):
            pref = (pref_map or {}).get(hotel, "")
            hotel_display = f"{hotel}（{pref}）" if pref else hotel
            lines.append(f"施設: {hotel_display}")
            lines.append(f"理由: {err}")
            url = url_map.get(hotel, "（URL不明）")
            lines.append(f"予約ページ: {url}")
            lines.append("")
        lines.append("-" * 40)
        lines.append("")

    time_str = check_time.strftime("%Y-%m-%d %H:%M:%S JST")
    lines.append(f"チェック時刻: {time_str}")

    return "\n".join(lines)


def build_subject(new_dates: dict[str, dict[str, list[str]]]) -> str:
    """
    メール件名を組み立てる。

    施設が1つなら施設名を含め、複数なら件数を表示する。
    空席が0件の場合はエラーのみ通知の件名とする。
    """
    hotel_names = list(new_dates.keys())

    if len(hotel_names) == 1:
        return f"[空席通知] {hotel_names[0]}に空きがあります"
    elif len(hotel_names) > 1:
        return f"[空席通知] {len(hotel_names)}施設に空きがあります"
    else:
        return "[空席通知] 監視エラーの発生した施設があります"


def send_notification(
    new_dates: dict[str, dict[str, list[str]]],
    url_map: UrlMap,
    error_info: dict[str, str] = None,
    pref_map: dict[str, str] = None,
) -> bool:
    """
    新規空席情報およびエラー情報をメールで送信する。

    Args:
        new_dates: 新しく空いた日付情報
        url_map: 施設名 → URL のマッピング
        error_info: 情報取得失敗施設と理由
        pref_map: 施設名 → 都道府県 のマッピング

    Returns:
        送信成功なら True、失敗なら False
    """
    if not new_dates and not error_info:
        logger.info("通知対象の新規空席およびエラーがないため、メール送信をスキップします。")
        return True

    # SMTP設定チェック
    if not SMTP_USER or not SMTP_PASS:
        logger.warning(
            "SMTP_USER または SMTP_PASS が設定されていません。"
            "メール送信をスキップします。"
        )
        logger.info("--- 通知内容（メール未送信） ---")
        check_time = datetime.now(JST)
        body = build_email_body(new_dates, url_map, check_time, error_info, pref_map)
        logger.info(f"\n{body}")
        return False

    check_time = datetime.now(JST)
    subject = build_subject(new_dates)
    body = build_email_body(new_dates, url_map, check_time, error_info, pref_map)

    msg = MIMEText(body, "plain", "utf-8")
    msg["Subject"] = subject
    msg["From"] = SMTP_FROM or SMTP_USER
    msg["To"] = EMAIL_TO

    try:
        logger.info(f"メール送信開始: {EMAIL_TO}")
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=30) as server:
            server.starttls()
            server.login(SMTP_USER, SMTP_PASS)
            server.send_message(msg)
        logger.info("メール送信成功")
        return True
    except smtplib.SMTPAuthenticationError as e:
        logger.error(f"SMTP認証エラー: {e}")
        return False
    except smtplib.SMTPException as e:
        logger.error(f"SMTP送信エラー: {e}")
        return False
    except Exception as e:
        logger.error(f"メール送信で予期しないエラー: {e}")
        return False
