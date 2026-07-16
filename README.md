# Document Comparison Report Generator

複数のテキスト・PDF ドキュメントを入力として受け取り、Claude API（Anthropic）で共通点・相違点・要点を比較分析し、Markdown レポートを自動生成するサーバーレス API です。

## 技術スタック

| カテゴリ | 技術 |
|---|---|
| 言語 | Python 3.12 |
| AI | Claude API (Anthropic) |
| 実行環境 | AWS Lambda + API Gateway (HTTP API) |
| IaC | AWS SAM |
| テスト | pytest + Hypothesis (プロパティベーステスト) |

## アーキテクチャ

```
クライアント
  └─ POST /compare (multipart/form-data)
       └─ API Gateway (HTTP API)
            └─ AWS Lambda (Python 3.12, 512MB, 29s)
                 ├─ InputValidator   — バリデーション・PDF抽出
                 ├─ Analyzer         — Claude API 呼び出し
                 ├─ ReportGenerator  — Markdown 整形
                 └─ CloudWatch Logs  — 構造化ログ (7日保持)
```

## セットアップ

### 必要なもの

- Python 3.12+
- AWS CLI + AWS SAM CLI
- Anthropic API キー

### インストール

```bash
pip install -r requirements.txt
```

### 環境変数

| 変数名 | 必須 | 説明 |
|---|---|---|
| `ANTHROPIC_API_KEY` | ✅ | Anthropic API キー |
| `CLAUDE_MODEL_NAME` | — | 使用モデル名（省略時: `claude-3-5-sonnet-20241022`） |

ローカルでは `.env.example` を `.env` にコピーして値を設定してください（`.env` は `.gitignore` 済みでコミットされません）。
デプロイ時の API キーは SSM Parameter Store（`/document-report-generator/ANTHROPIC_API_KEY`）から取得します:

```bash
aws ssm put-parameter \
  --name /document-report-generator/ANTHROPIC_API_KEY \
  --type SecureString \
  --value "<YOUR_API_KEY>"
```

## 使い方

### API リクエスト例

```bash
curl -X POST https://<api-id>.execute-api.<region>.amazonaws.com/compare \
  -F "files[]=@document1.txt" \
  -F "files[]=@document2.pdf"
```

### レスポンス例

```json
{
  "request_id": "550e8400-e29b-41d4-a716-446655440000",
  "report": "```\ngenerated_at: 2024-01-15T10:30:00Z\ndocument_count: 2\n```\n\n## 共通点\n...\n\n## 相違点\n...\n\n## 要点\n..."
}
```

## デプロイ

```bash
# ビルド & デプロイ（初回）
sam build
sam deploy --guided

# 削除
sam delete
```

## テスト

```bash
# 全テスト
pytest tests/ -v

# プロパティベーステストのみ
pytest tests/property/ -v --hypothesis-seed=0

# スモークテスト（インフラ設定確認）
pytest tests/smoke/ -v
```

## ディレクトリ構成

```
.
├── src/
│   ├── handler.py              # Lambda エントリポイント
│   ├── validator.py            # InputValidator
│   ├── analyzer.py             # Analyzer (Claude API)
│   ├── report_generator.py     # ReportGenerator
│   ├── credentials.py          # CredentialManager
│   └── models.py               # データクラス・例外定義
├── tests/
│   ├── unit/                   # ユニットテスト
│   ├── property/               # Hypothesis プロパティテスト
│   └── smoke/                  # インフラ静的確認
├── template.yaml               # AWS SAM テンプレート
├── requirements.txt
└── .gitignore
```

## コスト目安（AWS 無料枠）

| サービス | 無料枠 | 備考 |
|---|---|---|
| Lambda | 月100万リクエスト / 400,000 GB-秒 | 512MB × 29s ≈ 14.5GB-秒/リクエスト |
| API Gateway (HTTP API) | 月100万リクエスト（12ヶ月） | REST APIより安価 |
| CloudWatch Logs | 5GB/月のログ取り込み | 保持期間7日に設定 |

### 請求アラートの設定（デプロイ前に必須）

想定外の課金を防ぐため、デプロイ前に AWS Budgets で予算アラートを設定してください:

```bash
# 例: 月額 5 USD 超過の80%で通知する予算を作成（メールアドレスは置き換え）
aws budgets create-budget --account-id $(aws sts get-caller-identity --query Account --output text) \
  --budget '{"BudgetName":"document-report-generator","BudgetLimit":{"Amount":"5","Unit":"USD"},"TimeUnit":"MONTHLY","BudgetType":"COST"}' \
  --notifications-with-subscribers '[{"Notification":{"NotificationType":"ACTUAL","ComparisonOperator":"GREATER_THAN","Threshold":80},"Subscribers":[{"SubscriptionType":"EMAIL","Address":"<YOUR_EMAIL>"}]}]'
```

Anthropic API 側も [Console の Usage Limits](https://console.anthropic.com/) で月次上限の設定を推奨します。
