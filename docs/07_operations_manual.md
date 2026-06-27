# 案件情報抽出・レビュー・エクスポートシステム 運用マニュアル

| 項目 | 内容 |
|------|------|
| 文書番号 | OPS-001 |
| バージョン | 2.1.0 |
| 作成日 | 2026-06-27 |
| 関連文書 | REQ-001, ARC-001, DET-001, DAT-001 |

---

## 改訂履歴

| 版 | 日付 | 変更内容 | 作成者 |
|----|------|---------|--------|
| 1.0.0 | 2026-06-20 | 初版作成 | Howard |
| 2.0.0 | 2026-06-27 | 多フォーマット対応・分析機能追加・マルチケース対応 | Jason |
| 2.1.0 | 2026-06-27 | HTML/CSV/EML/MSG/PPTX/RTF対応、画像メタデータ分析、横断分析レポート | Jason |

---

## 目次

1. [システム概要](#1-システム概要)
2. [環境構築](#2-環境構築)
3. [ディレクトリ構成](#3-ディレクトリ構成)
4. [対応ファイル形式](#4-対応ファイル形式)
5. [パイプライン実行手順](#5-パイプライン実行手順)
6. [個別エージェントの使い方](#6-個別エージェントの使い方)
7. [マルチケース抽出（複数案件）](#7-マルチケース抽出複数案件)
8. [画像分析機能](#8-画像分析機能)
9. [横断分析レポート](#9-横断分析レポート)
10. [MCPツール from Claude Code](#10-mcpツール-from-claude-code)
11. [出力フォーマット](#11-出力フォーマット)
12. [品質評価基準](#12-品質評価基準)
13. [障害対応・トラブルシューティング](#13-障害対応トラブルシューティング)
14. [メンテナンス](#14-メンテナンス)
15. [付録：設定ファイルリファレンス](#15-付録設定ファイルリファレンス)

---

## 1. システム概要

### 1.1 目的

日本語の募集案件ドキュメント（求人票・案件一覧表・メール・Webページ等）からAI（DeepSeek/Claude API）を使って構造化データを抽出し、品質レビュー・業種提案を行い、Excel/JSONに出力するシステム。人材業界の案件情報整理業務を自動化する。

### 1.2 アーキテクチャ

```
[入力] input/ (全19形式対応)
    │
    ▼
[Step 1] ocr_helper.py ── テキスト抽出・OCR
    │                      PDF/画像/Word/Excel/HTML/CSV/メール/PPT/RTF…
    ▼
[Step 2] extractor.py ─── AIで構造化JSON抽出
    │                      DeepSeek/Claude API + スキーマ検証
    ▼
[Step 3a] reviewer.py ─── 品質レビュー (PASS/WARN/FAIL)
    │
[Step 3b] advisor.py ──── 業種・職種のAI提案
    │
[Step 4] exporter.py ──── Excel(5シート) + 統合JSON出力
    │
[Step 5] analyst.py ───── 全案件横断分析レポート
    │
    ▼
[出力] output/excel/cases_summary.xlsx
      output/consolidated/consolidated_data.json
      output/analysis/analysis_report.json
```

### 1.3 4つのエージェント（Python）

| Agent | ファイル | 役割 | temperature |
|-------|---------|------|-------------|
| Extractor | `agents/extractor.py` | 文書→構造化JSON抽出（マルチケース対応） | 0.1 |
| Reviewer | `agents/reviewer.py` | 抽出品質の検証（4軸チェック） | 0.2 |
| Advisor | `agents/advisor.py` | 業種・カテゴリ不明時にAI提案 | 0.3 |
| Exporter | `agents/exporter.py` | 5シートExcel + 統合JSONに出力 | 0.1 |
| Analyst | `agents/analyst.py` | 全案件の横断統計・トレンド分析 | — |

### 1.4 使用モデル

デフォルトでは `deepseek-chat`（DeepSeek）を使用。Anthropic Claude互換APIを通じて通信する。`settings.json` または `--model` オプションで変更可能。

| 環境変数 | 値（デフォルト） | 説明 |
|----------|----------------|------|
| `ANTHROPIC_AUTH_TOKEN` | `sk-...` | APIキー |
| `ANTHROPIC_BASE_URL` | `https://api.deepseek.com/anthropic` | APIエンドポイント |
| `ANTHROPIC_MODEL` | `deepseek-chat` | デフォルトモデル |

---

## 2. 環境構築

### 2.1 前提条件

- **OS**: macOS（推奨）/ Linux
- **Python**: 3.10+
- **APIキー**: DeepSeek API または Anthropic Claude API
- **Tesseract OCR**: 画像からのテキスト抽出に必要（任意）

### 2.2 インストール手順

```bash
# 1. リポジトリのクローン/移動
cd /path/to/ses-match

# 2. 仮想環境作成（推奨）
python3 -m venv .venv
source .venv/bin/activate

# 3. 依存パッケージインストール
pip install -r requirements.txt

# 4. Tesseract OCRインストール（画像/スキャンPDF対応時のみ）
brew install tesseract tesseract-lang
# 確認: tesseract --list-langs で jpn/jpn_vert が表示されること

# 5. .doc対応（旧Word形式、Macのみ）
brew install antiword catdoc

# 6. APIキー設定
export ANTHROPIC_API_KEY="sk-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
# または .env ファイルに記載して読み込む
```

### 2.3 APIキーの設定方法

```bash
# 方法A: 環境変数（推奨）
export ANTHROPIC_API_KEY="sk-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"

# 方法B: .claude/settings.json の env セクション
# "env": { "ANTHROPIC_AUTH_TOKEN": "sk-..." }

# 方法C: 実行時引数
bash scripts/run_pipeline.sh input/ --api-key sk-...
```

### 2.4 DeepSeek（非Claude）利用時の設定

`settings.json` で以下のように設定することで、Anthropic互換APIを通じてDeepSeekを使用できる：

```json
{
  "env": {
    "ANTHROPIC_AUTH_TOKEN": "sk-...",
    "ANTHROPIC_BASE_URL": "https://api.deepseek.com/anthropic",
    "ANTHROPIC_MODEL": "deepseek-chat",
    "CLAUDE_CODE_MAX_OUTPUT_TOKENS": "32000"
  }
}
```

注意：DeepSeek API は長時間リクエストに **ストリーミング（stream=True）** が必須。全エージェントがストリーミング対応済み。

---

## 3. ディレクトリ構成

```
ses-match/
├── .claude/
│   ├── settings.json              # Claude Code 設定（モデル・パーミッション・MCP）
│   ├── mcp/pipeline_server.py     # MCPツールサーバー（8ツール）
│   ├── workflows/                 # 高精度ワークフロー定義
│   │   ├── thorough-extraction.js # 3視点抽出+検証ループ
│   │   ├── batch-review.js        # 並列レビュー+集計
│   │   └── full-audit.js          # 完全品質監査
│   ├── skills/                    # スキル定義
│   └── commands/                  # スラッシュコマンド定義
├── agents/
│   ├── __init__.py
│   ├── extractor.py               # 抽出エージェント（マルチケース対応）
│   ├── reviewer.py                # レビューエージェント
│   ├── advisor.py                 # アドバイスエージェント
│   ├── exporter.py                # 出力エージェント（5シートExcel）
│   └── analyst.py                 # 分析エージェント ★新規
├── scripts/
│   ├── run_pipeline.sh            # パイプライン実行スクリプト
│   ├── ocr_helper.py              # OCR/テキスト抽出（全19形式対応）
│   └── docs_to_excel.py           # ドキュメント→Excel変換（補助）
├── schemas/
│   └── case_schema.json           # 案件JSONスキーマ
├── prompts/
│   ├── extract_prompt.md          # 抽出プロンプト（マルチケースルール含む）
│   ├── review_prompt.md           # レビュープロンプト
│   └── advise_prompt.md           # アドバイスプロンプト
├── input/                         # ★ 案件ファイルをここに配置
├── output/
│   ├── text/                      # テキスト抽出結果
│   ├── json/                      # 抽出JSON（マルチケースは _01.json _02.json…）
│   ├── review/                    # レビューレポート
│   ├── advice/                    # アドバイス結果
│   ├── excel/                     # Excel出力（5シート）
│   ├── consolidated/              # 統合JSON
│   └── analysis/                  # 横断分析レポート ★新規
├── requirements.txt               # Python依存関係
├── CLAUDE.md                      # プロジェクトガイド
└── .gitignore
```

---

## 4. 対応ファイル形式

| No | 形式 | 拡張子 | 処理エンジン | 備考 |
|----|------|--------|-------------|------|
| 1 | PDF | `.pdf` | PyMuPDF (fitz) + OCR fallback | `--ocr` フラグでスキャンPDF対応 |
| 2 | 画像 | `.png .jpg .jpeg .tiff .tif .bmp` | Tesseract OCR (jpn+jpn_vert) | マルチページTIFF対応 |
| 3 | Word(新) | `.docx` | python-docx | 段落 + テーブル抽出 |
| 4 | Word(旧) | `.doc` | antiword → textutil → catdoc | Mac標準ツール |
| 5 | Excel | `.xlsx .xls` | openpyxl | 全シート読み取り |
| 6 | テキスト | `.txt` | UTF-8直接読込 | |
| 7 | Markdown | `.md` | UTF-8直接読込 | |
| **8** | **HTML** | **`.html .htm`** | **lxml.html** | **script/style除去** |
| **9** | **CSV** | **`.csv`** | **標準csv** | **UTF-8/Shift-JIS自動判別** |
| **10** | **メール** | **`.eml`** | **標準email** | **件名/送信元/本文抽出** |
| **11** | **Outlook** | **`.msg`** | **extract-msg** | **件名/本文抽出** |
| **12** | **PowerPoint** | **`.pptx`** | **python-pptx** | **全スライド + テーブル** |
| **13** | **RTF** | **`.rtf`** | **striprtf + textutil** | **ライブラリ→Mac標準の順** |

**太字** = 本バージョンで新規追加

---

## 5. パイプライン実行手順

### 5.1 クイックスタート

```bash
# 案件ファイルを input/ に配置したら：
cd /path/to/ses-match
source .venv/bin/activate
export ANTHROPIC_API_KEY="sk-..."

bash scripts/run_pipeline.sh input/
```

### 5.2 全5ステップの流れ

```
Step 1: テキスト抽出 (OCR)   ocr_helper.py   → output/text/*.txt
Step 2: AI構造化抽出          extractor.py    → output/json/*.json
Step 3a: 品質レビュー         reviewer.py     → output/review/*_review.json
Step 3b: 業種アドバイス       advisor.py      → output/advice/*_advice.json
Step 4: Excel/JSON出力       exporter.py     → output/excel/ + output/consolidated/
Step 5: 横断分析             analyst.py      → output/analysis/analysis_report.json
```

### 5.3 オプション一覧

```bash
bash scripts/run_pipeline.sh [input_dir] [options]

# スキップ系
--skip-ocr          # OCRスキップ（既存テキストファイルのみ処理）
--skip-review       # レビュー工程をスキップ
--skip-advice       # アドバイス工程をスキップ
--skip-export       # Excel/JSON出力をスキップ
--skip-analysis     # 横断分析をスキップ
--extract-only      # 抽出のみ（上記4つを一括スキップ）

# モデル指定
--model deepseek-chat        # 使用AIモデル
--api-key sk-...             # APIキー（環境変数代替）

# 画像分析
--analyze-images   # 画像の一括メタデータ分析を実行

# ヘルプ
--help
```

### 5.4 使用例

```bash
# 全自動
bash scripts/run_pipeline.sh input/

# 抽出＋出力のみ（レビュー・アドバイス・分析スキップ）
bash scripts/run_pipeline.sh input/ --extract-only

# 特定モデル指定（Claude）
bash scripts/run_pipeline.sh input/ --model claude-sonnet-4-6

# 新規ファイルのみ処理
# 既存outputを削除してから実行：
rm -rf output/
bash scripts/run_pipeline.sh input/

# 画像分析付き
bash scripts/run_pipeline.sh input/ --analyze-images
```

### 5.5 注意事項

- 既に出力済みのファイルは自動スキップされる（再実行時）
- 完全に新規実行したい場合は `rm -rf output/` で全削除してから実行
- 大量ファイルの場合、APIのレート制限に注意
- マルチケース（1ファイル複数案件）は自動検出される

---

## 6. 個別エージェントの使い方

各エージェントは独立して実行可能。パイプラインを通さず個別に使う場合の手順。

### 6.1 テキスト抽出（ocr_helper.py）

```bash
python3 scripts/ocr_helper.py --input input/sample.pdf --output output/text/sample.txt

# オプション
--lang jpn              # OCR言語（デフォルト: jpn）
--ocr                   # PDFにOCRを試行（スキャンPDF用）
--metadata image.jpg    # 画像メタデータをJSON表示
--analyze-images ./dir/ # 画像一括分析
```

### 6.2 構造化抽出（extractor.py）

```bash
# 単一ファイル
python3 agents/extractor.py \
    -i output/text/sample.txt \
    -o output/json/sample.json \
    --model deepseek-chat

# 一括処理
python3 agents/extractor.py \
    --input-dir output/text \
    --output-dir output/json \
    --model deepseek-chat
```

### 6.3 レビュー（reviewer.py）

```bash
# 単一ファイル
python3 agents/reviewer.py \
    -i output/json/sample.json \
    --original output/text/sample.txt \
    -o output/review/sample_review.json

# 一括処理
python3 agents/reviewer.py \
    --input-dir output/json \
    --original-dir output/text \
    --output-dir output/review
```

### 6.4 アドバイス（advisor.py）

```bash
python3 agents/advisor.py \
    --input-dir output/json \
    --text-dir output/text \
    --output-dir output/advice
```

### 6.5 エクスポート（exporter.py）

```bash
# 標準
python3 agents/exporter.py

# 出力先指定
python3 agents/exporter.py \
    --json-dir output/json \
    --review-dir output/review \
    --advice-dir output/advice \
    --output output/excel/cases_summary.xlsx

# JSONのみ
python3 agents/exporter.py --no-excel

# Excelのみ
python3 agents/exporter.py --no-json
```

### 6.6 横断分析（analyst.py）

```bash
python3 agents/analyst.py \
    --json-dir output/json \
    --output output/analysis/analysis_report.json
```

---

## 7. マルチケース抽出（複数案件）

1つのファイルに複数の募集案件が含まれる場合、AIが自動検出して個別に分割保存する。

### 7.1 検出パターン

AIは以下の5パターンでマルチケースを検出する：

| パターン | 例 | 対応ファイル |
|---------|-----|-------------|
| 区切り線分離 | `-----` `***` `===` で区切られたセクション | テキスト、MD |
| テーブル形式 | Excelの各行が個別案件 | Excel一覧 |
| 番号付きリスト | `1.` `2.` `3.` `No.1` `No.2` | テキスト、MD |
| 案件名の繰り返し | 「案件名」見出しが複数回出現 | MD、テキスト |
| Excelシート構造 | 列見出し（案件名/企業名/給与/スキル） | Excel |

### 7.2 出力ファイル命名規則

マルチケース検出時は連番ファイルで出力：

```
元ファイル: 7月SAP案件一覧_0610.xlsx
  → output/json/7月SAP案件一覧_0610_01.json
  → output/json/7月SAP案件一覧_0610_02.json
  → output/json/7月SAP案件一覧_0610_03.json
  ...
```

- レビューファイル: `7月SAP案件一覧_0610_01_review.json`
- アドバイスファイル: `7月SAP案件一覧_0610_01_advice.json`
- reviewer.py / advisor.py は `_NN` サフィックスから元テキストを自動解決する

### 7.3 制約事項

- 大量案件を含むExcel（30件超）ではAPIトークン消費が大きい
- 会社名（companyName）が明記されていない一覧形式の場合、スキーマ検証警告が出力される
- 各案件の `caseId` は個別に自動採番される

---

## 8. 画像分析機能

### 8.1 画像メタデータ抽出

```bash
python3 scripts/ocr_helper.py --metadata input/sample.jpg
```

出力例:
```json
{
  "fileName": "sample.jpg",
  "format": "JPEG",
  "width": 1920,
  "height": 1080,
  "dpi": [200, 200],
  "mode": "RGB",
  "quality": {
    "quality": "カラー (OK)",
    "verdict": "互換",
    "issues": ["中程度DPI"]
  }
}
```

取得できるメタデータ：
- ファイルサイズ / フォーマット / カラーモード
- 幅・高さ・アスペクト比
- DPI（解像度）
- EXIF情報（撮影日時・機種名・向き）
- マルチページTIFFのページ数
- 品質判定（OCR適性評価）

### 8.2 画像品質判定

自動判定される品質レベル：

| 条件 | 判定 |
|------|------|
| 800x600未満 / DPI<100 | 注意（低品質） |
| 1200x800以上 / DPI>=200 | 互換（OCR最適） |
| CMYK形式 | 注意（RGB変換推奨） |
| グレースケール/白黒 | OCR向き |

### 8.3 画像一括分析

```bash
python3 scripts/ocr_helper.py --analyze-images ./input/
# またはパイプライン内で
bash scripts/run_pipeline.sh input/ --analyze-images
```

### 8.4 マルチページTIFF対応

複数フレームを含むTIFFファイルは自動検出され、ページごとにOCR処理される。

---

## 9. 横断分析レポート

### 9.1 概要

`agents/analyst.py` が全抽出JSONを分析し、以下の統計情報をJSONで出力：

| 分析項目 | 内容 |
|---------|------|
| 業種分布 | 業種カテゴリ別の件数・割合 |
| 職種分布 | 職種カテゴリ別の件数・割合 |
| スキル頻度 | 必須/歓迎スキルの出現頻度TOP20 |
| 給与統計 | 平均給与（最小/最大/平均値） |
| リモート比率 | リモート可/不可の件数と割合 |
| 信頼度統計 | 平均/最小/最大 confidence |
| レビュー分布 | PASS/WARN/FAILの分布 |
| ファイル形式 | 形式別の内訳 |
| 抽出推移 | 月別の抽出案件数 |

### 9.2 出力ファイル

```json
// output/analysis/analysis_report.json
{
  "totalCases": 39,
  "generatedAt": "2026-06-27T08:49:26",
  "industryDistribution": {
    "IT・通信": 25,
    "金融・保険": 5,
    ...
  },
  "topSkills": {
    "SAP ABAP": 8,
    "Python": 5,
    ...
  },
  "confidenceStats": {
    "avg": 0.85,
    "min": 0.35,
    "max": 0.98
  },
  "remoteRatio": {
    "total": 39,
    "remoteAllowed": 15,
    "remotePercentage": 38.5
  }
}
```

### 9.3 Excelでの参照

エクスポート時のExcelには **「分析統計」** と **「ファイル分析」** の2シートが含まれる（5シート構成のうち4・5番目）。

---

## 10. MCPツール from Claude Code

Claude Code からパイプライン操作を行うためのMCPツールが利用可能。

### 10.1 MCPサーバー起動確認

```bash
python3 .claude/mcp/pipeline_server.py
# 正常起動時: stderrに [MCP] Starting MCP server... と表示
```

### 10.2 利用可能ツール一覧（8ツール）

| ツール名 | 機能 |
|---------|------|
| `run_pipeline` | 全自動パイプライン実行 |
| `extract_case` | 単一案件の抽出 |
| `review_case` | 単一案件のレビュー |
| `advise_case` | 業種・職種のAI提案 |
| `export_results` | Excel/JSONエクスポート |
| `get_status` | パイプライン状態取得 |
| `list_cases` | 案件一覧取得 |
| `validate_schema` | JSONスキーマ検証 |
| `run_analysis` | **★新規** 全案件横断分析 |

### 10.3 run_analysis ツール使用例

```json
{
  "json_dir": "output/json",
  "output_path": "output/analysis/analysis_report.json"
}
// レスポンス:
{
  "success": true,
  "totalCases": 39,
  "avgConfidence": 0.85,
  "topSkills": ["ABAP", "Python", ...],
  "industryCount": 8
}
```

---

## 11. 出力フォーマット

### 11.1 Excelファイル（5シート）

`output/excel/cases_summary.xlsx`

| シート名 | 内容 | 行数目安 |
|---------|------|---------|
| 案件一覧 | 全案件の22列一覧（案件ID/案件名/企業名/給与/スキル…） | 案件数+1 |
| レビューレポート | レビュー結果（総合評価/問題フィールド/推奨アクション） | レビュー数+1 |
| アドバイスサマリー | AI提案（業種/職種/確信度/根拠） | 提案数+1 |
| **分析統計** | **★新規** 業種分布/職種分布/スキル頻度 | カテゴリ数+1 |
| **ファイル分析** | **★新規** ファイル形式内訳/信頼度/リモート比率/レビュー分布 | 形式数+数行 |

- レビュー評価に応じた色分け（PASS=緑 / WARN=黄 / FAIL=赤）
- オートフィルター、先頭行固定
- 日本語フォント（Yu Gothic UI）使用

### 11.2 統合JSON

`output/consolidated/consolidated_data.json`

```json
{
  "exportDate": "2026-06-27T...",
  "totalCases": 39,
  "summary": {
    "total": 39,
    "reviewed": 39,
    "passCount": 3,
    "warnCount": 18,
    "failCount": 17
  },
  "analysis": {           // ★新規: 横断分析データ
    "industryDistribution": {...},
    "topSkills": {...},
    "confidenceStats": {...}
  },
  "cases": [...],          // 全案件のフラット行データ
  "reviews": [...],        // 全レビュー結果
  "advice": [...]          // 全アドバイス結果
}
```

### 11.3 分析レポートJSON

`output/analysis/analysis_report.json` — エクスポートとは独立した詳細分析データ。

---

## 12. 品質評価基準

### 12.1 レビュー評価（3段階）

| 評価 | 意味 | 基準 |
|------|------|------|
| **PASS** | 問題なし | 必須項目が全て抽出され、誤差なし |
| **WARN** | 軽微な問題 | 1-2件の非必須項目欠落・軽微な不一致 |
| **FAIL** | 重大な問題 | 必須項目欠落・数値誤り・企業名誤り・捏造情報 |
| **ERROR** | 技術的問題 | OCR失敗・APIエラー・JSONパース失敗 |

### 12.2 4軸チェック項目

| 軸 | チェック内容 |
|----|------------|
| 網羅性（Completeness） | 文書の全情報が抽出されているか |
| 正確性（Accuracy） | 数値・固有名詞・日付が正確か |
| 整合性（Consistency） | 必須項目が全て埋まっているか、矛盾がないか |
| バイアス（Bias） | 推測・捏造・主観が含まれていないか |

### 12.3 スキーマ検証

全抽出JSONは `schemas/case_schema.json` に対してバリデーションされる。8つの必須フィールド：
`caseId`, `title`, `companyName`, `industry`, `category`, `location`, `jobDescription`, `confidence`

---

## 13. 障害対応・トラブルシューティング

### 13.1 エラー種別と対応手順

| 症状 | 原因 | 確認方法 | 対応 |
|------|------|---------|------|
| APIキー未設定 | `ANTHROPIC_API_KEY` 未設定 | `echo $ANTHROPIC_API_KEY` | `export ANTHROPIC_API_KEY=sk-...` |
| APIエラー（401） | キー無効/期限切れ | APIダッシュボード確認 | キー再発行 |
| APIエラー（長時間） | ストリーミング未使用 | エラーメッセージ確認 | `stream=True` 設定確認 |
| `JSONパース失敗` | AIが不正JSONを生成 | 生レスポンス確認 | 再実行（max_tokens増） |
| OCR処理失敗 | tesseract未インストール | `which tesseract` | `brew install tesseract tesseract-lang` |
| モジュールエラー | pip未インストール | `python -c "import モジュール名"` | `pip install -r requirements.txt` |
| テキスト抽出空 | 未対応形式 | ファイル形式確認 | ocr_helper.py の対応形式を確認 |
| マルチケース未分割 | プロンプト不一致 | 生レスポンス確認 | extract_prompt.md のルール確認 |
| ファイルが見つからない | `_NN`サフィックス不一致 | ファイル名確認 | reviewer/advisor のパターン確認 |

### 13.2 緊急対応フロー

```
問題発生
    ▼
1. エラーメッセージを確認
    ├── API問題 → APIキー・APIステータス確認
    ├── ファイル問題 → ファイルの存在・形式確認
    ├── 抽出品質問題 → プロンプト・スキーマ確認
    └── システム問題 → ログ確認
    ▼
2. 対応後、リトライ
    ├── 成功 → 通常運用再開
    └── 失敗 → エラーログを保存して管理者連絡
```

### 13.3 よくある問題と解決策

| # | 問題 | 解決策 |
|---|------|--------|
| 1 | TesseractNotFoundError | `brew install tesseract tesseract-lang` |
| 2 | ModuleNotFoundError: anthropic | `pip install anthropic` |
| 3 | Streaming is required | `stream=True` を `.create()` に追加（全エージェント対応済み） |
| 4 | MCPサーバーが応答しない | `python3 .claude/mcp/pipeline_server.py` を直接実行して確認 |
| 5 | OCR精度が悪い | 画像解像度300dpi以上を確認、`--lang jpn` 指定 |
| 6 | 抽出結果が空 | `output/text/` の抽出結果が空でないか確認 |
| 7 | 処理が遅い | APIレスポンスタイム確認。大量ファイルはバッチ分割 |
| 8 | JSONパースに失敗する | `max_tokens=32768` を確認（マルチケースは大量トークン消費） |
| 9 | Excelシートが開けない | openpyxlのバージョン確認: `pip install openpyxl --upgrade` |

---

## 14. メンテナンス

### 14.1 定期タスク

| タスク | 頻度 | 内容 |
|-------|------|------|
| 出力ファイル整理 | 週1回 | `output/` の古いデータをアーカイブ |
| 依存パッケージ更新 | 月1回 | `pip install --upgrade -r requirements.txt` |
| API使用量確認 | 月1回 | DeepSeek/Claude APIダッシュボード確認 |
| 品質監査 | 月1回 | 全案件の傾向分析と問題点洗い出し |
| Gitコミット | 随時 | `git add -A && git commit -m "..."` |
| プロンプト見直し | 月1回 | 抽出精度低下がないか確認 |

### 14.2 データ整理コマンド

```bash
# 全出力クリア（新規実行前）
rm -rf output/

# アーカイブ
tar czf "backups/data_$(date +%Y%m%d).tar.gz" output/

# 特定の出力のみクリア
rm -f output/text/*.txt
rm -f output/json/*.json
rm -f output/review/*.json
```

### 14.3 品質監査の実行

```bash
# 簡易状態確認
echo "JSON: $(ls output/json/*.json 2>/dev/null | wc -l)"
echo "レビュー: $(ls output/review/*.json 2>/dev/null | wc -l)"
echo "アドバイス: $(ls output/advice/*.json 2>/dev/null | wc -l)"

# 分析レポート参照
python3 -c "import json; d=json.load(open('output/analysis/analysis_report.json')); print(f'全{d[\"totalCases\"]}件 / 信頼度平均{d[\"confidenceStats\"][\"avg\"]}')"

# レビューサマリー
python3 -c "
import json, glob
from collections import Counter
c = Counter()
for f in glob.glob('output/review/*.json'):
    d = json.load(open(f))
    c[d.get('reviewResult','UNKNOWN')] += 1
print(dict(c))
"
```

---

## 15. 付録：設定ファイルリファレンス

### 15.1 `.claude/settings.json`

主要設定項目：

| パス | 説明 |
|------|------|
| `env.ANTHROPIC_AUTH_TOKEN` | APIキー |
| `env.ANTHROPIC_BASE_URL` | APIエンドポイント |
| `project.supportedFormats` | 対応ファイル形式一覧 |
| `agentDefaults.*.model` | 各エージェントの使用モデル |
| `mcpServers` | MCPサーバー設定 |

### 15.2 `schemas/case_schema.json`

案件JSONのデータスキーマ。19のプロパティ（8必須）を定義。新フィールド追加時はここに追記し、各プロンプトにも反映する。

### 15.3 `prompts/` 以下

| ファイル | 役割 | 編集時の注意 |
|---------|------|------------|
| `extract_prompt.md` | 抽出指示 | マルチケースルールを含む。出力フォーマット変更注意 |
| `review_prompt.md` | レビュー指示 | チェック軸・評価基準の変更時 |
| `advise_prompt.md` | アドバイス指示 | 業種/職種カテゴリ一覧の変更時 |

---

> 文書管理: OPS-001 v2.1.0 | 最終更新: 2026-06-27
> 関連文書: [PRD](PRD.md) · [要件定義書](01_requirements.md) · [基本設計書](02_architecture.md) · [データモデル](04_database_schema.md)
