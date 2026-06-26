# 案件情報抽出・レビュー・エクスポートシステム

## 運用マニュアル

| 項目 | 内容 |
|------|------|
| 文書番号 | OPS-001 |
| バージョン | 1.0.0 |
| 作成日 | 2026-06-20 |
| 関連文書 | REQ-001, ARC-001 |

---

## 改訂履歴

| 版 | 日付 | 変更内容 | 作成者 |
|----|------|---------|--------|
| 1.0.0 | 2026-06-20 | 初版作成 | Howard |

---

## 目次

1. [システム構成](#1-システム構成)
2. [起動・停止手順](#2-起動停止手順)
3. [日常運用](#3-日常運用)
4. [月次運用](#4-月次運用)
5. [障害対応](#5-障害対応)
6. [バックアップ](#6-バックアップ)
7. [ログ管理](#7-ログ管理)
8. [トラブルシューティング](#8-トラブルシューティング)

---

## 1. システム構成

### 1.1 物理構成

```
[ユーザー端末] (Mac)
    │
    ├── Claude Code (CLI)
    │   └── MCP Server (pipeline-mcp)
    │
    └── Python 3.10+
        ├── agents/ (Extractor, Reviewer, Advisor, Exporter)
        ├── scripts/ (OCR Helper, Pipeline Runner)
        └── output/ (データ保存先)
            │
    ┌───────┴───────┐
    │                │
[Local FS]      [Claude API]
input/           api.anthropic.com
output/
```

### 1.2 ディレクトリ構成

| パス | 用途 | 注意事項 |
|------|------|---------|
| input/ | 案件ファイル格納 | 処理後もファイルは残る（任意削除） |
| output/text/ | テキスト抽出結果 | 再抽出で上書き |
| output/json/ | 抽出JSON（主データ） | 再抽出で上書き |
| output/review/ | レビューレポート | 再レビューで上書き |
| output/advice/ | アドバイス結果 | 再アドバイスで上書き |
| output/excel/ | Excel出力 | 再エクスポートで上書き |
| output/consolidated/ | 統合JSON | 再エクスポートで上書き |

---

## 2. 起動・停止手順

### 2.1 初回セットアップ

```bash
# 1. 依存関係インストール
cd /Users/howard/Desktop/pm/ses-match
pip install -r requirements.txt

# 2. APIキー設定
export ANTHROPIC_API_KEY=sk-ant-...

# 3. 動作確認
python -c "from anthropic import Anthropic; print('OK')"
python -c "import pytesseract; import fitz; import docx; import openpyxl; print('All modules OK')"
```

### 2.2 通常起動

```bash
# A. Claude Code で起動（スラッシュコマンド使用可能）
claude

# B. CLI直接実行
bash scripts/run_pipeline.sh input/
```

### 2.3 停止手順

- パイプライン実行中: Ctrl+C で中断
- Claude Code: exit または Ctrl+D
- 強制停止: kill <PID>

---

## 3. 日常運用

### 3.1 案件処理の流れ

```bash
# Step 1: 案件ファイルを input/ に配置
cp ~/Downloads/case_001.pdf input/
cp ~/Desktop/案件一覧.xlsx input/

# Step 2: パイプライン実行
cd /Users/howard/Desktop/pm/ses-match
bash scripts/run_pipeline.sh input/

# Step 3: 結果確認
ls -la output/json/
ls -la output/review/
ls -la output/excel/

# Step 4: （任意）個別確認
python agents/reviewer.py -i output/json/20240620-001.json \
    --original output/text/case_001.txt
```

### 3.2 Claude Code を使った運用

```
# セッション開始
cd /Users/howard/Desktop/pm/ses-match
claude

# 全自動
/pipeline input/

# 抽出のみ
/extract input/sample.pdf

# 状態確認
/status

# 出力
/export --format both
```

### 3.3 処理状態の確認

```bash
echo "入力ファイル: $(ls -1 input/*.pdf input/*.png input/*.docx input/*.xlsx 2>/dev/null | wc -l)"
echo "抽出JSON: $(ls -1 output/json/*.json 2>/dev/null | wc -l)"
echo "レビュー: $(ls -1 output/review/*.json 2>/dev/null | wc -l)"
echo "Excel: $(ls -1 output/excel/*.xlsx 2>/dev/null | wc -l)"
```

---

## 4. 月次運用

### 4.1 定期的なメンテナンス

| タスク | 頻度 | 内容 |
|-------|------|------|
| 出力ファイル整理 | 月1回 | output/ の古いデータをアーカイブ |
| 依存パッケージ更新 | 月1回 | pip install --upgrade -r requirements.txt |
| 品質監査 | 月1回 | thorough ワークフローで品質レポート生成 |
| Claude API 使用量確認 | 月1回 | 利用状況ダッシュボード確認 |

### 4.2 品質監査の実行

```bash
# Claude Code から
/status --detail
```

### 4.3 データ整理

```bash
# 古い出力のアーカイブ
tar czf "output/archive_$(date +%Y%m%d).tar.gz" output/json/ output/review/ output/advice/

# 出力ディレクトリのクリーンアップ（必要な場合のみ）
# rm -f output/json/*.json output/review/*.json output/advice/*.json
```

---

## 5. 障害対応

### 5.1 エラー種別と対応手順

| 症状 | 原因 | 確認方法 | 対応 |
|------|------|---------|------|
| APIキー未設定 | ANTHROPIC_API_KEY 未設定 | echo $ANTHROPIC_API_KEY | export ANTHROPIC_API_KEY=sk-... |
| APIエラー（401） | キー無効/期限切れ | APIダッシュボード確認 | キー再発行 |
| APIエラー（429） | レート制限 | レスポンスヘッダー確認 | 待機後リトライ |
| OCR処理失敗 | tesseract未インストール | which tesseract | brew install tesseract tesseract-lang |
| モジュールエラー | pip未インストール | python -c "import モジュール名" | pip install -r requirements.txt |
| Excel出力失敗 | openpyxl未インストール | python -c "import openpyxl" | pip install openpyxl |
| JSONパース失敗 | Claudeが不正JSONを返した | cat output/json/*.json 確認 | 再実行 |

### 5.2 緊急対応フロー

```
問題発生
    ▼
1. エラーメッセージを確認
    ├── API問題 → APIキー・APIステータス確認
    ├── ファイル問題 → ファイルの存在・形式確認
    └── システム問題 → ログ確認
    ▼
2. 対応後、リトライ
    ├── 成功 → 通常運用再開
    └── 失敗 → エラーログを保存して管理者連絡
```

---

## 6. バックアップ

### 6.1 バックアップ対象

| データ | 重要度 | バックアップ方法 | 頻度 |
|--------|--------|----------------|------|
| 案件抽出JSON | 高 | output/json/ コピー | 処理都度 |
| 設定ファイル | 高 | .claude/ + .git管理 | git push都度 |
| プロンプト | 高 | prompts/ + .git管理 | git push都度 |
| スキーマ | 高 | schemas/ + .git管理 | git push都度 |

### 6.2 バックアップコマンド

```bash
# データ出力のバックアップ
tar czf "backups/data_$(date +%Y%m%d).tar.gz" output/

# git管理対象のバックアップ
git add .
git commit -m "backup: $(date +%Y-%m-%d)"
```

---

## 7. ログ管理

### 7.1 ログレベル

| レベル | 表示色 | 意味 | 出力例 |
|--------|--------|------|--------|
| [INFO] | 標準 | 情報メッセージ | 処理開始/終了 |
| [OK]   | 緑 | 成功 | ファイル保存完了 |
| [SKIP] | 黄 | スキップ | 既に処理済み |
| [WARN] | 黄 | 警告（継続可能） | スキーマ検証警告 |
| [ERROR]| 赤 | エラー（中断/スキップ） | APIエラー、ファイル不在 |
| [PROCESS]| 標準 | 現在の処理対象 | ファイル名表示 |

---

## 8. トラブルシューティング

### 8.1 よくある問題と解決策

| Q | 問題 | 解決策 |
|---|------|--------|
| 1 | TesseractNotFoundError | tesseract-ocrをインストール: brew install tesseract tesseract-lang |
| 2 | ModuleNotFoundError: anthropic | pip install anthropic |
| 3 | コマンドが認識されない | .claude/settings.json の commands に command フィールドがあるか確認 |
| 4 | MCPサーバーが応答しない | python3 .claude/mcp/pipeline_server.py を直接実行 |
| 5 | OCRの精度が悪い | --lang jpn 指定、画像解像度300dpi以上を確認 |
| 6 | 抽出結果が空 | output/text/ の抽出結果が空でないか確認 |
| 7 | 処理が遅い | Claude API のレスポンスタイム確認。大量ファイルはバッチ分割 |

### 8.2 問い合わせ先

| 窓口 | 内容 |
|------|------|
| システム管理者（Howard） | 障害対応・設定変更 |

### 8.3 障害報告フォーマット

```
報告日時: YYYY-MM-DD HH:MM
報告者:
現象:
発生手順:
エラーメッセージ:
使用ファイル:
対応状況:
備考:
```
