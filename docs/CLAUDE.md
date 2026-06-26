# CLAUDE.md - 案件抽出・レビューシステム

## プロジェクト概要

日本語の募集案件ドキュメント（PDF・画像・テキスト・Word）からAI（Claude API）を使って構造化データを抽出し、品質レビュー・業種提案を行い、JSON/Excelに出力するシステム。

## クイックスタート

### 1. 環境セットアップ
```bash
cd /Users/howard/Desktop/pm/ses-match

# Python依存関係インストール
pip install -r requirements.txt

# 環境変数設定
export ANTHROPIC_API_KEY=sk-...
```

### 2. 入力ファイル準備
```bash
# 案件ファイルを input/ ディレクトリに配置
# 対応形式: .pdf .png .jpg .jpeg .tiff .bmp .txt .md .docx .doc .xlsx .xls
```

### 3. パイプライン実行
```bash
# 全自動実行
bash scripts/run_pipeline.sh input/

# 各ステップ個別実行
python scripts/ocr_helper.py -i input/sample.pdf -o output/text/sample.txt
python agents/extractor.py -i output/text/sample.txt -o output/json/sample.json
python agents/reviewer.py -i output/json/sample.json --original output/text/sample.txt
python agents/advisor.py -i output/json/sample.json --text output/text/sample.txt
python agents/exporter.py
```

## ディレクトリ構成

```
ses-match/
├── .claude/
│   ├── settings.json              # Claude Code設定
│   └── agents/
│       ├── extractor.md           # 抽出エージェント定義
│       ├── reviewer.md            # レビューエージェント定義
│       ├── advisor.md             # アドバイスエージェント定義
│       └── exporter.md            # 出力エージェント定義
├── agents/
│   ├── config.yaml                # Agent統合設定
│   ├── extractor.py               # 抽出Pythonモジュール
│   ├── reviewer.py                # レビューPythonモジュール
│   ├── advisor.py                 # アドバイスPythonモジュール
│   └── exporter.py                # 出力Pythonモジュール
├── scripts/
│   ├── run_pipeline.sh            # パイプライン実行スクリプト
│   └── ocr_helper.py              # OCRヘルパー
├── schemas/
│   └── case_schema.json           # 案件JSONスキーマ
├── prompts/
│   ├── extract_prompt.md          # 抽出プロンプト
│   ├── review_prompt.md           # レビュープロンプト
│   └── advise_prompt.md           # アドバイスプロンプト
├── input/                         # 入力ファイル配置
├── output/
│   ├── text/                      # テキスト抽出結果
│   ├── json/                      # 抽出JSON
│   ├── review/                    # レビューレポート
│   ├── advice/                    # アドバイス結果
│   ├── excel/                     # Excel出力
│   └── consolidated/              # 統合JSON
├── requirements.txt               # Python依存関係
└── CLAUDE.md                      # このファイル
```

## アーキテクチャ

### 4つのAgent

| Agent | 役割 | 使用モデル | temperature |
|-------|------|-----------|-------------|
| **Extractor** | 文書→構造化JSON抽出 | claude-sonnet-4-6 | 0.1 |
| **Reviewer** | 抽出品質の検証 | claude-sonnet-4-6 | 0.2 |
| **Advisor** | 業種・カテゴリ提案 | claude-sonnet-4-6 | 0.3 |
| **Exporter** | JSON/Excel出力 | claude-haiku-4-5-20251001 | 0.1 |

### データフロー

```
input/*.pdf/.png/.txt/.docx/.doc/.xlsx
        ↓
[OCR Helper] → テキスト抽出 (output/text/)
        ↓
[Extractor Agent] → 構造化JSON抽出 (output/json/)
        ↓
[Reviewer Agent] → 品質レビュー (output/review/)
        ↓
[Advisor Agent] → 業種・職種提案 (output/advice/)
        ↓
[Exporter Agent] → Excel統合出力 (output/excel/cases_summary.xlsx)
```

## 抽出フィールド（主要）

- 案件ID / 案件名 / 企業名 / 業種 / 職種カテゴリ
- 勤務地 / 給与 / 勤務時間 / 契約期間
- 必須スキル / 歓迎スキル / 募集人数
- 業務内容 / 応募資格 / 待遇福利厚生
- 選考プロセス / リモート可否 / 言語要件
- 抽出信頼度 / レビュー評価 / AI提案

## 評価基準

- **PASS**: 問題なし、そのまま出力可能
- **WARN**: 軽微な問題あり（手動確認推奨）
- **FAIL**: 重大な問題あり（再抽出必要）
- **ERROR**: 技術的問題（OCR失敗、APIエラー等）

## 処理ルール

1. **明示的情報のみ抽出**: 文書に書かれていないことは推測しない
2. **業種・職種の補完**: 文書に明記がない場合、Advisor AgentがAI提案
3. **根拠記録**: 各抽出値に対応する原文をrawTextSnippetsに保存
4. **スキーマ検証**: 全出力は case_schema.json に対してバリデーション

## 拡張ポイント

- 新しいファイル形式の追加: `scripts/ocr_helper.py` のSUPPORTED_EXTENSIONSに追加
- 抽出フィールドの追加: `schemas/case_schema.json` の properties に追加し、各プロンプトにも追記
- プロンプト改善: `prompts/` 以下のmdファイルを編集
- Agent設定変更: `.claude/agents/` のmdファイルでロール・ルールを調整
