---
name: schema
description: 抽出スキーマを表示・検証
usage: /schema [--validate]
---

# /schema — スキーマ管理

抽出JSONスキーマの表示と、抽出結果のバリデーションを行います。

## 使い方

```
/schema                          # スキーマを表示
/schema --validate               # 全抽出JSONをスキーマ検証
/schema --validate output/json/  # 特定ディレクトリを検証
```

## 表示フィールド一覧

- 19 の定義フィールド
- 各フィールドの型・必須/任意・説明
- 業種・職種の enum 値一覧
