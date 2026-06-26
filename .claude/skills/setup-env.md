---
name: setup-env
description: プロジェクト環境を初期セットアップ
metadata:
  type: skill
  phase: setup
---

# setup-env — 環境セットアップスキル

案件抽出システムの初回セットアップを行います。

## 呼び出し方

```
/setup-env
/setup-env --with-ocr   # OCRツールもインストール
```

## セットアップ内容

1. **Python依存関係インストール**
   ```bash
   pip install -r requirements.txt
   ```

2. **ディレクトリ構造確認**
   ```bash
   mkdir -p input output/{text,json,review,advice,excel,consolidated}
   ```

3. **MCPサーバー起動確認**
   ```bash
   python3 .claude/mcp/pipeline_server.py
   ```

4. **環境変数確認**
   ```bash
   echo "ANTHROPIC_API_KEY=${ANTHROPIC_API_KEY:-(未設定)}"
   ```

5. **OCRツール確認**（--with-ocr 時）
   ```bash
   brew install tesseract tesseract-lang antiword
   ```

## 実行例

```
/setup-env --with-ocr
→ 全ての依存関係とOCRツールをインストール
```

## 確認事項

- Python 3.10+ が必要
- ANTHROPIC_API_KEY の設定が必要（後で /config でも設定可）
- OCR使用時は tesseract-ocr が必要
