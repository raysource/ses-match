---
name: case-extract
description: 案件ファイルから情報を抽出してJSON化
metadata:
  type: skill
  phase: extract
  model: claude-sonnet-4-6
  temperature: 0.1
---

# case-extract — 案件情報抽出スキル

単一または複数の案件ファイルから、Claude APIを使って構造化JSONデータを抽出します。

## 呼び出し方

```
/case-extract input/sample.pdf
/case-extract input/ --all
```

## 処理内容

1. ファイル形式を自動判別（PDF/画像/Word/Excel/テキスト）
2. テキスト抽出 or OCR 実行
3. Claude API で 19 フィールドの構造化データに変換
4. スキーマバリデーション
5. output/json/ に保存

## 使用するツール

- MCP: `extract_case` または `run_pipeline`
- スクリプト: `bash scripts/run_pipeline.sh input/`

## 対応フォーマット

PDF, PNG, JPG, TIFF, BMP, DOCX, DOC, XLSX, XLS, TXT, MD

## 注意事項

- ANTHROPIC_API_KEY が必要
- 大量ファイルは時間がかかるため /pipeline を推奨
- 抽出品質は `/review` で確認
