# 案件情報抽出・レビュー・エクスポートシステム

## 基本設計書 / アーキテクチャ設計書

| 項目 | 内容 |
|------|------|
| 文書番号 | ARC-001 |
| バージョン | 1.0.0 |
| 作成日 | 2026-06-20 |
| 関連文書 | PRD.md, REQ-001, DET-001 |

---

## 改訂履歴

| 版 | 日付 | 変更内容 | 作成者 |
|----|------|---------|--------|
| 1.0.0 | 2026-06-20 | 初版作成 | Howard |

---

## 目次

1. [システムアーキテクチャ](#1-システムアーキテクチャ)
2. [レイヤー構成](#2-レイヤー構成)
3. [モジュール構成](#3-モジュール構成)
4. [データフロー](#4-データフロー)
5. [エージェント設計](#5-エージェント設計)
6. [インターフェース設計](#6-インターフェース設計)
7. [エラーハンドリング設計](#7-エラーハンドリング設計)
8. [セキュリティ設計](#8-セキュリティ設計)

---

## 1. システムアーキテクチャ

### 1.1 アーキテクチャ概要

本システムは **パイプライン型アーキテクチャ** を採用し、各処理ステージが直列に接続される。

```
[入力層] → [処理層] → [AI処理層] → [品質検証層] → [出力層]
```

各層は疎結合で、独立したモジュールとして実装される。

### 1.2 全体構成図

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Claude Code (CLI)                            │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ │
│  │ /extract │ │ /review  │ │ /advise  │ │ /export  │ │ /pipeline│ │
│  └─────┬────┘ └────┬─────┘ └────┬─────┘ └────┬─────┘ └────┬─────┘ │
│        │            │            │            │            │       │
│  ┌─────┴────────────┴────────────┴────────────┴────────────┴─────┐ │
│  │                    MCP Server (pipeline-mcp)                   │ │
│  │   run_pipeline  extract_case  review_case  advise_case  ...   │ │
│  └───────────────────────────────────────────────────────────────┘ │
└─────────────────────────────┬───────────────────────────────────────┘
                              │
┌─────────────────────────────▼──────────────────────────────────────┐
│                         Python Engine                               │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  scripts/ocr_helper.py          [ファイル処理層]              │  │
│  │  - ファイル種別自動判別                                      │  │
│  │  - PDF/画像/Word/Excel → テキスト変換                        │  │
│  └──────────────────────────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  agents/extractor.py           [AI抽出層]                     │  │
│  │  agents/reviewer.py            [品質検証層]                    │  │
│  │  agents/advisor.py             [アドバイス層]                  │  │
│  │  agents/exporter.py            [出力層]                       │  │
│  └──────────────────────────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  External: Claude API (anthropic-ai)                         │  │
│  └──────────────────────────────────────────────────────────────┘  │
└────────────────────────────────────────────────────────────────────┘
```

### 1.3 アーキテクチャパターン

| パターン | 採用理由 |
|---------|---------|
| パイプラインアーキテクチャ | 各ステージが独立し、段階的に処理を進めるため |
| エージェントパターン | AI処理を役割ごとに分離し、交換可能にするため |
| MCPサーバーパターン | Claude Code からのツール呼び出しを標準化するため |
| プラグイン形式 | ファイル形式の追加を容易にするため |

---

## 2. レイヤー構成

### 2.1 4層アーキテクチャ

| 層 | 名称 | 担当モジュール | 責務 |
|----|------|--------------|------|
| Layer 1 | プレゼンテーション層 | Claude Code CLI / MCP | ユーザーインターフェース |
| Layer 2 | ファイル処理層 | scripts/ocr_helper.py | ファイル入出力・テキスト変換 |
| Layer 3 | AI処理層 | agents/*.py | Claude API との連携・データ変換 |
| Layer 4 | データ永続化層 | output/ | JSON/Excel ファイル保存 |

### 2.2 依存関係

```
Layer 1 (CLI) ──→ Layer 2 (ファイル処理) ──→ Layer 3 (AI処理) ──→ Layer 4 (永続化)
       │                    │                      │
       └──── MCP ───────────┘                      │
                                                    │
                                              Claude API (外部)
```

- 各層は自身より下位の層のみに依存する
- 層間の通信はファイル経由で行う（疎結合）
- MCPはLayer 1とLayer 2の間のブリッジとして機能

---

## 3. モジュール構成

### 3.1 モジュール一覧

| モジュール名 | ファイル | 規模（行数） | 責務 |
|------------|---------|------------|------|
| OCR Helper | scripts/ocr_helper.py | ~270 | 12形式からのテキスト抽出 |
| Pipeline Runner | scripts/run_pipeline.sh | ~300 | パイプライン自動実行 |
| Extractor | agents/extractor.py | ~280 | Claude API 抽出処理 |
| Reviewer | agents/reviewer.py | ~200 | 品質レビュー処理 |
| Advisor | agents/advisor.py | ~190 | カテゴリアドバイス処理 |
| Exporter | agents/exporter.py | ~430 | Excel/JSON出力処理 |
| MCP Server | .claude/mcp/pipeline_server.py | ~570 | MCPツール提供 |
| Workflow(抽出) | .claude/workflows/thorough-extraction.js | ~445 | 高精度抽出 |
| Workflow(レビュー) | .claude/workflows/batch-review.js | ~325 | 一括レビュー |
| Workflow(監査) | .claude/workflows/full-audit.js | ~265 | 品質監査 |

### 3.2 モジュール間インターフェース

| 呼出元 | 呼出先 | 受け渡しデータ | 方式 |
|--------|--------|--------------|------|
| run_pipeline.sh | ocr_helper.py | ファイルパス | CLI引数 |
| run_pipeline.sh | extractor.py | ディレクトリパス | CLI引数 |
| run_pipeline.sh | reviewer.py | ディレクトリパス | CLI引数 |
| run_pipeline.sh | advisor.py | ディレクトリパス | CLI引数 |
| run_pipeline.sh | exporter.py | (オプション) | CLI引数 |
| MCP Server | 各agent(.py) | 引数dict | subprocess呼出 |
| extractor.py | Claude API | テキスト+プロンプト | HTTP (SDK) |
| reviewer.py | Claude API | JSON+テキスト+プロンプト | HTTP (SDK) |
| advisor.py | Claude API | JSON+テキスト+プロンプト | HTTP (SDK) |

---

## 4. データフロー

### 4.1 メインデータフロー

```
[入力] input/sample.pdf
    │ サイズ: 最大100MB
    │ 形式: 12種対応
    ▼
[OCR Helper] detect_file_type() で自動判別
    │ 判別後、各専用パーサーにディスパッチ
    ▼
[extract_text()] → output/text/sample.txt（UTF-8）
    │ 文字数制限: なし（全量抽出）
    ▼
[Extractor Agent] Claude API / 19フィールド抽出
    │ Temperature: 0.1 / 8192 tokens
    ▼
[スキーマバリデーション] jsonschema 準拠チェック
    │
    ├── OK → output/json/20240620-001.json
    │
    └── WARN → 警告表示（処理継続）
    │
    ▼
[Reviewer Agent] 4観点レビュー
    │ Temperature: 0.2 / 4096 tokens
    ▼
output/review/20240620-001_review.json

[Advisor Agent] 業種/職種提案
    │ Temperature: 0.3 / 4096 tokens
    ▼
output/advice/20240620-001_advice.json

[Exporter Agent] 統合処理
    ▼
output/excel/cases_summary.xlsx（3シート）
output/consolidated/consolidated_data.json
```

### 4.2 例外フロー

```
ファイル破損 / フォーマット異常
    │
    ▼
[ocr_helper.py]
    │ エラーメッセージを返す（"[ERROR] ..."）
    │ 処理は中断せず次のファイルへ
    ▼
run_pipeline.sh が [WARN] を出力して継続

Claude API エラー（タイムアウト / レート制限）
    │
    ├── 1回目: リトライ（5秒待機）
    ├── 2回目: リトライ（10秒待機）
    └── 3回目: [ERROR] 出力 → スキップ

JSONパース失敗（Claudeが形式不備のJSONを返した場合）
    │
    ▼
生レスポンスを保存 + [ERROR] 出力
    │ 手動確認用に生データを別名保存
```

---

## 5. エージェント設計

### 5.1 エージェント定義

各エージェントは以下の4要素で定義される：

| 要素 | 説明 |
|------|------|
| ロール定義 | エージェントの役割・専門性（system prompt） |
| 入力 | 受け取るデータ形式 |
| 処理 | API呼び出しパラメータ（model, temperature, max_tokens） |
| 出力 | 生成するデータ形式と保存先 |

### 5.2 エージェント構成表

| エージェント | モデル | Temp | Max Tokens | System Prompt の役割 |
|------------|--------|------|-----------|-------------------|
| Extractor | claude-sonnet-4-6 | 0.1 | 8192 | IT/人材業界リクルーター兼データ抽出スペシャリスト |
| Reviewer | claude-sonnet-4-6 | 0.2 | 4096 | データ品質保証スペシャリスト |
| Advisor | claude-sonnet-4-6 | 0.3 | 4096 | 日本の人材業界に精通したキャリアアドバイザー |
| Exporter | claude-haiku-4-5-20251001 | 0.1 | 4096 | —（ローカル処理） |

### 5.3 プロンプト構成

```
System Prompt = 役割定義（各agents/*.mdより） + 抽出ルール + 出力形式指示
                                          ↓
User Message  = 案件文書全文（または抽出JSON + 元文書）
                                          ↓
Claude API Response → JSONパース → バリデーション → 保存
```

各エージェントのプロンプトテンプレートは `prompts/` ディレクトリに格納：
- `extract_prompt.md` — 抽出ルール・スキーマ定義
- `review_prompt.md` — レビュー観点・評価基準
- `advise_prompt.md` — 業種マスタ・分析手順・出力形式

---

## 6. インターフェース設計

### 6.1 CLI インターフェース設計

**パイプラインフル実行:**
```
bash scripts/run_pipeline.sh [input_dir] [options]

Options:
  --api-key KEY       APIキー指定
  --model MODEL       モデル指定（def: claude-sonnet-4-6）
  --skip-ocr          OCRスキップ
  --skip-review       レビュースキップ
  --skip-advice       アドバイススキップ
  --skip-export       エクスポートスキップ
  --extract-only      抽出のみ実行
```

**個別エージェント実行:**
```bash
# 抽出
python agents/extractor.py -i output/text/sample.txt -o output/json/sample.json

# レビュー
python agents/reviewer.py -i output/json/sample.json --original output/text/sample.txt

# アドバイス
python agents/advisor.py -i output/json/sample.json --text output/text/sample.txt

# エクスポート
python agents/exporter.py --json-dir output/json/ --review-dir output/review/
```

### 6.2 MCP ツールインターフェース

```json
// 全ツール共通: MCP protocol over stdio
// Request
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "tools/call",
  "params": {
    "name": "extract_case",
    "arguments": {
      "input_path": "input/sample.pdf",
      "model": "claude-sonnet-4-6"
    }
  }
}
// Response
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "content": [{
      "type": "text",
      "text": "{\"success\": true, \"caseId\": \"20240620-001\", ...}"
    }]
  }
}
```

### 6.3 ファイルI/Oインターフェース

```
読込: input/ ディレクトリ以下の全ファイル
     globパターン: *.pdf *.png *.jpg *.jpeg *.tiff *.bmp *.docx *.doc *.xlsx *.xls *.txt *.md

出力: output/ 配下のカテゴリ別ディレクトリ
     text/    → 元ファイル名.txt (UTF-8)
     json/    → {caseId}.json (UTF-8, indent=2)
     review/  → {caseId}_review.json
     advice/  → {caseId}_advice.json
     excel/   → cases_summary.xlsx
     consolidated/ → consolidated_data.json
```

---

## 7. エラーハンドリング設計

### 7.1 エラー種別と対応

| エラー種別 | 検出タイミング | 対応 | リトライ |
|-----------|--------------|------|---------|
| ファイル不在 | 入出力 | エラーメッセージ表示 | なし |
| ファイル形式非対応 | 入出力 | SKIP + ログ出力 | なし |
| OCR失敗 | テキスト抽出 | エラー文字列出力 | なし |
| Claude API エラー | AI処理 | エラーログ出力 | 最大2回 |
| JSONパース失敗 | AI処理 | 生データ保存 | なし |
| スキーマ不適合 | バリデーション | WARNING表示 | なし |
| Excel出力失敗 | エクスポート | エラー終了 | なし |

### 7.2 エラーログフォーマット

```
[INFO] 通常情報（青/白）
[OK]   成功メッセージ（緑）
[WARN] 警告（黄）— 処理は継続
[ERROR] エラー（赤）— 処理中断 or スキップ
[SKIP] スキップ — 既処理ファイル等
[PROCESS] 処理中 — 現在の処理状況
```

---

## 8. セキュリティ設計

### 8.1 APIキー管理

| 方式 | 優先順位 | 説明 |
|------|---------|------|
| 環境変数 | 1 | `ANTHROPIC_API_KEY` から読込 |
| CLI引数 | 2 | `--api-key` オプション |
| 設定ファイル | 3 | `.claude/settings.json` の `permissions.env` |
| ハードコード | — | 禁止（.gitignore対象） |

### 8.2 データ保護

| 項目 | 対策 |
|------|------|
| 案件データ保存 | ローカルファイルシステムのみ |
| git管理除外 | output/ を .gitignore に指定 |
| .env ファイル | .gitignore で除外推奨 |
| ネットワーク通信 | Claude API への HTTPS (TLS) のみ |

### 8.3 ファイルアクセス制御

MCP ファイルシステムサーバーは以下のディレクトリのみにアクセス制限：
- `input/` — 読み取り専用
- `output/` — 読み書き
- `schemas/` — 読み取り専用
- `prompts/` — 読み取り専用
