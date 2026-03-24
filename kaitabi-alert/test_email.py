import os
import sys

# プロジェクトルートをPYTHONPATHに追加
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.notifier import send_notification
from app.config import EMAIL_TO, SMTP_USER, SMTP_PASS

if not EMAIL_TO or not SMTP_USER or not SMTP_PASS:
    print("エラー: .env ファイルに SMTP_USER, SMTP_PASS, EMAIL_TO が設定されていません。")
    print("設定してから再度実行してください。")
    sys.exit(1)

print(f"{EMAIL_TO} 宛にテストメールを送信します...")

# ダミーの空席データを作成
test_dates = {
    "界 雲仙": {
        "2026-03": ["23", "24", "31"]
    }
}
url_map = {
    "界 雲仙": "https://hoshinoresorts.com/plans/JA/0000000131/0000000083"
}

# 送信テスト
success = send_notification(test_dates, url_map)

if success:
    print("✨ テストメールの送信に成功しました！受信箱を確認してください。")
else:
    print("❌ テストメールの送信に失敗しました。")
