# 案件情報抽出・レビュー・エクスポートシステム

## API 仕様書

| 項目 | 内容 |
|------|------|
| 文書番号 | API-001 |
| バージョン | 1.0.0 |
| 作成日 | 2026-06-20 |
| 関連文書 | REQ-001, ARC-001, DET-001 |

---

## 改訂履歴

| 版 | 日付 | 変更内容 | 作成者 |
|----|------|---------|--------|
| 1.0.0 | 2026-06-20 | 初版作成 | Howard |

---

## 目次

1. [Claude API](#1-claude-api)
2. [Python モジュール API](#2-python-モジュール-api)
3. [MCP ツール API](#3-mcp-ツール-api)
4. [CLI コマンドリファレンス](#4-cli-コマンドリファレンス)
5. [ファイルI/O API](#5-ファイルio-api)

---

## 1. Claude API

### 1.1 共通仕様

| 項目 | 仕様 |
|------|------|
| APIエンドポイント | https://api.anthropic.com/v1/messages |
| APIバージョン | 2023-06-01 |
| 認証方式 | API Key（ヘッダー: x-api-key） |
| SDK | anthropic (Python) >= 0.30.0 |
| タイムアウト | 300秒（デフォルト） |

### 1.2 抽出API呼出し

**用途**: 案件テキストから構造化JSONを抽出

**リクエストパラメータ**:

| パラメータ | 値 |
|-----------|-----|
| model | claude-sonnet-4-6 |
| max_tokens | 8192 |
| temperature | 0.1 |
| system | extract_prompt.md + スキーマ定義 |

**リクエスト例**:
```python
response = client.messages.create(
    model="claude-sonnet-4-6",
    max_tokens=8192,
    temperature=0.1,
    system="あなたは案件情報抽出スペシャリストです。...",
    messages=[{
        "role": "user",
        "content": "以下の案件文書から情報を抽出し、JSON形式で出力してください。\n\n--- 案件文書 ---\n..."
    }]
)
```

**応答例**:
```json
{
  "caseId": "20240620-001",
  "title": "Javaエンジニア募集中！",
  "companyName": "株式会社サンプル",
  "confidence": 0.92
}
```

### 1.3 レビューAPI呼出し

**用途**: 抽出結果の品質を検証

| パラメータ | 値 |
|-----------|-----|
| model | claude-sonnet-4-6 |
| max_tokens | 4096 |
| temperature | 0.2 |
| system | review_prompt.md |

**応答例**:
```json
{
  "reviewResult": "PASS",
  "checkResults": { ... },
  "recommendedActions": []
}
```

### 1.4 アドバイスAPI呼出し

**用途**: 業種・職種カテゴリを提案

| パラメータ | 値 |
|-----------|-----|
| model | claude-sonnet-4-6 |
| max_tokens | 4096 |
| temperature | 0.3 |
| system | advise_prompt.md |

**応答例**:
```json
{
  "industrySuggestions": [
    {"primary": "IT・通信", "confidence": 0.95, "rationale": "..."}
  ]
}
```

---

## 2. Python モジュール API

### 2.1 extractor.py

```python
# 単一案件抽出
def extract_case(
    file_path: str,          # 入力テキストファイルパス
    output_path: str = None, # 出力JSONパス（省略時は標準出力）
    api_key: str = None,     # APIキー（環境変数代替可）
    model: str = "claude-sonnet-4-6"  # 使用モデル
) -> dict
    # Returns: 抽出結果dict / {"error": message}

# 一括抽出
def extract_batch(
    input_dir: str,     # 入力テキストディレクトリ
    output_dir: str,    # 出力JSONディレクトリ
    api_key: str = None,
    model: str = "claude-sonnet-4-6"
) -> list[dict]
    # Returns: 抽出結果のリスト
```

### 2.2 reviewer.py

```python
# 単一レビュー
def review_case(
    input_json_path: str,     # 抽出JSONパス
    original_text_path: str,  # 元テキストパス
    output_path: str = None,  # 出力パス
    api_key: str = None,
    model: str = "claude-sonnet-4-6"
) -> dict
    # Returns: {"caseId", "reviewResult", "checkResults", ...}

# 一括レビュー
def review_batch(
    input_dir: str,
    original_dir: str,
    output_dir: str,
    api_key: str = None,
    model: str = "claude-sonnet-4-6"
) -> list[dict]
```

### 2.3 advisor.py

```python
# 単一アドバイス
def advise_case(
    input_json_path: str,
    text_path: str,
    output_path: str = None,
    api_key: str = None,
    model: str = "claude-sonnet-4-6"
) -> dict

# 一括アドバイス
def advise_batch(
    input_dir: str,
    text_dir: str,
    output_dir: str,
    api_key: str = None,
    model: str = "claude-sonnet-4-6"
)
```

### 2.4 exporter.py

```python
# Excel出力
def export_to_excel(
    case_rows: list[dict],
    review_rows: list[dict],
    advice_rows: list[dict],
    output_path: str
)

# JSON統合出力
def export_to_json_all(
    case_rows: list[dict],
    review_rows: list[dict],
    advice_rows: list[dict],
    output_dir: str
) -> dict

# メイン関数
def main()
    # CLI: --json-dir --review-dir --advice-dir --output
```

### 2.5 ocr_helper.py

```python
# ファイル種別判別
def detect_file_type(file_path: str) -> str
    # Returns: "PDF" | "画像" | "Word" | "Excel" | "テキスト" | "Markdown" | "不明"

# 画像OCR
def extract_text_from_image(image_path: str, lang: str = 'jpn') -> str

# PDF抽出
def extract_text_from_pdf(pdf_path: str, use_ocr: bool = False, lang: str = 'jpn') -> str

# Word抽出
def extract_text_from_docx(docx_path: str) -> str
def extract_text_from_doc(doc_path: str) -> str

# Excel抽出
def extract_text_from_xlsx(xlsx_path: str) -> str

# 統合テキスト抽出
def extract_text(file_path: str, use_ocr: bool = False, lang: str = 'jpn') -> str
    # ファイル種別自動判別 → 適切な抽出関数にディスパッチ
```

---

## 3. MCP ツール API

### 3.1 共通仕様

| 項目 | 仕様 |
|------|------|
| プロトコル | MCP (Model Context Protocol) over stdio |
| JSON-RPC | 2.0 |
| サーバー起動 | `python3 .claude/mcp/pipeline_server.py` |
| サーバー名 | ses-match-pipeline-mcp |
| プロトコルバージョン | 2025-03-26 |

### 3.2 Tools List

```json
// tools/list 応答
{
  "tools": [
    {
      "name": "run_pipeline",
      "description": "案件抽出パイプラインを全自動実行",
      "inputSchema": {
        "type": "object",
        "properties": {
          "input_dir": { "type": "string", "default": "input" },
          "skip_review": { "type": "boolean", "default": false },
          "skip_advice": { "type": "boolean", "default": false },
          "skip_export": { "type": "boolean", "default": false },
          "model": { "type": "string", "default": "claude-sonnet-4-6" }
        }
      }
    },
    // ... 全8ツール
  ]
}
```

### 3.3 ツール別仕様

**run_pipeline**
```
Description: パイプライン全自動実行（OCR→抽出→レビュー→アドバイス→エクスポート）
Input:
  input_dir: string (default: "input")
  skip_review: boolean (default: false)
  skip_advice: boolean (default: false)
  skip_export: boolean (default: false)
  model: string (default: "claude-sonnet-4-6")
Output:
  success: boolean
  returncode: integer
  stdout: string (最大2000文字)
  stderr: string (最大1000文字)
Error:
  error: string
```

**extract_case**
```
Description: 単一案件ファイルから情報を抽出
Input:
  input_path: string (required)
  output_path: string (optional)
  model: string (default: "claude-sonnet-4-6")
Output:
  success: boolean
  caseId: string
  title: string
  companyName: string
  confidence: number
  outputPath: string
```

**review_case**
```
Description: 抽出結果をレビュー（PASS/WARN/FAIL）
Input:
  case_id: string (optional)
  json_path: string (optional)
  model: string (default: "claude-sonnet-4-6")
Output:
  success: boolean
  caseId: string
  reviewResult: "PASS" | "WARN" | "FAIL"
  issues: string[]
  outputPath: string
```

**advise_case**
```
Description: 業種・職種をAI提案
Input:
  case_id: string (optional)
  json_path: string (optional)
  model: string (default: "claude-sonnet-4-6")
Output:
  success: boolean
  caseId: string
  industrySuggestions: array
  categorySuggestions: array
  unclearAttributes: object
```

**export_results**
```
Description: 全抽出結果をExcel/JSONにエクスポート
Input:
  output_path: string (optional)
  format: "xlsx" | "json" | "both" (default: "xlsx")
Output:
  success: boolean
  outputPath: string
```

**get_status**
```
Description: パイプライン処理状態を取得
Input: (none)
Output:
  inputFiles: integer
  textExtracted: integer
  extracted: integer
  reviewed: integer
  advised: integer
  summary: { avgConfidence, passCount, warnCount, failCount }
  recentExtractions: string[]
  lastUpdated: ISO datetime
```

**list_cases**
```
Description: 抽出済み案件一覧を取得
Input:
  status: "all" | "PASS" | "WARN" | "FAIL" | "NOT_REVIEWED" (default: "all")
Output:
  cases: [{ caseId, title, companyName, confidence, reviewStatus }]
  total: integer
```

**validate_schema**
```
Description: 抽出JSONをスキーマ検証
Input:
  json_dir: string (optional)
Output:
  total: integer
  valid: integer
  errors: integer
  details: [{ file, valid, errors }]
```

---

## 4. CLI コマンドリファレンス

### 4.1 パイプライン

| コマンド | 説明 |
|---------|------|
| `bash scripts/run_pipeline.sh input/` | 全自動実行 |
| `bash scripts/run_pipeline.sh input/ --skip-review` | レビュー抜き |
| `bash scripts/run_pipeline.sh input/ --extract-only` | 抽出のみ |
| `bash scripts/run_pipeline.sh input/ --model claude-sonnet-4-6` | モデル指定 |

### 4.2 個別エージェント

| コマンド | 説明 |
|---------|------|
| `python scripts/ocr_helper.py -i input/file.pdf -o output/text/file.txt` | テキスト抽出 |
| `python scripts/ocr_helper.py -i input/file.pdf -o out.txt --ocr` | OCR強制 |
| `python agents/extractor.py -i output/text/file.txt -o output/json/file.json` | 抽出 |
| `python agents/extractor.py --input-dir output/text/ --output-dir output/json/` | 一括抽出 |
| `python agents/reviewer.py -i output/json/file.json --original output/text/file.txt` | レビュー |
| `python agents/reviewer.py --input-dir output/json/ --original-dir output/text/` | 一括レビュー |
| `python agents/advisor.py -i output/json/file.json --text output/text/file.txt` | アドバイス |
| `python agents/exporter.py` | エクスポート |
| `python agents/exporter.py --output output/excel/export.xlsx` | 出力先指定 |

### 4.3 Claude Code スラッシュコマンド

| コマンド | 説明 |
|---------|------|
| `/extract input/sample.pdf` | 案件抽出 |
| `/extract input/` | 一括抽出 |
| `/review 20240620-001` | 特定案件レビュー |
| `/review all` | 全案件レビュー |
| `/advise 20240620-001` | 特定案件アドバイス |
| `/advise all` | 全案件アドバイス |
| `/export` | Excel出力 |
| `/export --format both` | Excel + JSON出力 |
| `/pipeline input/` | 全自動実行 |
| `/status` | 状態確認 |
| `/batch input/ --thorough` | 高精度バッチ処理 |
| `/batch input/ --quick` | 高速バッチ処理 |
| `/schema` | スキーマ表示 |
| `/schema --validate` | バリデーション |

---

## 5. ファイルI/O API

### 5.1 読み取りインターフェース

| メソッド | 引数 | 戻り値 |
|---------|------|--------|
| Python open() | file_path, 'r', encoding='utf-8' | str |
| ocr_helper.extract_text() | file_path, use_ocr, lang | str |
| Path.read_text() | encoding='utf-8' | str |
| json.load() | file_object | dict |
| load_workbook() | xlsx_path, read_only=True | Workbook |

### 5.2 書き込みインターフェース

| メソッド | 引数 | 動作 |
|---------|------|------|
| json.dump() | data, file, ensure_ascii=False, indent=2 | JSON書き込み |
| f.write() | text | テキスト書き込み |
| wb.save() | output_path | Excel保存 |
| Path.write_text() | data, encoding='utf-8' | テキスト書き込み |
