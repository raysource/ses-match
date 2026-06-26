# 案件情報抽出・レビュー・エクスポートシステム

## PRD（Product Requirements Document）

| 項目 | 内容 |
|------|------|
| 文書バージョン | 2.0.0 |
| 作成日 | 2026-06-20 |
| プロジェクト名 | ses-match |
| システム名称 | 案件情報抽出・レビュー・エクスポートシステム |

---

## 1. プロジェクト概要

### 1.1 背景・課題

日本には多数の募集案件が存在し、それらのドキュメントは企業・媒体ごとに：
- PDF・画像・Word・Excel・テキストなど**多様なフォーマット**で提供される
- 記述内容の**フォーマットが統一されていない**（自由記述・箇条書き・表形式混在）
- 業種・職種などの**属性が明示されていない**ケースが多い
- 人手で整理するには**膨大な工数**がかかる

### 1.2 目標

AI（Claude API）を活用して：

1. **抽出** — 様々な形式の案件ドキュメントから規定の19フィールドに沿って情報を構造化データ（JSON）として抽出
2. **レビュー** — 抽出結果が元の内容を過不足なくカバーしているか検証（PASS/WARN/FAILの3段階評価）
3. **アドバイス** — 業種・職種など不明確な属性に対しAIが内容分析に基づいて提案
4. **エクスポート** — 全案件を統合したExcel（3シート構成）およびJSONで出力

### 1.3 適用範囲

- **対象ドキュメント**: 日本国内の募集要項・案件概要書・提案依頼書
- **対応フォーマット**: PDF, PNG, JPG, TIFF, BMP, DOCX, DOC, XLSX, XLS, TXT, MD
- **処理言語**: 日本語（一部英語対応）

---

## 2. 機能要件

### 2.1 F-1: テキスト抽出（OCR）

| 項目 | 仕様 |
|------|------|
| 機能ID | F-1 |
| 優先度 | P0 |
| 入力 | 案件ファイル（全12形式） |
| 出力 | UTF-8 プレーンテキスト |
| 処理方式 | ファイル種別自動判別 → 各形式専用パーサー |

**ファイル形式別処理詳細:**

| 形式 | 処理エンジン | 補足 |
|------|------------|------|
| PDF | PyMuPDF（テキスト抽出）+ 画像ページはpytesseract OCR | OCRは--ocrフラグで制御 |
| PNG/JPG/TIFF/BMP | pytesseract（日本語JPN + JPN_VERT） | — |
| DOCX | python-docx（段落 + テーブル抽出） | 表組みもテキスト化 |
| DOC | antiword / textutil(Mac標準) / catdoc（フォールバック） | 3段階で試行 |
| XLSX/XLS | openpyxl（全シート全セル） | data_onlyモード |
| TXT/MD | 直接読み取り | UTF-8 |

### 2.2 F-2: 構造化データ抽出（Claude API）

| 項目 | 仕様 |
|------|------|
| 機能ID | F-2 |
| 優先度 | P0 |
| 使用モデル | claude-sonnet-4-6 |
| Temperature | 0.1 |
| 最大トークン | 8192 |
| 出力スキーマ | 19フィールドのJSON（case_schema.json 準拠） |

**抽出フィールド一覧:**

| # | フィールド | 型 | 必須 | 説明 |
|---|----------|------|------|------|
| 1 | caseId | string | ○ | 案件ID（YYYYMMDD-XXX自動採番） |
| 2 | title | string | ○ | 案件名・タイトル |
| 3 | companyName | string | ○ | 企業名・発注元 |
| 4 | industry | object | ○ | 業種（primary/subcategory/confidence/source） |
| 5 | category | object | ○ | 職種カテゴリ（同上構造） |
| 6 | location | object | ○ | 勤務地（郵便番号・住所・市区・都道府県・リモート可否） |
| 7 | salary | object | | 給与（min/max/currency/period/notes） |
| 8 | workingHours | object | | 勤務時間（startTime/endTime/flexTime/overtimeAvg） |
| 9 | contractPeriod | object | | 契約期間（startDate/endDate/durationMonths/isRenewable） |
| 10 | requiredSkills | array | | 必須スキル一覧（skill/level/yearsOfExperience） |
| 11 | preferredSkills | array | | 歓迎スキル一覧（skill/notes） |
| 12 | headcount | object | | 募集人数（min/max/notes） |
| 13 | jobDescription | string | ○ | 業務内容詳細 |
| 14 | qualifications | object | | 応募資格（required/preferred/languageRequirements） |
| 15 | benefits | object | | 待遇（insurance/allowances/holidays/other） |
| 16 | selectionProcess | array | | 選考プロセス（step/description） |
| 17 | startDate | string | | 開始時期 |
| 18 | remoteWork | object | | リモート可否（allowed/frequency/policy） |
| 19 | notes | string | | 備考・特記事項 |
| — | confidence | number | ○ | 抽出信頼度（0.0–1.0） |
| — | rawTextSnippets | object | | 根拠原文（フィールド名→原文の辞書） |
| — | processingMetadata | object | | 処理メタデータ（日時・モデル・ファイル種別・処理時間） |

