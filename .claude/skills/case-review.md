---
name: case-review
description: 抽出結果をレビューして品質評価
metadata:
  type: skill
  phase: review
  model: claude-sonnet-4-6
  temperature: 0.2
---

# case-review — 抽出品質レビュースキル

抽出されたJSONデータを元文書と比較し、品質を検証します。

## 呼び出し方

```
/case-review 20240620-001
/case-review all
```

## 処理内容

1. 抽出JSONと元テキストの読み込み
2. Claude API で4観点レビュー（網羅性・正確性・整合性・バイアス）
3. PASS/WARN/FAIL の3段階評価
4. output/review/ に保存

## 評価基準

| 評価 | 意味 |
|------|------|
| PASS | 問題なし、そのまま出力可能 |
| WARN | 軽微な問題あり（確認推奨） |
| FAIL | 重大な問題あり（再抽出必要） |

## 次のステップ

- PASS → /export で出力
- WARN → 確認後 /export または /advise
- FAIL → /extract で再抽出
