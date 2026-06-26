# 案件情報抽出・レビュー・エクスポートシステム

## 環境構築手順書

| 項目 | 内容 |
|------|------|
| 文書番号 | ENV-001 |
| バージョン | 1.0.0 |
| 作成日 | 2026-06-20 |
| 関連文書 | OPS-001, REQ-001 |

---

## 改訂履歴

| 版 | 日付 | 変更内容 | 作成者 |
|----|------|---------|--------|
| 1.0.0 | 2026-06-20 | 初版作成 | Howard |

---

## 目次

1. [前提条件](#1-前提条件)
2. [Python環境構築](#2-python環境構築)
3. [依存パッケージインストール](#3-依存パッケージインストール)
4. [OCRツールインストール](#4-ocrツールインストール)
5. [APIキー設定](#5-apiキー設定)
6. [動作確認](#6-動作確認)
7. [Claude Code 設定](#7-claude-code-設定)

---

## 1. 前提条件

### 1.1 ハードウェア要件

| 項目 | 最小構成 | 推奨構成 |
|------|---------|---------|
| OS | macOS 12 Monterey / Ubuntu 22.04 | macOS 14 Sonoma |
| CPU | Intel Core i5 / Apple Silicon | Apple M1/M2/M3 |
| メモリ | 8GB | 16GB以上 |
| ディスク空き容量 | 500MB | 2GB以上 |
| ネットワーク | 必須（Claude API通信） | ブロードバンド |

### 1.2 ソフトウェア要件

| ソフトウェア | バージョン | インストール確認コマンド | 備考 |
|------------|-----------|----------------------|------|
| Python | 3.10〜3.12 | python3 --version | 必須 |
| pip | 23.0+ | pip3 --version | Pythonに同梱 |
| git | 2.30+ | git --version | 推奨 |
| Node.js | 18+ | node --version | MCP filesystem用（npx） |
| Homebrew | 最新 | brew --version | Macのみ（OCR用） |

### 1.3 必要なアカウント

| サービス | 用途 | 取得先 |
|---------|------|--------|
| Anthropic API Key | Claude API呼出し | https://console.anthropic.com/ |

---

## 2. Python環境構築

### 2.1 macOS の場合

```bash
# Homebrew で Python をインストール（推奨）
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
brew install python@3.11

# 仮想環境の作成（推奨）
cd /Users/howard/Desktop/pm/ses-match
python3.11 -m venv venv
source venv/bin/activate

# 確認
python --version  # → Python 3.11.x
pip --version     # → pip 23.x.x
```

### 2.2 Linux (Ubuntu) の場合

```bash
sudo apt update
sudo apt install -y python3.11 python3.11-venv python3-pip

# 仮想環境の作成（推奨）
cd /path/to/ses-match
python3.11 -m venv venv
source venv/bin/activate
```

### 2.3 仮想環境の使い方

```bash
# 有効化
source venv/bin/activate

# 無効化
deactivate

# 削除して再作成（問題発生時）
rm -rf venv
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

---

## 3. 依存パッケージインストール

### 3.1 一括インストール

```bash
cd /Users/howard/Desktop/pm/ses-match

# 仮想環境を有効化
source venv/bin/activate

# 一括インストール
pip install --upgrade pip
pip install -r requirements.txt
```

### 3.2 個別インストール

```bash
# ドキュメント処理
pip install PyMuPDF python-docx openpyxl markdown

# OCR
pip install pytesseract Pillow pdf2image

# Claude API
pip install anthropic

# データ処理
pip install pandas jsonschema python-dateutil pyyaml

# ユーティリティ
pip install tqdm colorama
```

### 3.3 インストール確認

```bash
# 全モジュールの確認
python3 -c "
import fitz; print('PyMuPDF OK')
import docx; print('python-docx OK')
import openpyxl; print('openpyxl OK')
from PIL import Image; print('Pillow OK')
import pytesseract; print('pytesseract OK')
from anthropic import Anthropic; print('Anthropic OK')
import pandas; print('pandas OK')
import jsonschema; print('jsonschema OK')
print('All modules installed successfully!')
"
```

---

## 4. OCRツールインストール

### 4.1 macOS

```bash
# tesseract（日本語OCR）
brew install tesseract tesseract-lang

# 旧Word形式対応（.doc）
brew install antiword catdoc

# 確認
tesseract --version
tesseract --list-langs | grep jpn  # → jpn, jpn_vert が表示されること
antiword --version
```

### 4.2 Linux (Ubuntu)

```bash
# tesseract
sudo apt install -y tesseract-ocr tesseract-ocr-jpn tesseract-ocr-jpn-vert

# 旧Word形式対応
sudo apt install -y antiword catdoc

# 確認
tesseract --version
tesseract --list-langs | grep jpn
```

### 4.3 OCR精度向上のヒント

| 条件 | 推奨設定 |
|------|---------|
| 標準文書（300dpi以上） | OCR不要、PyMuPDFで十分 |
| スキャン文書 | --ocr フラグを使用 |
| 手書き文書 | 別途AI-OCR（Google Cloud Vision等）を推奨 |
| 縦書き混在 | lang=jpn 自動で縦書きも対応 |
| 低解像度画像 | できるだけ300dpi以上を推奨 |

---

## 5. APIキー設定

### 5.1 環境変数による設定（推奨）

```bash
# シェル設定ファイルに追加
echo 'export ANTHROPIC_API_KEY=sk-ant-...' >> ~/.zshrc
source ~/.zshrc

# 確認
echo $ANTHROPIC_API_KEY  # → sk-ant-... と表示されること
```

### 5.2 .env ファイルによる設定（代替）

```bash
# .env ファイルを作成
echo 'ANTHROPIC_API_KEY=sk-ant-...' > .env

# .gitignore に追加（git管理を防止）
echo '.env' >> .gitignore
```

### 5.3 .claude/settings.json での設定

```json
{
  "permissions": {
    "env": {
      "ANTHROPIC_API_KEY": "sk-ant-..."
    }
  }
}
```

### 5.4 APIキーの注意事項

- **絶対にgit管理しない**（.gitignore に追加すること）
- 有効期限が切れた場合はコンソールから再発行
- レート制限（RPM/TPM）は料金プランに依存

---

## 6. 動作確認

### 6.1 スクリプト動作確認

```bash
cd /Users/howard/Desktop/pm/ses-match

# ヘルプ表示
python scripts/ocr_helper.py --help
python agents/extractor.py --help
python agents/reviewer.py --help
python agents/advisor.py --help
python agents/exporter.py --help
```

### 6.2 簡易テスト

```bash
# テスト用テキストを作成
echo "【案件名】テスト案件
【企業名】株式会社テスト
【業務内容】JavaによるWebアプリケーション開発" > output/text/test.txt

# 抽出テスト
python agents/extractor.py -i output/text/test.txt -o output/json/test.json --api-key $ANTHROPIC_API_KEY

# 結果確認
cat output/json/test.json
```

### 6.3 MCPサーバー動作確認

```bash
# MCPサーバー単体テスト
echo '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}' | \
    python3 .claude/mcp/pipeline_server.py
# → 8ツールのリストが返されること
```

---

## 7. Claude Code 設定

### 7.1 Claude Code インストール

```bash
# npm でインストール（推奨）
npm install -g @anthropic/claude-code

# または Homebrew
brew install --cask claude-code

# 確認
claude --version
```

### 7.2 プロジェクト設定の読み込み

```bash
# プロジェクトルートで起動（自動的に .claude/settings.json を読み込む）
cd /Users/howard/Desktop/pm/ses-match
claude
```

### 7.3 設定ファイル構造

```
.claude/
├── settings.json     # メイン設定（自動読み込み）
├── agents/           # Agent定義（手動参照）
├── commands/         # スラッシュコマンド定義（自動登録）
├── workflows/        # ワークフロースクリプト（自動検出）
├── skills/           # プロジェクトスキル（自動検出）
└── mcp/              # MCPサーバー（settings.json から参照）
```

### 7.4 設定のカスタマイズ

`settings.json` で変更可能な主な項目：

```json
{
  "settings": {
    "model": "claude-sonnet-4-6",   // デフォルトモデル
    "theme": "dark",                // テーマ（dark/light）
    "timezone": "Asia/Tokyo",       // タイムゾーン
    "locale": "ja-JP"              // ロケール
  }
}
```