**抽出ルール:**
- 明示的情報のみ抽出（推測禁止）
- 業種・職種が不明な場合は `source: "unknown"` / `primary: "不明"` とし、アドバイザーに委ねる
- 各フィールドの根拠を rawTextSnippets に原文ママ記録する

### 2.3 F-3: 品質レビュー

| 項目 | 仕様 |
|------|------|
| 機能ID | F-3 |
| 優先度 | P1 |
| 使用モデル | claude-sonnet-4-6 |
| Temperature | 0.2 |
| 最大トークン | 4096 |

**4観点レビュー:**

| 観点 | チェック内容 |
|------|------------|
| 網羅性 (completeness) | 元文書の全情報が抽出されているか、欠落フィールドの特定 |
| 正確性 (accuracy) | 数字の桁・固有名詞表記・日付解釈・金額単位の誤認チェック |
| 整合性 (consistency) | 必須フィールド充足・値間の矛盾検出・rawTextSnippets整合確認 |
| バイアス検出 (biasCheck) | 推測・捏造の有無、主観的表現の混入チェック |

**3段階評価:**

| 評価 | 定義 | アクション |
|------|------|-----------|
| PASS | 問題なし | そのままエクスポート |
| WARN | 軽微な問題（非必須フィールド欠落・表記揺れ） | 確認後エクスポート可 |
| FAIL | 重大問題（必須欠落・桁間違い・捏造） | 再抽出が必要 |

### 2.4 F-4: 業種・カテゴリアドバイス

| 項目 | 仕様 |
|------|------|
| 機能ID | F-4 |
| 優先度 | P1 |
| 使用モデル | claude-sonnet-4-6 |
| Temperature | 0.3 |
| 最大トークン | 4096 |

**分析ステップ:**
1. 業務内容のキーワード分析
2. 業種大分類（12区分）の提案（確信度順、最大3候補）
3. 職種大分類（8区分）の提案（確信度順、最大3候補）
4. 各提案の根拠（文書中該当箇所の引用）

**業種マスタ（日本標準産業分類ベース）:**
IT・通信 / 製造 / 金融・保険 / 建設・不動産 / 医療・福祉 / 教育 / 人材・派遣 / 商社・流通 / サービス / 官公庁・公社 / その他 / 不明

**職種マスタ:**
エンジニア（7種別） / プロジェクトマネジメント / デザイナー / 営業・マーケティング / 管理部門 / コンサルタント / サポート・ヘルプデスク / その他 / 不明

### 2.5 F-5: 統合エクスポート

| 項目 | 仕様 |
|------|------|
| 機能ID | F-5 |
| 優先度 | P0 |
| 使用モデル | claude-haiku-4-5-20251001 |
| Temperature | 0.1 |

**Excel出力（3シート）:**

| シート名 | 内容 | 行数 |
|---------|------|------|
| 案件一覧 | 全案件 × 19列（全フィールド＋レビュー評価） | 案件数 |
| レビューレポート | 案件ID・総合評価・問題フィールド・推奨アクション | レビュー数 |
| アドバイスサマリー | 案件ID・提案対象・AI提案・確信度・根拠 | アドバイス候補数 |

