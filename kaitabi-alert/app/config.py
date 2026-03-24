"""
設定管理モジュール

環境変数、タイムゾーン、リトライ設定などの定数を管理する。
"""

import os
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

# ----- パス設定 -----
# プロジェクトルート（app/ の親ディレクトリ）
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
LOG_DIR = DATA_DIR / "logs"
STATE_FILE = DATA_DIR / "state.json"
TARGETS_FILE = DATA_DIR / "targets.json"
ENV_FILE = PROJECT_ROOT / ".env"

# ディレクトリが無ければ作成
LOG_DIR.mkdir(parents=True, exist_ok=True)

# ----- .env 読み込み -----
load_dotenv(ENV_FILE)

# ----- タイムゾーン -----
JST = ZoneInfo("Asia/Tokyo")

# ----- リトライ設定 -----
MAX_RETRIES: int = 3
RETRY_WAIT_SECONDS: float = 5.0

# ----- Playwright 設定 -----
# ブラウザのインストール先（カスタムパスを使用する場合）
PLAYWRIGHT_BROWSERS_DIR = PROJECT_ROOT / ".playwright-browsers"
if PLAYWRIGHT_BROWSERS_DIR.exists():
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(PLAYWRIGHT_BROWSERS_DIR)

# Playwrightの一時ファイル用ディレクトリ
# プロジェクト内のtmpが使えない場合はシステムの/tmpにフォールバック
PLAYWRIGHT_TMP_DIR = PROJECT_ROOT / "tmp"
try:
    PLAYWRIGHT_TMP_DIR.mkdir(parents=True, exist_ok=True)
    # 書き込みテスト
    test_file = PLAYWRIGHT_TMP_DIR / ".write_test"
    test_file.write_text("test")
    test_file.unlink()
    os.environ["TMPDIR"] = str(PLAYWRIGHT_TMP_DIR)
except (PermissionError, OSError):
    # 権限がない場合はシステムの /tmp を使用
    os.environ["TMPDIR"] = "/tmp"

PAGE_TIMEOUT_MS: int = 60_000          # ページ読み込みタイムアウト（60秒）
CALENDAR_WAIT_MS: int = 10_000         # カレンダー表示待ち（10秒）
NAVIGATION_WAIT_MS: int = 3_000        # ナビゲーション後の安定待ち（3秒）

# ----- 人数条件（固定） -----
GUEST_ADULTS: int = 2
GUEST_7_11: int = 0
GUEST_4_6: int = 0
GUEST_0_6: int = 0

# ----- SMTP 設定 -----
EMAIL_TO: str = os.getenv("EMAIL_TO", "minminyukkuri123@gmail.com")
SMTP_HOST: str = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER: str = os.getenv("SMTP_USER", "")
SMTP_PASS: str = os.getenv("SMTP_PASS", "")
SMTP_FROM: str = os.getenv("SMTP_FROM", "")

# ----- カレンダーセレクタ -----
# ※ サイト側のスペルミス "calender" に合わせる
SELECTOR_CALENDAR_CONTAINER = "div.calendar-set"
SELECTOR_CALENDAR_CELL = "div.calender-cell"
SELECTOR_MONTH_LABEL = "div.calendar-set"  # 内部テキストから年月を抽出
SELECTOR_SOLD_OUT = "span.batu"            # 満室マーク（×）
SELECTOR_NOT_BOOKABLE = "span.haihun"      # 予約不可マーク（ー）
SELECTOR_DATE = "div.date"                 # 日付数字
SELECTOR_PRICE = "span.charge-content"     # 価格表示

# ゲスト数ドロップダウン
SELECTOR_GUEST_DROPDOWNS = ".number-of-guests__drop-down-box"
SELECTOR_DROPDOWN_ACTIVATOR = "button.h-dropdown-modal__activator"
SELECTOR_DROPDOWN_CHOICE = "button.h-dropdown-modal__choice"
SELECTOR_DROPDOWN_ACTIVE = "button.h-dropdown-modal__choice--active"
