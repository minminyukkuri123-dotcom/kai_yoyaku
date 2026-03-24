# 界タビ20s 空席監視ツール

星野リゾート「界タビ20s」の各施設予約ページを自動監視し、空席のある日付をメールで一覧通知するツールです。

## 機能

- 20施設の予約ページカレンダーを自動で並列チェック（高速化済）
- 日付セルのDOM解析による空席判定（クリック不要）
- **空席がある施設・日付を毎回すべてメールで通知**
- 休館やメンテナンス等による取得エラー時もエラー理由をメールに記載
- 失敗時の自動リトライ（最大3回）
- 日付ごとのログファイル出力

## 処理ワークフロー

```mermaid
graph TD
    A[Cron / 手動実行] --> B[targets.json 読み込み<br/>有効な施設リスト作成]
    B --> C[ThreadPoolExecutor<br/>最大5施設の並列チェック開始]
    
    subgraph 並列監視プロセス
        C -->|各施設URL| D[Playwright 起動<br/>Headless Chromiumブラウザ]
        D --> E[予約ページアクセス＆<br/>人数条件設定]
        
        E --> F{ポップアップ検知?}
        F -->|休館・メンテ等| G[エラー理由 (テキスト) を抽出]
        G --> H[監視失敗として終了]
        
        F -->|通常| I[カレンダー表示を待機]
        I --> J[DOM解析・セルの空席判定]
        J --> K[「空き」の日付をリスト化]
    end
    
    H --> L[全施設の結果とエラーを<br/>メインプロセスに集約]
    K --> L
    
    L --> M{空席 または 取得エラー<br/>はあったか？}
    M -->|はい| N[SMTP経由で一括メール通知<br/>空席・エラー理由を記載]
    M -->|いいえ| O[監視完了・通知をスキップ]
```

## セットアップ

### 1. 必要環境

- Python 3.11 以上
- pip

### 2. 仮想環境の作成

```bash
cd /path/to/kaitabi-alert
python3 -m venv venv
source venv/bin/activate
```

### 3. 依存パッケージのインストール

```bash
pip install -r requirements.txt
```

### 4. Playwright のインストール

```bash
playwright install chromium
```

> Chromium ブラウザがダウンロードされます（初回のみ）。

### 5. 環境変数の設定

`.env.example` をコピーして `.env` を作成し、SMTP情報を設定します。

```bash
cp .env.example .env
```

`.env` ファイルを編集:

```
EMAIL_TO=minminyukkuri123@gmail.com
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=あなたのメールアドレス@gmail.com
SMTP_PASS=アプリパスワード
SMTP_FROM=あなたのメールアドレス@gmail.com
```

> **Gmail を使う場合**: [Googleアカウント設定](https://myaccount.google.com/apppasswords) から「アプリパスワード」を発行してください。通常のパスワードでは送信できません。

### 6. 監視対象の設定

`data/targets.json` を編集して、監視したい施設を設定します。

```json
[
  {
    "name": "界 雲仙",
    "url": "https://hoshinoresorts.com/plans/JA/0000000131/0000000083",
    "enabled": true
  }
]
```

| キー | 説明 |
|------|------|
| `name` | 施設名（通知・ログに表示） |
| `url` | 予約ページURL |
| `enabled` | `true` で監視対象、`false` で除外 |

## 使い方

### 単発実行

```bash
cd /path/to/kaitabi-alert
source venv/bin/activate
python -m app.main
```

### cron 設定例

毎日 0:00, 10:00, 12:00, 14:00, 16:00, 18:00, 20:00, 22:00 に実行:

```bash
crontab -e
```

以下を追記:

```cron
0 0,10,12,14,16,18,20,22 * * * /path/to/kaitabi-alert/venv/bin/python -m app.main --cwd /path/to/kaitabi-alert >> /path/to/kaitabi-alert/data/logs/cron.log 2>&1
```

> **注意**: `/path/to/kaitabi-alert` を実際のパスに置き換えてください。

cron で実行する場合は、作業ディレクトリを明示する方法もあります:

```cron
0 0,10,12,14,16,18,20,22 * * * cd /path/to/kaitabi-alert && /path/to/kaitabi-alert/venv/bin/python -m app.main >> /path/to/kaitabi-alert/data/logs/cron.log 2>&1
```

## state.json の仕様

`data/state.json` に最新の監視結果（空席情報）が保存されます。

### 形式

```json
{
  "界 雲仙": {
    "2026-03": ["22", "23", "24"]
  },
  "界 アルプス": {
    "2026-03": ["18", "19"]
  }
}
```

| キー | 説明 |
|------|------|
| 施設名 | 施設の名称 |
| YYYY-MM | 対象年月 |
| 日付配列 | その月で空席と判定された日付のリスト |

### 注意

- `state.json` を削除してもエラーにはなりません（次回実行時に新たに作成されます）
- 手動で編集可能ですが、JSON形式を崩さないようにしてください
- 破損した場合は空状態として扱われます

## 通知条件

以下のいずれかを満たす場合にのみメールが送信されます:

1. いずれかの監視対象施設に **1日でも空席がある**
2. いずれかの施設で 休館・メンテナンス・タイムアウト 等の **監視エラーが発生した**

※ SMTP設定が `.env` に正しく設定されている必要があります。

## 人数条件

以下の固定条件で監視します:

| 項目 | 値 |
|------|---|
| 大人 | 2 |
| 7-11歳 | 0 |
| 4-6歳 | 0 |
| 添寝/0-6歳 | 0 |

## ディレクトリ構成

```
kaitabi-alert/
  app/
    __init__.py     # パッケージ初期化
    main.py         # メインエントリポイント
    monitor.py      # Playwright監視
    parser.py       # カレンダーDOM解析
    notifier.py     # メール通知
    storage.py      # state.json 読み書き
    config.py       # 設定管理
    logger.py       # ログ設定
  data/
    targets.json    # 監視対象施設
    state.json      # 最新の空席データ（自動生成）
    logs/           # ログファイル
  requirements.txt  # 依存パッケージ
  .env.example      # 環境変数テンプレート
  .env              # 環境変数（自分で作成）
  README.md         # このファイル
```

## トラブルシューティング

### カレンダーが取得できない

- **原因1**: サイトの構造変更。`app/config.py` のセレクタ定数を確認してください。
- **原因2**: ネットワークタイムアウト。`config.py` の `PAGE_TIMEOUT_MS` を増やしてみてください。
- **原因3**: Playwright のブラウザがインストールされていない。`playwright install chromium` を実行してください。

### メールが送信されない

- `.env` の SMTP 設定を確認してください。
- Gmail の場合、アプリパスワードが必要です（通常のパスワードでは動きません）。
- ログファイル (`data/logs/`) でエラー内容を確認してください。



### 満室判定がおかしい

- ログの DEBUG レベルを確認してください。各日付セルの判定根拠が記録されています。
- サイトのDOM構造が変更された場合、`parser.py` の判定ロジックを修正してください。

### cron で動かない

- cron では環境変数が読まれません。フルパスを指定してください。
- `which python` で Python のパスを確認し、crontab に設定してください。
- ログ: `data/logs/cron.log` を確認してください。
