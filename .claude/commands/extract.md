---
name: extract
description: 案件ファイルから情報を抽出（JSON）
usage: /extract [file_path|input_dir]
---

# /extract — 案件情報抽出

入力ファイルから案件情報を抽出し、構造化JSONを生成します。

## 使い方

```
/extract input/                     # input/ ディレクトリ全件を一括抽出
/extract input/sample.pdf           # 単一ファイルを抽出
/extract input/ --model claude-3-opus  # モデル指定
```

## 処理の流れ

1. ファイル種別を自動判別（PDF/画像/Word/Excel/テキスト）
2. 必要に応じて OCR でテキスト化
3. Claude API で 19 フィールドの構造化JSONに抽出
4. スキーマバリデーション

## 全自動実行の場合

```
/extract input/ --full
```

`--full` フラグで抽出→レビュー→アドバイス→エクスポートまで一気通貫。
