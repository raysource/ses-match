---
name: export
description: 全案件データをExcel/JSONに出力
usage: /export [--format xlsx|json|both]
---

# /export — データエクスポート

全抽出結果・レビューレポート・アドバイス結果を統合し、ExcelおよびJSONで出力します。

## 使い方

```
/export                        # Excel出力（デフォルト）
/export --format xlsx          # Excel (.xlsx)
/export --format json          # JSONのみ
/export --format both          # Excel + JSON両方
/export --output custom.xlsx   # 出力ファイル名指定
```

## Excel 構成（3シート）

| シート | 内容 |
|-------|------|
| 案件一覧 | 全案件 × 全フィールド（レビュー評価・抽出信頼度含む） |
| レビューレポート | 案件ごとの品質評価・問題フィールド・推奨アクション |
| アドバイスサマリー | 未確定項目へのAI提案一覧 |

## 書式

- ヘッダー行：青色背景＋白文字
- レビュー評価：PASS=緑, WARN=黄, FAIL=赤 の条件付き色付け
- フィルター・固定行対応
