# 案件情報抽出・レビュー・エクスポートシステム

## データモデル定義書

| 項目 | 内容 |
|------|------|
| 文書番号 | DAT-001 |
| バージョン | 1.0.0 |
| 作成日 | 2026-06-20 |
| 関連文書 | REQ-001, DET-001, API-001 |

---

## 改訂履歴

| 版 | 日付 | 変更内容 | 作成者 |
|----|------|---------|--------|
| 1.0.0 | 2026-06-20 | 初版作成 | Howard |

---

## 目次

1. [データモデル概要](#1-データモデル概要)
2. [案件JSONスキーマ](#2-案件jsonスキーマ)
3. [レビューレポートスキーマ](#3-レビューレポートスキーマ)
4. [アドバイス結果スキーマ](#4-アドバイス結果スキーマ)
5. [Excel出力モデル](#5-excel出力モデル)
6. [統合JSONモデル](#6-統合jsonモデル)
7. [ファイル命名規則](#7-ファイル命名規則)

---

## 1. データモデル概要

### 1.1 エンティティ関係図

```
┌─────────────────┐        ┌──────────────────┐
│    案件文書      │        │   抽出テキスト    │
│  (元ファイル)    │ ────→ │  (中間データ)    │
│  input/*.{pdf,  │        │  output/text/*.txt│
│   png, docx...} │        └──────────────────┘
└─────────────────┘                 │
                                    ▼
┌─────────────────┐        ┌──────────────────┐
│  アドバイス結果  │        │   案件抽出JSON   │
│  output/advice/ │ ←──── │   (主データ)     │
│  *_advice.json  │        │  output/json/    │
└─────────────────┘        │  *.json          │
        ↑                  └──────────────────┘
        │                          │
┌─────────────────┐               ▼
│  レビューレポート│        ┌──────────────────┐
│  output/review/ │ ←──── │   統合JSON      │
│  *_review.json  │        │  consolidated/   │
└─────────────────┘        │  consolidated_   │
                            │  data.json       │
                            └──────────────────┘
                                    │
                                    ▼
                            ┌──────────────────┐
                            │   Excel出力       │
                            │  output/excel/    │
                            │  cases_summary.   │
                            │  xlsx             │
                            └──────────────────┘
```

### 1.2 データの流れ

| エンティティ | 生成元 | 生成タイミング | 消滅タイミング |
|------------|--------|--------------|--------------|
| 元ファイル | ユーザー配置 | 手動 | 手動削除 |
| 抽出テキスト | ocr_helper.py | テキスト抽出時 | 再抽出時上書き |
| 案件抽出JSON | extractor.py | 抽出実行時 | 再抽出時上書き |
| レビューレポート | reviewer.py | レビュー実行時 | 再レビュー時上書き |
| アドバイス結果 | advisor.py | アドバイス実行時 | 再アドバイス時上書き |
| 統合JSON | exporter.py | エクスポート時 | 再エクスポート時上書き |
| Excel | exporter.py | エクスポート時 | 再エクスポート時上書き |

---

## 2. 案件JSONスキーマ

### 2.1 スキーマ情報

| 項目 | 内容 |
|------|------|
| ファイル | schemas/case_schema.json |
| スキーマ標準 | JSON Schema draft-07 |
| ルート型 | object |
| プロパティ数 | 19 |
| 必須フィールド | 8（caseId, title, companyName, industry, category, location, jobDescription, confidence） |

### 2.2 フィールド定義

```json
{
  "caseId": {
    "type": "string",
    "format": "YYYYMMDD-XXX",
    "required": true,
    "description": "案件ID（自動採番）"
  },
  "title": {
    "type": "string",
    "required": true,
    "description": "案件名/タイトル"
  },
  "companyName": {
    "type": "string",
    "required": true,
    "description": "企業名/発注元"
  },
  "industry": {
    "type": "object",
    "required": true,
    "properties": {
      "primary": {
        "type": "string",
        "enum": ["IT・通信","製造","金融・保険","建設・不動産",
                 "医療・福祉","教育","人材・派遣","商社・流通",
                 "サービス","官公庁・公社","その他","不明"]
      },
      "subcategory": { "type": "string" },
      "confidence": { "type": "number", "min": 0, "max": 1 },
      "source": { "type": "string", "enum": ["document","advisor","unknown"] }
    },
    "required": ["primary", "confidence", "source"]
  },
  "category": {
    "type": "object",
    "required": true,
    "properties": {
      "primary": {
        "type": "string",
        "enum": ["エンジニア","プロジェクトマネジメント","デザイナー",
                 "営業・マーケティング","管理部門","コンサルタント",
                 "サポート・ヘルプデスク","その他","不明"]
      },
      "subcategory": { "type": "string" },
      "confidence": { "type": "number", "min": 0, "max": 1 },
      "source": { "type": "string", "enum": ["document","advisor","unknown"] }
    },
    "required": ["primary", "confidence", "source"]
  },
  "location": {
    "type": "object",
    "required": true,
    "properties": {
      "postalCode": { "type": "string" },
      "address": { "type": "string" },
      "city": { "type": "string" },
      "prefecture": { "type": "string" },
      "remoteAllowed": { "type": "boolean" },
      "notes": { "type": "string" }
    }
  },
  "salary": {
    "type": "object",
    "properties": {
      "min": { "type": "number" },
      "max": { "type": "number" },
      "currency": { "type": "string", "default": "JPY" },
      "period": { "type": "string", "enum": ["月額","時給","年収","日給","歩合","不明"] },
      "notes": { "type": "string" }
    }
  },
  "workingHours": {
    "type": "object",
    "properties": {
      "startTime": { "type": "string" },
      "endTime": { "type": "string" },
      "flexTime": { "type": "boolean" },
      "overtimeAvg": { "type": "string" },
      "notes": { "type": "string" }
    }
  },
  "contractPeriod": {
    "type": "object",
    "properties": {
      "startDate": { "type": "string" },
      "endDate": { "type": "string" },
      "durationMonths": { "type": "integer" },
      "isRenewable": { "type": "boolean" },
      "notes": { "type": "string" }
    }
  },
  "requiredSkills": {
    "type": "array",
    "items": {
      "type": "object",
      "properties": {
        "skill": { "type": "string" },
        "level": { "type": "string", "enum": ["初級","中級","上級","エキスパート","未記載"] },
        "yearsOfExperience": { "type": "integer" }
      },
      "required": ["skill"]
    }
  },
  "preferredSkills": {
    "type": "array",
    "items": {
      "type": "object",
      "properties": {
        "skill": { "type": "string" },
        "notes": { "type": "string" }
      },
      "required": ["skill"]
    }
  },
  "headcount": {
    "type": "object",
    "properties": {
      "min": { "type": "integer" },
      "max": { "type": "integer" },
      "notes": { "type": "string" }
    }
  },
  "jobDescription": {
    "type": "string",
    "required": true
  },
  "qualifications": {
    "type": "object",
    "properties": {
      "required": { "type": "array", "items": { "type": "string" } },
      "preferred": { "type": "array", "items": { "type": "string" } },
      "languageRequirements": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "language": { "type": "string" },
            "level": { "type": "string" }
          }
        }
      }
    }
  },
  "benefits": {
    "type": "object",
    "properties": {
      "insurance": { "type": "array", "items": { "type": "string" } },
      "allowances": { "type": "array", "items": { "type": "string" } },
      "holidays": { "type": "string" },
      "other": { "type": "array", "items": { "type": "string" } }
    }
  },
  "selectionProcess": {
    "type": "array",
    "items": {
      "type": "object",
      "properties": {
        "step": { "type": "integer" },
        "description": { "type": "string" }
      },
      "required": ["step", "description"]
    }
  },
  "startDate": { "type": "string" },
  "remoteWork": {
    "type": "object",
    "properties": {
      "allowed": { "type": "boolean" },
      "frequency": { "type": "string" },
      "policy": { "type": "string" }
    }
  },
  "notes": { "type": "string" },
  "confidence": {
    "type": "number",
    "required": true,
    "minimum": 0, "maximum": 1
  },
  "rawTextSnippets": {
    "type": "object",
    "additionalProperties": { "type": "string" }
  },
  "processingMetadata": {
    "type": "object",
    "properties": {
      "extractedAt": { "type": "string", "format": "date-time" },
      "modelUsed": { "type": "string" },
      "originalFileType": { "type": "string" },
      "originalFileName": { "type": "string" },
      "ocrRequired": { "type": "boolean" },
      "processingTimeMs": { "type": "number" }
    }
  }
}
```

### 2.3 サンプルデータ

```json
{
  "caseId": "20240620-001",
  "title": "Javaエンジニア募集中！大手SIer案件",
  "companyName": "株式会社テクノロジーソリューション",
  "industry": {
    "primary": "IT・通信",
    "subcategory": "ソフトウェア",
    "confidence": 0.95,
    "source": "document"
  },
  "category": {
    "primary": "エンジニア",
    "subcategory": "Web系",
    "confidence": 0.9,
    "source": "document"
  },
  "location": {
    "postalCode": "100-0001",
    "address": "東京都千代田区丸の内1-1-1",
    "city": "千代田区",
    "prefecture": "東京都",
    "remoteAllowed": true
  },
  "salary": {
    "min": 500000,
    "max": 800000,
    "currency": "JPY",
    "period": "月額"
  },
  "requiredSkills": [
    {"skill": "Java", "level": "中級", "yearsOfExperience": 3},
    {"skill": "Spring Boot", "level": "中級", "yearsOfExperience": 2}
  ],
  "jobDescription": "大手金融向けWebアプリケーションの開発・保守",
  "confidence": 0.92,
  "rawTextSnippets": {
    "title": "【案件名】Javaエンジニア募集中！",
    "companyName": "【会社名】株式会社テクノロジーソリューション"
  },
  "processingMetadata": {
    "extractedAt": "2026-06-20T10:30:00",
    "modelUsed": "claude-sonnet-4-6",
    "originalFileType": ".pdf",
    "originalFileName": "sample.pdf",
    "ocrRequired": false,
    "processingTimeMs": 15234
  }
}
```

---

## 3. レビューレポートスキーマ

### 3.1 フィールド定義

```json
{
  "caseId": "string (required)",
  "reviewResult": "enum: PASS | WARN | FAIL (required)",
  "overallAssessment": "string",
  "checkResults": {
    "completeness": {
      "status": "enum: OK | WARN | FAIL",
      "missingFields": ["string", ...],
      "details": "string"
    },
    "accuracy": {
      "status": "enum: OK | WARN | FAIL",
      "issues": ["string", ...],
      "details": "string"
    },
    "consistency": {
      "status": "enum: OK | WARN | FAIL",
      "issues": ["string", ...],
      "details": "string"
    },
    "biasCheck": {
      "status": "enum: OK | WARN | FAIL",
      "issues": ["string", ...],
      "details": "string"
    }
  },
  "fieldByFieldReview": {
    "field_name": {
      "status": "enum: OK | WARN | FAIL",
      "comment": "string"
    }
  },
  "recommendedActions": ["string", ...],
  "reviewedAt": "ISO datetime",
  "processingTimeMs": "number"
}
```

### 3.2 評価判定ロジック

```
全ての観点が OK → PASS
WARNが1以上 + FAILなし → WARN
FAILが1以上 → FAIL
```

---

## 4. アドバイス結果スキーマ

### 4.1 フィールド定義

```json
{
  "caseId": "string (required)",
  "industrySuggestions": [
    {
      "primary": "string",
      "subcategory": "string",
      "confidence": "number 0.0-1.0",
      "rationale": "string",
      "evidence": ["string", ...]
    }
  ],
  "categorySuggestions": [
    {
      "primary": "string",
      "subcategory": "string",
      "confidence": "number 0.0-1.0",
      "rationale": "string",
      "evidence": ["string", ...]
    }
  ],
  "unclearAttributes": {
    "field_name": "理由説明"
  },
  "processingTimeMs": "number"
}
```

---

## 5. Excel出力モデル

### 5.1 シート構成

| シート名 | ヘッダー色 | 用途 |
|---------|-----------|------|
| 案件一覧 | 青 (#4472C4) | 全案件の全フィールド表示 |
| レビューレポート | 青 (#4472C4) | 品質スコア・警告一覧 |
| アドバイスサマリー | オレンジ (#ED7D31) | 未確定項目の提案 |

### 5.2 案件一覧シート列定義

| # | 列名 | 幅 | データ型 | ソース |
|---|------|-----|---------|--------|
| 1 | 案件ID | 16 | string | extract.caseId |
| 2 | 案件名 | 35 | string | extract.title |
| 3 | 企業名 | 25 | string | extract.companyName |
| 4 | 業種 | 15 | string | extract.industry.primary + advice補完 |
| 5 | 職種カテゴリ | 15 | string | extract.category.primary + advice補完 |
| 6 | 勤務地 | 25 | string | location 連結 |
| 7 | 給与 | 20 | string | "min〜max period" 形式 |
| 8 | リモート | 12 | string | "可/不可 (frequency)" |
| 9 | 必要スキル | 35 | string | requiredSkills 連結 |
| 10 | 歓迎スキル | 30 | string | preferredSkills 連結 |
| 11 | 募集人数 | 10 | string | headcount 表示 |
| 12 | 業務内容 | 50 | string | jobDescription |
| 13 | 勤務時間 | 15 | string | "startTime-endTime" |
| 14 | 契約期間 | 15 | string | contractPeriod.notes |
| 15 | 応募資格 | 30 | string | qualifications.required 連結 |
| 16 | 待遇福利厚生 | 25 | string | benefits 連結 |
| 17 | 抽出信頼度 | 12 | number | confidence (0.0-1.0) |
| 18 | レビュー評価 | 12 | string | review.reviewResult (色付き) |
| 19 | 備考 | 30 | string | notes |

### 5.3 条件付き書式

| 列 | 条件 | 背景色 | 文字色 |
|----|------|--------|--------|
| レビュー評価 | PASS | #E2EFDA (緑) | 自動 |
| レビュー評価 | WARN | #FFF3CD (黄) | 自動 |
| レビュー評価 | FAIL | #FCE4EC (赤) | 自動 |

---

## 6. 統合JSONモデル

### 6.1 ルート構造

```json
{
  "exportDate": "2026-06-20T10:30:00",
  "totalCases": 10,
  "summary": {
    "total": 10,
    "reviewed": 8,
    "passCount": 5,
    "warnCount": 2,
    "failCount": 1
  },
  "cases": [ /* 案件一覧シートの各行 */ ],
  "reviews": [ /* レビューレポートシートの各行 */ ],
  "advice": [ /* アドバイスサマリーシートの各行 */ ]
}
```

### 6.2 保存先

| 出力 | パス |
|------|------|
| 統合JSON | output/consolidated/consolidated_data.json |
| Excel | output/excel/cases_summary.xlsx |

---

## 7. ファイル命名規則

| 種別 | パターン | 例 |
|------|---------|-----|
| テキスト抽出 | {元ファイル名}.txt | sample.pdf → sample.txt |
| 抽出JSON | {caseId}.json | 20240620-001.json |
| レビューレポート | {caseId}_review.json | 20240620-001_review.json |
| アドバイス結果 | {caseId}_advice.json | 20240620-001_advice.json |
| Excel出力 | cases_summary.xlsx | cases_summary.xlsx |
| 統合JSON | consolidated_data.json | consolidated_data.json |

### 7.1 caseId 採番ルール

```
書式: YYYYMMDD-XXX
  - YYYYMMDD: 抽出処理日（UTC+9）
  - XXX: 3桁連番（001から）

連番決定:
  - output/json/{today}-*.json の既存ファイル数をカウント
  - カウント + 1 をXXXに設定
```