**Excel書式仕様:**
- ヘッダー：青背景（#4472C4）/ 白文字 / 太字 / Yu Gothic UI 11pt
- 条件付き色分け：PASS=緑(#E2EFDA)、WARN=黄(#FFF3CD)、FAIL=赤(#FCE4EC)
- オートフィルター、先頭行固定
- アドバイスシートヘッダー：オレンジ背景（#ED7D31）

**JSON出力:**
```json
{
  "exportDate": "2026-06-20T...",
  "totalCases": 10,
  "summary": { "total": 10, "passCount": 7, "warnCount": 2, "failCount": 1 },
  "cases": [ ... ],
  "reviews": [ ... ],
  "advice": [ ... ]
}
```

### 2.6 F-6: Claude Code 統合

| 機能 | 仕様 |
|------|------|
| スラッシュコマンド | 8個（extract/review/advise/export/pipeline/status/batch/schema） |
| MCPサーバー | 8ツール提供（pipeline-mcp） |
| ワークフロー | 3個（thorough-extraction / batch-review / full-audit） |
| スキル | 4個（case-extract / case-review / case-advise / setup-env） |
| 設定ファイル | .claude/settings.json に全定義 |

---

## 3. 非機能要件

### 3.1 性能

| 項目 | 目標値 |
|------|--------|
| 単一ファイル抽出時間 | 10–30秒（API応答時間含む） |
| バッチ処理（10件） | 3–5分 |
| Excel出力 | 3秒以内 |
| 同時実行 | 逐次処理（MCPツールは呼び出しごとに同期） |
| ファイルサイズ上限 | 100MB（OCR時は画像解像度に依存） |

### 3.2 可用性

| 項目 | 仕様 |
|------|------|
| 依存サービス | Claude API（`anthropic-ai`）の可用性に依存 |
| オフライン動作 | OCR + テキスト抽出はオフライン可能 |
| API障害時 | エラーメッセージ表示 + 再試行可能（--retry） |

### 3.3 セキュリティ

| 項目 | 仕様 |
|------|------|
| データ保存 | ローカルファイルシステム（output/ 配下） |
| APIキー | 環境変数 `ANTHROPIC_API_KEY` または `--api-key` |
| ネットワーク | Claude API へのHTTPS通信のみ |
| データ漏洩防止 | 入力ファイルをgit管理から除外（.gitignore） |

### 3.4 拡張性

| 項目 | 対応方法 |
|------|---------|
| 新ファイル形式追加 | `ocr_helper.py` の SUPPORTED_EXTENSIONS + 各extract関数追加 |
| 抽出フィールド追加 | `case_schema.json` の properties + 各プロンプト更新 |
| LLMモデル変更 | settings.json / 起動時 --model で切替可能 |
| 新Agent追加 | .claude/agents/ + agents/ のペアで追加 |

---

## 4. アーキテクチャ

### 4.1 システム構成図

```
┌─────────────────────────────────────────────────────────────┐
│                    Claude Code (CLI)                        │
│  /extract  /review  /advise  /export  /pipeline  /status   │
│  /batch  /schema                                           │
└──────────────┬──────────────────────────────┬──────────────┘
               │ MCP tools                     │ Workflows
               ▼                               ▼
┌──────────────────────────────┐  ┌──────────────────────────┐
│  pipeline-mcp (Python MCP)   │  │  thorough-extraction.js  │
│  - run_pipeline              │  │  batch-review.js         │
│  - extract_case              │  │  full-audit.js           │
│  - review_case               │  │                          │
│  - advise_case               │  └──────────────────────────┘
│  - export_results            │
│  - get_status                │
│  - list_cases                │
│  - validate_schema           │
└──────────────┬───────────────┘
               │
               ▼
┌─────────────────────────────────────────────────────────────┐
│                   Python エージェント                        │
│                                                             │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐   │
│  │Extractor │  │ Reviewer │  │ Advisor  │  │ Exporter │   │
│  │  .py     │  │   .py    │  │   .py    │  │   .py    │   │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘   │
│       │              │             │              │        │
│       ▼              ▼             ▼              ▼        │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐   │
│  │ Claude   │  │ Claude   │  │ Claude   │  │ openpyxl │   │
│  │   API    │  │   API    │  │   API    │  │  Excel   │   │
│  └──────────┘  └──────────┘  └──────────┘  └────┬─────┘   │
│                                                   │        │
└───────────────────────────────────────────────────┼────────┘
                                                     ▼
                                              ┌──────────┐
                                              │ Excel    │
                                              │ JSON     │
                                              │ Output   │
                                              └──────────┘
```

### 4.2 データフロー

```
input/*.{pdf,png,jpg,docx,doc,xlsx,txt,md}
        │
        ▼
[ocr_helper.py] ファイル種別自動判別・テキスト抽出
        │
        ▼  output/text/*.txt
[extractor.py] Claude API: 19フィールド構造化抽出
        │
        ▼  output/json/*.json
┌───────┴───────┐
│               │
▼               ▼
[reviewer.py]  [advisor.py]
品質レビュー     業種・カテゴリ提案
│               │
▼               ▼
output/review/  output/advice/
│               │
└───────┬───────┘
        │
        ▼
[exporter.py] 統合・Excel/JSON出力
        │
        ▼  output/excel/cases_summary.xlsx
           output/consolidated/consolidated_data.json
```

### 4.3 4エージェント構成

| Agent | 役割 | モデル | Temp | 入力 | 出力 |
|-------|------|--------|------|------|------|
| **Extractor** | テキスト→構造化JSON抽出 | claude-sonnet-4-6 | 0.1 | output/text/*.txt | output/json/*.json |
| **Reviewer** | 抽出品質検証（PASS/WARN/FAIL） | claude-sonnet-4-6 | 0.2 | 抽出JSON + 元テキスト | output/review/*.json |
| **Advisor** | 業種・職種のAI提案 | claude-sonnet-4-6 | 0.3 | 抽出JSON + 元テキスト | output/advice/*.json |
| **Exporter** | 統合Excel/JSON出力 | claude-haiku-4-5-20251001 | 0.1 | 全JSON | Excel + 統合JSON |

---

## 5. ユーザー体験

### 5.1 想定ユーザー

| ユーザー種別 | スキルレベル | 利用方法 |
|------------|------------|---------|
| 人材紹介コーディネーター | 非エンジニア | `/pipeline input/` で全自動実行 → Excelを受け取る |
| 案件管理担当者 | 初心者 | スラッシュコマンドで各ステップ実行 |
| システム管理者 | 中級者 | ワークフロー・MCPツールでカスタム処理 |

### 5.2 使用シナリオ

**シナリオ1: 全自動処理**
1. `input/` に案件PDF/画像を配置
2. `/pipeline input/` を実行
3. OCR → 抽出 → レビュー → アドバイス → Excel出力 まで自動実行
4. `output/excel/cases_summary.xlsx` をダウンロード

**シナリオ2: 高精度処理（--thoroughモード）**
1. `/batch input/ --thorough` を実行
2. 3つの視点で並列抽出 → 最良結果を選定 → 3検証器でチェック
3. FAILならループ改善（最大3回）
4. 確定した全結果をエクスポート

**シナリオ3: 個別検証**
1. `/extract input/sample.pdf` で抽出
2. `/status` で状態確認
3. `/review 20240620-001` でレビュー
4. `/advise 20240620-001` で業種提案
5. `/export` でExcel出力

### 5.3 エラーハンドリング

| エラー種別 | 動作 | ユーザーへの表示 |
|-----------|------|----------------|
| ファイル不在 | スキップ + エラーログ | `[SKIP] ファイルが見つかりません` |
| OCR失敗 | エラーメッセージ出力 | `[ERROR] OCR処理失敗: ...` |
| APIエラー | 最大2回リトライ後エラー表示 | `[ERROR] API呼び出し失敗: ...` |
| JSONパース失敗 | 生レスポンスを保存 | `[ERROR] JSONパース失敗` |
| スキーマ不一致 | 警告表示（処理継続） | `[WARN] スキーマ検証エラー: ...` |
| タイムアウト | エラーログ + 手動処理フラグ | `[ERROR] タイムアウト` |

### 5.4 品質基準

| 指標 | 目標値 |
|------|--------|
| 抽出信頼度 (confidence) | 平均 0.8 以上 |
| レビュー PASS 率 | 70% 以上 |
| FAIL 率 | 10% 未満 |
| 必須フィールド充足率 | 100% |

---

## 6. ディレクトリ構造

```
ses-match/                          # プロジェクトルート
│
├── .claude/                        # Claude Code 設定
│   ├── settings.json               # メイン設定（MCP・コマンド・パーミッション）
│   │
│   ├── agents/                     # Agent定義（役割・入力・出力・処理フロー）
│   │   ├── extractor.md
│   │   ├── reviewer.md
│   │   ├── advisor.md
│   │   └── exporter.md
│   │
│   ├── commands/                   # スラッシュコマンド定義
│   │   ├── extract.md              # /extract — 案件抽出
│   │   ├── review.md               # /review — 品質レビュー
│   │   ├── advise.md               # /advise — 業種提案
│   │   ├── export.md               # /export — Excel/JSON出力
│   │   ├── pipeline.md             # /pipeline — 全自動パイプライン
│   │   ├── status.md               # /status — 状態確認
│   │   ├── batch.md                # /batch — バッチ処理
│   │   └── schema.md               # /schema — スキーマ管理
│   │
│   ├── workflows/                  # マルチエージェントワークフロー
│   │   ├── thorough-extraction.js  # 3視点並列抽出+検証ループ
│   │   ├── batch-review.js         # 全案件並列レビュー+集計
│   │   └── full-audit.js           # 品質監査+ボトルネック分析
│   │
│   ├── skills/                     # プロジェクトスキル定義
│   │   ├── case-extract.md
│   │   ├── case-review.md
│   │   ├── case-advise.md
│   │   └── setup-env.md
│   │
│   └── mcp/                        # MCPサーバー
│       └── pipeline_server.py      # 8ツール提供（Python実装）
│
├── agents/                         # Python エージェント実装
│   ├── extractor.py                # Claude API 抽出
│   ├── reviewer.py                 # 品質レビュー
│   ├── advisor.py                  # 業種提案
│   ├── exporter.py                 # Excel/JSON出力
│   └── config.yaml                 # パイプライン設定
│
├── scripts/                        # 実行スクリプト
│   ├── run_pipeline.sh             # 全自動パイプライン起動
│   └── ocr_helper.py               # OCR + テキスト抽出（全12形式対応）
│
├── schemas/                        # JSONスキーマ
│   └── case_schema.json            # 案件抽出スキーマ（19フィールド定義）
│
├── prompts/                        # Claude API プロンプト
│   ├── extract_prompt.md           # 抽出用プロンプト
│   ├── review_prompt.md            # レビュー用プロンプト
│   └── advise_prompt.md            # アドバイス用プロンプト
│
├── input/                          # 案件ファイル配置ディレクトリ
├── output/                         # 出力ディレクトリ（git管理外）
│   ├── text/                       # テキスト抽出結果
│   ├── json/                       # 抽出JSON
│   ├── review/                     # レビューレポート
│   ├── advice/                     # アドバイス結果
│   ├── excel/                      # Excel出力
│   └── consolidated/               # 統合JSON
│
├── CLAUDE.md                       # プロジェクトガイド
├── requirements.txt                # Python依存関係
└── .gitignore                      # Git除外設定
```

---

## 7. 技術スタック

| カテゴリ | 技術 | バージョン | 用途 |
|---------|------|-----------|------|
| AI API | Anthropic Claude API | — | 構造化抽出・レビュー・アドバイス |
| 使用モデル | claude-sonnet-4-6 | — | 抽出・レビュー・アドバイス |
| 使用モデル | claude-haiku-4-5-20251001 | — | エクスポート（軽量処理） |
| プログラミング言語 | Python | 3.10+ | エージェント実装 |
| プログラミング言語 | JavaScript | ES2020 | ワークフロー |
| PDF処理 | PyMuPDF (fitz) | 1.23+ | PDFテキスト抽出 |
| Word処理 | python-docx | 1.1+ | DOCX読み取り |
| Excel処理 | openpyxl | 3.1+ | Excel入出力 |
| OCR | pytesseract + tesseract-ocr | 0.3.10+ | 日本語OCR |
| 画像処理 | Pillow (PIL) | 10.0+ | 画像操作 |
| PDF→画像 | pdf2image | 1.16+ | PDF画像変換 |
| データ操作 | pandas | 2.0+ | データフレーム |
| スキーマ検証 | jsonschema | 4.20+ | JSONバリデーション |
| CLI | Anthropic SDK | 0.30+ | API通信 |
| 旧Word対応 | antiword / textutil / catdoc | — | .doc抽出（外部ツール） |

---

## 8. インストール・セットアップ

### 8.1 前提条件

```bash
# Python 3.10+
python3 --version

# Anthropic API キー
export ANTHROPIC_API_KEY=sk-...
```

### 8.2 インストール手順

```bash
# 1. 依存パッケージのインストール
cd /Users/howard/Desktop/pm/ses-match
pip install -r requirements.txt

# 2. OCRツール（tesseract）のインストール（Mac）
brew install tesseract tesseract-lang antiword

# 3. 環境確認
python3 -c "import pytesseract; import fitz; import docx; import openpyxl; print('All good')"
```

### 8.3 実行方法

```bash
# A. 全自動パイプライン
bash scripts/run_pipeline.sh input/

# B. Claude Code スラッシュコマンド
claude                    # Claude Code 起動
/pipeline input/          # 全自動実行

# C. 個別ステップ
python scripts/ocr_helper.py -i input/sample.pdf -o output/text/sample.txt
python agents/extractor.py -i output/text/sample.txt -o output/json/sample.json
python agents/reviewer.py -i output/json/sample.json --original output/text/sample.txt
python agents/advisor.py -i output/json/sample.json --text output/text/sample.txt
python agents/exporter.py
```

---

## 9. 監査結果（既知の課題）

### クリティカルバグ（修正必須）

| # | 問題 | ファイル | 影響 |
|---|------|---------|------|
| 1 | 変数スコープバグ：`verifications`がwhileブロック外で参照不可 | thorough-extraction.js:408 | thorough抽出ワークフローがクラッシュ |
| 2 | `new Date()`使用：Workflowエンジンの制約違反 | thorough-extraction.js:414 | ワークフロー再開不能 |
| 3 | commandsに`command`フィールド欠落 | settings.json:57-121 | スラッシュコマンドが動作しない |
| 4 | `notifications/initialized`に応答を返している | pipeline_server.py:530-531 | MCPプロトコル違反 |

### 重大な課題（修正推奨）

| # | 問題 | ファイル |
|---|------|---------|
| 5 | `format`がPython予約語と衝突 | pipeline_server.py:214 |
| 6 | バージョン不整合（2.0.0 vs 1.0.0） | settings.json vs config.yaml |
| 7 | ハードコードされた絶対パス | batch-review.js:102, full-audit.js:54 |

---

## 10. ロードマップ

| フェーズ | 内容 | 優先度 | 時期目安 |
|---------|------|--------|---------|
| Phase 0 | クリティカルバグ修正（上記#1–#4） | P0 | 即日 |
| Phase 1 | パイプライン安定動作確認 | P0 | 1日 |
| Phase 2 | ハードコードパス除去 | P1 | 1日 |
| Phase 3 | 並列処理対応（大量ファイル） | P2 | 3日 |
| Phase 4 | Web UI インターフェース追加 | P3 | 1週間 |
| Phase 5 | 英文書対応 / 多言語OCR | P3 | 2週間 |

---

## 11. 付録

### 11.1 用語定義

| 用語 | 定義 |
|------|------|
| 案件 | 人材紹介・派遣・直請けの募集単位 |
| 抽出 | 非構造化文書からJSONへの変換 |
| レビュー | 抽出結果と原文の突合検証 |
| アドバイス | AIによる業種・職種の推定提案 |
| MCP | Claude Code のツール拡張プロトコル |
| confidence | 抽出信頼度（0.0–1.0） |

### 11.2 参照スキーマ

案件JSONスキーマ: `schemas/case_schema.json` (JSON Schema draft-07)

### 11.3 変更履歴

| バージョン | 日付 | 変更内容 | 作成者 |
|-----------|------|---------|--------|
| 1.0.0 | 2026-06-20 | 初版 | — |
| 2.0.0 | 2026-06-20 | MCP/Workflow/Skills/Commands統合 | — |
