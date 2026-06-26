# 案件情報抽出・レビュー・エクスポートシステム

## 詳細設計書

| 項目 | 内容 |
|------|------|
| 文書番号 | DET-001 |
| バージョン | 1.0.0 |
| 作成日 | 2026-06-20 |
| 関連文書 | REQ-001, ARC-001, API-001, DAT-001 |

---

## 改訂履歴

| 版 | 日付 | 変更内容 | 作成者 |
|----|------|---------|--------|
| 1.0.0 | 2026-06-20 | 初版作成 | Howard |

---

## 目次

1. [Extractor 詳細設計](#1-extractor-詳細設計)
2. [Reviewer 詳細設計](#2-reviewer-詳細設計)
3. [Advisor 詳細設計](#3-advisor-詳細設計)
4. [Exporter 詳細設計](#4-exporter-詳細設計)
5. [OCR Helper 詳細設計](#5-ocr-helper-詳細設計)
6. [MCP Server 詳細設計](#6-mcp-server-詳細設計)
7. [ワークフロー詳細設計](#7-ワークフロー詳細設計)

---

## 1. Extractor 詳細設計

### 1.1 クラス/関数設計

```python
# ==============================================================
# モジュール: agents/extractor.py
# 役割: Claude APIを使用して案件文書から構造化JSONを抽出
# ==============================================================

# 主要関数

def load_prompt(prompt_path: str) -> str
    """プロンプトテンプレートをファイルから読み込む

    Args:
        prompt_path: prompts/ からの相対パス
    Returns:
        プロンプト文字列（ファイル不在時は空文字）
    """

def load_schema(schema_path: str) -> dict
    """JSONスキーマファイルを読み込む

    Args:
        schema_path: schemas/ からの相対パス
    Returns:
        スキーマdict
    Raises:
        FileNotFoundError: ファイル不在時
        json.JSONDecodeError: JSONパース失敗時
    """

def extract_with_claude(text: str, api_key: str, model: str) -> tuple[dict, str]
    """Claude APIで案件情報を抽出する

    Args:
        text: 抽出元のテキスト全文
        api_key: Anthropic APIキー
        model: 使用モデル名
    Returns:
        (抽出結果dict, 生レスポンス文字列)
        抽出失敗時: (None, エラーメッセージ)

    Flow:
        1. system_prompt 構築（base_prompt + スキーマ指示）
        2. user_message 構築（案件文書を埋め込み）
        3. client.messages.create() 呼び出し
        4. レスポンスからJSONブロック抽出（```json ... ```）
        5. json.loads() でパース
        6. パース失敗時は生レスポンスをそのまま返す
    """

def validate_against_schema(data: dict) -> list[str]
    """抽出結果をスキーマに対して検証

    Args:
        data: 抽出結果dict
    Returns:
        エラーメッセージのリスト（空リスト=正常）
    """

def generate_case_id(base_id: str = None) -> str
    """案件IDを自動生成

    書式: YYYYMMDD-XXX
    例: 20240620-001

    Args:
        base_id: ベースID（指定時は YYYYMMDD-{base_id}）
    Returns:
        案件ID文字列
    """

def extract_case(file_path, output_path, api_key, model) -> dict
    """単一案件の抽出メイン処理

    Args:
        file_path: 入力テキストファイルパス
        output_path: 出力JSONパス（省略時は標準出力）
        api_key: APIキー
        model: モデル名
    Returns:
        抽出結果dict（エラー時は {"error": message}）
    """

def extract_batch(input_dir, output_dir, api_key, model) -> list[dict]
    """複数ファイルの一括抽出

    - output/json/ に同名JSONがあればスキップ
    - 各ファイル逐次処理
    """
```

### 1.2 API呼出しパラメータ

| パラメータ | 値 | 根拠 |
|-----------|-----|------|
| model | claude-sonnet-4-6 | 抽出精度と速度のバランス |
| max_tokens | 8192 | 19フィールド+根拠テキストの出力を確保 |
| temperature | 0.1 | 低温度で一貫性のある抽出結果を保証 |
| system message | extract_prompt.md + スキーマ定義 | 役割・ルール・出力形式の統一指示 |

### 1.3 JSONパース戦略

```
Claude Response
    │
    ├── ```json を含む → そのブロックを抽出
    ├── ``` のみ → コードブロック全体を抽出
    └── なし → 全文をJSONとして試行
    │
    ▼
json.loads()
    │
    ├── 成功 → バリデーション
    └── 失敗 → (None, エラーメッセージ) を返す
```

---

## 2. Reviewer 詳細設計

### 2.1 クラス/関数設計

```python
# ==============================================================
# モジュール: agents/reviewer.py
# 役割: 抽出JSONの品質を元文書と比較検証
# ==============================================================

def review_with_claude(extracted_json, original_text, api_key, model) -> tuple[dict, str]
    """Claude APIで抽出結果をレビュー

    Flow:
        1. system_prompt = review_prompt.md
        2. user_message に元文書 + 抽出JSON
        3. API呼出し
        4. レスポンス→JSONパース

    評価基準:
        PASS: 問題なし
        WARN: 軽微な問題
        FAIL: 再抽出必要
    """

def review_case(input_json_path, original_text_path, output_path, api_key, model) -> dict
    """単一案件のレビュー実行

    Args:
        input_json_path: 抽出JSONファイルパス
        original_text_path: 元テキストファイルパス
        output_path: 出力先パス
    Returns:
        レビュー結果dict
    """

def review_batch(input_dir, original_dir, output_dir, api_key, model) -> list[dict]
    """一括レビュー実行

    - output/review/ に既存ファイルあればスキップ
    - 元テキスト不在はスキップ
    """
```

### 2.2 レビュー評価モデル

```
4観点評価 → 各観点ステータス（OK/WARN/FAIL）
    │
    ▼
総合判定ロジック:
  - 全てOK → PASS
  - WARNが1つ以上あり、FAILなし → WARN
  - FAILが1つ以上 → FAIL
    │
    ▼
フィールド別レビュー:
  { field: { status: "OK"|"WARN"|"FAIL", comment: "..." } }
    │
    ▼
推奨アクション:
  ["アクション1", "アクション2", ...]
```

---

## 3. Advisor 詳細設計

### 3.1 クラス/関数設計

```python
# ==============================================================
# モジュール: agents/advisor.py
# 役割: 業種・職種が不明な案件にAI提案
# ==============================================================

def advise_with_claude(extracted_json, original_text, api_key, model) -> tuple[dict, str]
    """Claude APIで業種・職種を提案

    Flow:
        1. 現在の業種/職種のソース確認
           - source == "document" → 文書に明示あり
           - source == "unknown" → AI提案が必要
        2. system_prompt = advise_prompt.md
        3. user_message に案件情報 + 元文書
        4. API呼出し → JSONパース
    """

def advise_case(input_json_path, text_path, output_path, api_key, model) -> dict
    """単一案件のアドバイス実行"""

def advise_batch(input_dir, text_dir, output_dir, api_key, model)
    """一括アドバイス実行"""
```

### 3.2 業種マスタ構造

```
業種マスタ（12大分類）:
  1. IT・通信       → ソフトウェア/ハードウェア/通信/Webサービス/ゲーム
  2. 製造           → 自動車/電機/機械/化学/食品/医薬品
  3. 金融・保険     → 銀行/証券/保険/クレジット/FinTech
  4. 建設・不動産   → 建設/土木/不動産/舗装
  5. 医療・福祉     → 病院/介護/調剤薬局
  6. 教育           → 学校/塾/eラーニング
  7. 人材・派遣     → 人材紹介/派遣/アウトソーシング
  8. 商社・流通     → 総合商社/専門商社/物流/小売
  9. サービス       → コンサルティング/飲食/旅行/エンタメ
  10. 官公庁・公社   → 国/地方公共団体/独立行政法人
  11. その他        → 上記以外
  12. 不明          → 判断不能
```

### 3.3 職種マスタ構造

```
職種マスタ（8大分類）:
  1. エンジニア               → Web系/汎用系/インフラ/セキュリティ/AI-ML/組込み/モバイル
  2. プロジェクトマネジメント → PM/PMO/ブリッジSE
  3. デザイナー               → UI-UX/グラフィック/Webデザイン
  4. 営業・マーケティング     → 法人営業/個人営業/マーケ/PR
  5. 管理部門                 → 経理/法務/総務/人事/広報
  6. コンサルタント           → ITコンサル/戦略コンサル/業務改善
  7. サポート・ヘルプデスク   → テクニカルサポート/カスタマーサポート
  8. その他/不明              → 上記以外/判断不能
```

---

## 4. Exporter 詳細設計

### 4.1 クラス/関数設計

```python
# ==============================================================
# モジュール: agents/exporter.py
# 役割: 全データを統合しExcel/JSONに出力
# ==============================================================

# === データ準備関数 ===

def load_json_files(directory: str) -> list[dict]
    """JSONファイルをディレクトリから一括読込

    - ソート済み
    - エラーはWARN表示してスキップ
    """

def build_case_rows(json_data, review_data, advice_data) -> list[dict]
    """3データソースをマージして表形式に変換

    処理:
        1. レビュー・アドバイスを caseId でマッピング
        2. 案件ごとに1行のdictを作成
        3. 業種/職種はアドバイス結果で補完
        4. スキル配列→"; "区切り文字列
        5. 給与→"金額〜金額 単位" 形式
    """

def build_review_rows(review_data) -> list[dict]
    """レビューレポートの行データを作成"""

def build_advice_rows(advice_data) -> list[dict]
    """アドバイスサマリーの行データを作成"""

# === 出力関数 ===

def export_to_excel(case_rows, review_rows, advice_rows, output_path)
    """3シートのExcelファイル生成

    シート1: 案件一覧（青ヘッダー/条件付き色分け/フィルター）
    シート2: レビューレポート
    シート3: アドバイスサマリー（オレンジヘッダー）

    書式設定:
        - フォント: Yu Gothic UI
        - ヘッダー行: 太字/白文字/色付き背景
        - レビュー評価セル: PASS=緑, WARN=黄, FAIL=赤
        - オートフィルター設定
        - 先頭行固定
    """

def export_to_json_all(case_rows, review_rows, advice_rows, output_dir)
    """統合JSONを出力

    {
        exportDate: "ISO datetime",
        totalCases: N,
        summary: { total, passCount, warnCount, failCount },
        cases: [...],
        reviews: [...],
        advice: [...]
    }
    """
```

### 4.2 Excel出力仕様詳細

**シート1: 案件一覧**

| 列 | 幅 | 内容ソース |
|----|-----|-----------|
| 案件ID | 16 | extract JSON > caseId |
| 案件名 | 35 | extract JSON > title |
| 企業名 | 25 | extract JSON > companyName |
| 業種 | 15 | extract > industry + advice補完 |
| 職種カテゴリ | 15 | extract > category + advice補完 |
| 勤務地 | 25 | location > address/city/prefecture |
| 給与 | 20 | salary > min/max/period |
| リモート | 12 | remoteWork > allowed/frequency |
| 必要スキル | 35 | requiredSkills > skill 連結 |
| 歓迎スキル | 30 | preferredSkills > skill 連結 |
| 募集人数 | 10 | headcount > min/max |
| 業務内容 | 50 | jobDescription |
| 勤務時間 | 15 | workingHours > startTime-endTime |
| 契約期間 | 15 | contractPeriod > notes |
| 応募資格 | 30 | qualifications > required 連結 |
| 待遇福利厚生 | 25 | benefits > other 連結 |
| 抽出信頼度 | 12 | confidence |
| レビュー評価 | 12 | review > reviewResult（色付き） |
| 備考 | 30 | notes |

---

## 5. OCR Helper 詳細設計

### 5.1 ファイル種別判別ロジック

```python
SUPPORTED_EXTENSIONS = {
    '.pdf': 'PDF',
    '.png': '画像', '.jpg': '画像', '.jpeg': '画像',
    '.tiff': '画像', '.bmp': '画像',
    '.docx': 'Word', '.doc': 'Word',
    '.xlsx': 'Excel', '.xls': 'Excel',
    '.txt': 'テキスト', '.md': 'Markdown',
}

def detect_file_type(file_path: str) -> str:
    """拡張子からファイル種別を判別（大文字小文字区別なし）"""
    ext = os.path.splitext(file_path)[1].lower()
    return SUPPORTED_EXTENSIONS.get(ext, '不明')
```

### 5.2 PDFテキスト抽出ロジック

```
PDF opened with PyMuPDF (fitz)
    │
    ▼ ページごとループ
    │
    ├── ページテキストがある → テキスト抽出
    │   └── "--- ページ N (テキスト) ---"
    │
    └── ページテキストがない + --ocr フラグ
        ├── pdf2image で画像変換
        ├── pytesseract でOCR（言語: jpn+jpn_vert）
        └── "--- ページ N (OCR) ---"
```

### 5.3 Word文書抽出ロジック

```
DOCX (python-docx):
  1. 全段落のテキスト収集
  2. 全テーブルセルのテキスト収集（パイプ区切り）
  3. 段落 + テーブルを連結

DOC (antiword/textutil/catdoc):
  1. antiword を試行
  2. 失敗 → textutil (macOS標準) を試行
  3. 失敗 → catdoc を試行
  4. 全て失敗 → エラーメッセージ + 代替手段提示
```

### 5.4 Excel抽出ロジック

```
XLSX (openpyxl, read_only+data_only mode):
  1. 全シート名を取得
  2. シートごとに全セル読み取り
  3. None除去・文字列化
  4. "--- シート: シート名 ---" で区切って連結
```

---

## 6. MCP Server 詳細設計

### 6.1 プロトコル実装

```python
# .claude/mcp/pipeline_server.py
# MCP Protocol over stdio (JSON-RPC 2.0)

Request:  {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
           "params": {"name": "tool_name", "arguments": {...}}}

Response: {"jsonrpc": "2.0", "id": 1,
           "result": {"content": [{"type": "text", "text": "..."}]}}

Error:    {"jsonrpc": "2.0", "id": 1,
           "error": {"code": -32601, "message": "..."}}
```

### 6.2 ツール定義フォーマット

```python
TOOLS = {
    "tool_name": {
        "description": "ツール説明",
        "inputSchema": {
            "type": "object",
            "properties": { ... }
        },
        "handler": tool_function  # 実装関数への参照
    }
}
```

### 6.3 各ツールの入出力仕様

| ツール名 | 必須引数 | 任意引数 | 戻り値 |
|---------|---------|---------|--------|
| run_pipeline | input_dir, model | skip_review, skip_advice, skip_export | {success, returncode, stdout, stderr} |
| extract_case | input_path | output_path, model | {success, caseId, title, companyName, confidence} |
| review_case | case_id または json_path | model | {success, caseId, reviewResult, issues} |
| advise_case | case_id または json_path | model | {success, caseId, industrySuggestions, categorySuggestions} |
| export_results | — | output_path, format | {success, outputPath} |
| get_status | — | — | {inputFiles, extracted, reviewed, advised, summary} |
| list_cases | — | status | {cases: [...], total: N} |
| validate_schema | — | json_dir | {total, valid, errors, details} |

---

## 7. ワークフロー詳細設計

### 7.1 thorough-extraction.js

**目的**: 単一案件を高精度で抽出する（複数エージェント並列）

**フロー**:
```
Phase 1: テキスト準備 - ファイルからテキスト抽出
    │
Phase 2: 並列抽出 - 3視点（網羅性/正確性/構造化）で同時抽出
    │  agent() × 3 (parallel)
    │
Phase 3: 結果合成 - 最良結果を選定 + マージ
    │  agent() × 1（合成スペシャリスト）
    │
Phase 4: 検証ループ（最大3回）
    │  3検証器（網羅性/正確性/整合性）が並列チェック
    │  → FAIL時のみ再抽出+フィードバック反映
    │
Phase 5: 結果出力
```

**エラー処理**:
- 全抽出失敗 → `{error: "全ての抽出が失敗しました"}`
- 検証器がNone → filter(Boolean) で除外
- 合成失敗 → 最初の有効結果でフォールバック

### 7.2 batch-review.js

**目的**: 全抽出済み案件を並列レビュー + 集計

**フロー**:
```
Phase 1: 案件スキャン - JSONファイル一覧取得
    │
Phase 2: 並列レビュー - pipeline() で全案件レビュー
    │  Stage 1: agent() で各案件レビュー（並列）
    │  Stage 2: 結果の要約・フィルタリング
    │
Phase 3: アドバイス - FAIL以外を対象にAI提案（並列）
    │
Phase 4: 集計・出力 - 統計サマリー生成
```

### 7.3 full-audit.js

**目的**: システム全体の品質監査

**フロー**:
```
Phase 1: インベントリ - 全ディレクトリのファイル数調査
    │
Phase 2: 品質分析 - 全JSONのconfidence集計 + 問題パターン特定
    │
Phase 3: ボトルネック分析 - 変換率計算 + 改善点提案
    │
Phase 4: レポート生成 - Markdown形式で監査レポート作成
```
