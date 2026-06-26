---
name: pipeline
description: 全自動パイプライン実行
usage: /pipeline [input_dir] [--skip-review] [--skip-advice]
---

# /pipeline — 全自動パイプライン

OCR → テキスト抽出 → Claude抽出 → レビュー → アドバイス → エクスポート までを一気通貫で実行します。

## 使い方

```
/pipeline                          # input/ をデフォルトで実行
/pipeline input/new/               # 特定ディレクトリ
/pipeline input/ --skip-review     # レビューをスキップ
/pipeline input/ --skip-advice     # アドバイスをスキップ
/pipeline input/ --extract-only    # 抽出のみ実行
/pipeline input/ --model claude-sonnet-4-6  # モデル指定
```

## 実行シーケンス

```
input/*.{pdf,png,jpg,docx,doc,xlsx,txt}
  ↓
[Step 1] OCR/テキスト抽出 → output/text/
  ↓
[Step 2] Claude構造化抽出 → output/json/
  ↓
[Step 3a] 品質レビュー → output/review/
  ↓
[Step 3b] 業種アドバイス → output/advice/
  ↓
[Step 4] Excel/JSON出力 → output/excel/
```

## 注意事項

- `ANTHROPIC_API_KEY` の設定が必要です
- 大量ファイルの場合は時間がかかる場合があります
