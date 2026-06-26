# 案件抽出・レビューシステム

## 業務プロセス定義書

| 項目 | 内容 |
|------|------|
| 文書番号 | BIZ-001 |
| バージョン | 1.0.0 |
| 作成日 | 2026-06-20 |

---

## 目次

1. [全体業務フロー](#1-全体業務フロー)
2. [案件処理パイプラインフロー](#2-案件処理パイプラインフロー)
3. [ファイル種別判別フロー](#3-ファイル種別判別フロー)
4. [品質レビュー判定フロー](#4-品質レビュー判定フロー)
5. [業種・職種アドバイスフロー](#5-業種職種アドバイスフロー)
6. [高精度抽出ワークフロー](#6-高精度抽出ワークフロー)
7. [Claude Code 操作フロー](#7-claude-code-操作フロー)
8. [エラーハンドリングフロー](#8-エラーハンドリングフロー)
9. [付録: 画面遷移・操作手順](#9-付録-画面遷移操作手順)

---

## 1. 全体業務フロー

```mermaid
flowchart TB
    subgraph INPUT[入力フェーズ]
        A1[案件ドキュメントを収集] --> A2[input/ ディレクトリに配置]
        A2 --> A3{ファイル形式を確認}
        A3 -->|PDF| A4[OK]
        A3 -->|画像| A4
        A3 -->|Word/Excel| A4
        A3 -->|テキスト| A4
        A3 -->|非対応形式| A5[エラー: スキップ]
    end

    subgraph PROCESS[処理フェーズ]
        A4 --> B1[Step 1: テキスト抽出<br/>OCR Helper]
        B1 --> B2{抽出成功?}
        B2 -->|Yes| B3[Step 2: 構造化抽出<br/>Extractor Agent]
        B2 -->|No| B4[OCRリトライ]
        B4 --> B2
        B3 --> B5{スキーマ<br/>バリデーション}
        B5 -->|Pass| B6[Step 3a: 品質レビュー<br/>Reviewer Agent]
        B5 -->|Warn| B6
        B5 -->|Fail| B7[修正指示]
        B7 --> B3
        B6 --> B8{PASS?}
        B8 -->|Yes| B9[Step 3b: アドバイス<br/>Advisor Agent]
        B8 -->|Warn| B9
        B8 -->|Fail| B10[再抽出指示]
        B10 --> B3
    end

    subgraph OUTPUT[出力フェーズ]
        B9 --> C1[Step 4: 統合エクスポート<br/>Exporter Agent]
        C1 --> C2[Excel出力<br/>3シート構成]
        C1 --> C3[JSON出力<br/>統合データ]
    end

    subgraph REVIEW[確認フェーズ]
        C2 --> D1[ユーザー確認]
        D1 --> D2{品質OK?}
        D2 -->|Yes| D3[案件完了]
        D2 -->|No| D4[再抽出 or 手動修正]
        D4 --> B3
    end

    A5 --> DONE[処理終了]
    D3 --> DONE
```

### 1.1 処理時間の目安

| フェーズ | 処理内容 | 1件あたり | 10件あたり |
|---------|---------|-----------|-----------|
| 入力 | ファイル配置 | 1分（手動） | 5分 |
| Step 1 | テキスト抽出/OCR | 5〜10秒 | 30〜60秒 |
| Step 2 | 構造化抽出（Claude API） | 10〜20秒 | 2〜3分 |
| Step 3a | 品質レビュー（Claude API） | 5〜15秒 | 1〜2分 |
| Step 3b | アドバイス（Claude API） | 5〜10秒 | 30〜60秒 |
| Step 4 | Excel/JSON出力 | 1〜3秒 | 1〜3秒 |
| 確認 | ユーザー確認 | 2〜5分 | 10〜20分 |
| **合計** | | **3〜6分** | **15〜30分** |

---

## 2. 案件処理パイプラインフロー

全自動パイプラインのステップ遷移を詳細に定義する。

```mermaid
sequenceDiagram
    participant User as ユーザー
    participant CLI as Claude Code CLI
    participant OCR as OCR Helper
    participant AI as Claude API
    participant Agent as Python Agent
    participant File as ファイルシステム

    User->>CLI: /pipeline input/
    activate CLI

    CLI->>File: 入力ファイル一覧取得
    File-->>CLI: ファイルリスト

    loop 各ファイル
        CLI->>OCR: Step 1: テキスト抽出
        activate OCR
        OCR->>File: ファイル読み取り
        OCR->>OCR: 形式判別・OCR
        OCR->>File: output/text/ に保存
        OCR-->>CLI: テキスト抽出完了
        deactivate OCR

        CLI->>Agent: Step 2: 構造化抽出
        activate Agent
        Agent->>AI: Claude API 呼出し<br/>(extract_prompt)
        AI-->>Agent: 19フィールドJSON
        Agent->>File: output/json/ に保存
        Agent-->>CLI: 抽出完了
        deactivate Agent

        opt レビュー有効
            CLI->>Agent: Step 3a: 品質レビュー
            activate Agent
            Agent->>AI: Claude API 呼出し<br/>(review_prompt)
            AI-->>Agent: PASS/WARN/FAIL
            Agent->>File: output/review/ に保存
            Agent-->>CLI: レビュー完了
            deactivate Agent
        end

        opt アドバイス有効
            CLI->>Agent: Step 3b: アドバイス
            activate Agent
            Agent->>AI: Claude API 呼出し<br/>(advise_prompt)
            AI-->>Agent: 業種/職種提案
            Agent->>File: output/advice/ に保存
            Agent-->>CLI: アドバイス完了
            deactivate Agent
        end
    end

    CLI->>Agent: Step 4: 統合エクスポート
    activate Agent
    Agent->>File: 全JSON読込
    Agent->>File: Excel + JSON出力
    Agent-->>CLI: エクスポート完了
    deactivate Agent

    CLI-->>User: ✅ パイプライン完了
    deactivate CLI
```

### 2.1 各ステップの入出力定義

| Step | 入力元 | 処理概要 | 出力先 | 所要時間 |
|------|--------|---------|--------|---------|
| **1** | input/*.{pdf,png,...} | ファイル種別判別→テキスト抽出/OCR | output/text/*.txt | 5〜10秒 |
| **2** | output/text/*.txt | Claude APIで19フィールド抽出→スキーマ検証 | output/json/*.json | 10〜20秒 |
| **3a** | output/json/*.json + output/text/*.txt | 4観点レビュー→PASS/WARN/FAIL判定 | output/review/*.json | 5〜15秒 |
| **3b** | output/json/*.json + output/text/*.txt | 業種/職種のAI提案 | output/advice/*.json | 5〜10秒 |
| **4** | output/{json,review,advice}/*.json | 3ソース統合→Excel/JSON出力 | output/excel/*.xlsx | 1〜3秒 |

### 2.2 スキップ条件

| Step | スキップ条件 | 動作 |
|------|-------------|------|
| 1 | output/text/ に同名ファイルあり | SKIP 表示、再利用 |
| 2 | output/json/ に同名ファイルあり | SKIP 表示、既存JSON読込 |
| 3a | --skip-review フラグ | レビュー未実施のまま後続処理へ |
| 3b | --skip-advice フラグ | アドバイス未実施のまま後続処理へ |
| 4 | --skip-export フラグ | エクスポート未実施、各JSONのみ保持 |

---

## 3. ファイル種別判別フロー

```mermaid
flowchart TD
    START[入力ファイル] --> EXT{拡張子判定}
    EXT -->|.pdf| PDF[PDF処理]
    EXT -->|.png/.jpg/.jpeg<br/>.tiff/.bmp| IMG[画像OCR処理]
    EXT -->|.docx| DOCX[Word新形式処理]
    EXT -->|.doc| DOC[Word旧形式処理]
    EXT -->|.xlsx/.xls| XLSX[Excel処理]
    EXT -->|.txt| TXT[テキスト読取]
    EXT -->|.md| MD[Markdown読取]
    EXT -->|その他| ERR[未対応エラー]

    PDF --> PDF_TXT{PyMuPDF<br/>テキスト抽出}
    PDF_TXT -->|テキストあり| OK[テキスト取得成功]
    PDF_TXT -->|空ページ| PDF_OCR{OCR実行?}
    PDF_OCR -->|Yes| OCR[pdf2image+jpn OCR]
    PDF_OCR -->|No| SKIP[空ページスキップ]
    OCR --> OK

    IMG --> IMG_OCR[pytesseract OCR<br/>lang=jpn+jpn_vert]
    IMG_OCR --> OK

    DOCX --> DOCX_PARSE[python-docx<br/>段落+テーブル抽出]
    DOCX_PARSE --> OK

    DOC --> DOC_TRY1{antiword}
    DOC_TRY1 -->|成功| OK
    DOC_TRY1 -->|失敗| DOC_TRY2{textutil<br/>macOS標準}
    DOC_TRY2 -->|成功| OK
    DOC_TRY2 -->|失敗| DOC_TRY3{catdoc}
    DOC_TRY3 -->|成功| OK
    DOC_TRY3 -->|失敗| DOC_ERR[エラーメッセージ<br/>代替手段提示]

    XLSX --> XLSX_PARSE[openpyxl<br/>全シート全セル]
    XLSX_PARSE --> OK

    TXT --> TXT_READ[UTF-8 読取]
    TXT_READ --> OK

    MD --> MD_READ[UTF-8 読取]
    MD_READ --> OK

    OK --> DONE[✓ テキスト抽出完了]
    ERR --> DONE_ERR[✗ エラー出力]
    SKIP --> DONE_WARN[! 警告出力]
    DOC_ERR --> DONE_ERR
```

### 3.1 対応ファイル形式詳細

| # | 形式 | 拡張子 | 処理エンジン | 日本語対応 | 制限 |
|---|------|--------|------------|-----------|------|
| 1 | PDF | .pdf | PyMuPDF + 必要時OCR | ○（縦横） | 100MBまで |
| 2 | PNG画像 | .png | pytesseract | ○（jpn+jpn_vert） | 300dpi推奨 |
| 3 | JPEG画像 | .jpg, .jpeg | pytesseract | ○ | 同上 |
| 4 | TIFF画像 | .tiff | pytesseract | ○ | マルチページ対応 |
| 5 | BMP画像 | .bmp | pytesseract | ○ | — |
| 6 | Word(新) | .docx | python-docx | ○ | テーブル対応 |
| 7 | Word(旧) | .doc | antiword/textutil/catdoc | △ | 3段階フォールバック |
| 8 | Excel | .xlsx, .xls | openpyxl | ○ | 全シート読取 |
| 9 | テキスト | .txt | 直接読取 | ○（UTF-8） | — |
| 10 | Markdown | .md | 直接読取 | ○（UTF-8） | — |

---

## 4. 品質レビュー判定フロー

```mermaid
flowchart TD
    START[レビュー開始] --> LOAD[抽出JSON + 元テキスト読込]

    LOAD --> CHECK1[観点1: 網羅性<br/>Completeness]
    LOAD --> CHECK2[観点2: 正確性<br/>Accuracy]
    LOAD --> CHECK3[観点3: 整合性<br/>Consistency]
    LOAD --> CHECK4[観点4: バイアス検出<br/>Bias Check]

    CHECK1 -->|AI評価| R1{全フィールド<br/>過不足なく抽出?}
    R1 -->|OK| R1_OK[✓]
    R1 -->|WARN| R1_WARN[△ 軽微欠落]
    R1 -->|FAIL| R1_FAIL[✗ 重大欠落]

    CHECK2 -->|AI評価| R2{数値・固有名詞<br/>正確?}
    R2 -->|OK| R2_OK[✓]
    R2 -->|WARN| R2_WARN[△ 表記揺れ]
    R2 -->|FAIL| R2_FAIL[✗ 桁間違い]

    CHECK3 -->|AI評価| R3{フィールド間<br/>矛盾なし?}
    R3 -->|OK| R3_OK[✓]
    R3 -->|WARN| R3_WARN[△ 軽微矛盾]
    R3 -->|FAIL| R3_FAIL[✗ 重大矛盾]

    CHECK4 -->|AI評価| R4{推測・捏造<br/>なし?}
    R4 -->|OK| R4_OK[✓]
    R4 -->|WARN| R4_WARN[△ 軽微推測]
    R4 -->|FAIL| R4_FAIL[✗ 捏造あり]

    R1_OK --> JUDGE{総合判定}
    R2_OK --> JUDGE
    R3_OK --> JUDGE
    R4_OK --> JUDGE

    R1_WARN --> JUDGE
    R2_WARN --> JUDGE
    R3_WARN --> JUDGE
    R4_WARN --> JUDGE

    R1_FAIL --> JUDGE
    R2_FAIL --> JUDGE
    R3_FAIL --> JUDGE
    R4_FAIL --> JUDGE

    JUDGE -->|全てOK| PASS[✅ PASS<br/>問題なし]
    JUDGE -->|WARNのみ| WARN[⚠️ WARN<br/>確認推奨]
    JUDGE -->|FAILあり| FAIL[❌ FAIL<br/>再抽出必要]

    PASS --> OUT[output/review/ に保存]
    WARN --> OUT
    FAIL --> OUT

    FAIL --> RETRY{最大リトライ<br/>2回未満?}
    RETRY -->|Yes| FIX[フィードバック反映<br/>→ 再抽出指示]
    RETRY -->|No| MANUAL[手動対応フラグ]

    FIX --> START
```

### 4.1 評価判定ロジック

```python
# 総合判定ロジック
def determine_review_result(check_results):
    statuses = [check['status'] for check in check_results.values()]
    
    if all(s == 'OK' for s in statuses):
        return 'PASS'  # 全てOK
    if any(s == 'FAIL' for s in statuses):
        return 'FAIL'  # 1つでもFAIL
    return 'WARN'      # WARNのみ
```

### 4.2 評価結果とアクション

| 評価結果 | 意味 | アクション |
|---------|------|-----------|
| **PASS** | 全ての観点で問題なし | そのままエクスポート可能 |
| **WARN** | 軽微な問題あり（必須項目不足/表記揺れ） | 確認後エクスポート可能 |
| **FAIL** | 重大問題（桁間違い/捏造/必須欠落） | 再抽出必須、自動リトライ |

### 4.3 問題フィールドと対応

| フィールド | よくある問題 | 影響度 | 対処法 |
|-----------|------------|--------|--------|
| salary.min/max | 桁間違い（万円↔円） | 高 | 元文書の単位を確認 |
| companyName | 表記揺れ（株⇔株式会社） | 低 | そのままでも可 |
| requiredSkills | 抜け・不足 | 中 | 元文書のスキル一覧を再確認 |
| location | 住所の不完全抽出 | 中 | 郵便番号から補完可能 |
| industry/category | 不明（source=unknown） | 低 | Advisorが補完 |

---

## 5. 業種・職種アドバイスフロー

```mermaid
flowchart TD
    START[アドバイス開始] --> LOAD[抽出JSON + 元テキスト読込]
    LOAD --> CHECK_SRC{業種/職種の<br/>source確認}

    CHECK_SRC -->|source=document| SKIP[明示あり: スキップ]
    CHECK_SRC -->|source=unknown| ANALYZE[業務内容分析開始]

    ANALYZE --> STEP1[Step 1: キーワード抽出]
    STEP1 --> STEP2[Step 2: 業種推定]
    STEP2 --> STEP3[Step 3: 職種推定]

    STEP2 --> IND_CHECK{業種判定}
    IND_CHECK -->|IT・通信| IND1[IT・通信<br/>ソフトウェア/Web/...]
    IND_CHECK -->|製造| IND2[製造<br/>自動車/電機/機械/...]
    IND_CHECK -->|金融| IND3[金融・保険<br/>銀行/証券/...]
    IND_CHECK -->|建設| IND4[建設・不動産]
    IND_CHECK -->|医療| IND5[医療・福祉]
    IND_CHECK -->|教育| IND6[教育]
    IND_CHECK -->|人材| IND7[人材・派遣]
    IND_CHECK -->|商社| IND8[商社・流通]
    IND_CHECK -->|サービス| IND9[サービス]
    IND_CHECK -->|官公庁| IND10[官公庁・公社]
    IND_CHECK -->|その他| IND11[その他]
    IND_CHECK -->|不明| IND12[不明]

    STEP3 --> CAT_CHECK{職種判定}
    CAT_CHECK -->|技術系| CAT1[エンジニア<br/>Web/汎用/インフラ/...]
    CAT_CHECK -->|管理系| CAT2[PM/PMO]
    CAT_CHECK -->|デザイン| CAT3[デザイナー]
    CAT_CHECK -->|営業系| CAT4[営業・マーケ]
    CAT_CHECK -->|管理部門| CAT5[経理/法務/総務]
    CAT_CHECK -->|コンサル| CAT6[コンサルタント]
    CAT_CHECK -->|サポート| CAT7[サポート]
    CAT_CHECK -->|不明| CAT8[その他/不明]

    IND1 --> SCORE1[確信度算出]
    IND2 --> SCORE1
    IND3 --> SCORE1
    IND4 --> SCORE1
    IND5 --> SCORE1
    IND6 --> SCORE1
    IND7 --> SCORE1
    IND8 --> SCORE1
    IND9 --> SCORE1
    IND10 --> SCORE1
    IND11 --> SCORE1
    IND12 --> SCORE1

    CAT1 --> SCORE2[確信度算出]
    CAT2 --> SCORE2
    CAT3 --> SCORE2
    CAT4 --> SCORE2
    CAT5 --> SCORE2
    CAT6 --> SCORE2
    CAT7 --> SCORE2
    CAT8 --> SCORE2

    SCORE1 --> EVIDENCE[根拠引用<br/>元文書該当箇所]
    SCORE2 --> EVIDENCE

    EVIDENCE --> OUTPUT[output/advice/ に保存]
    SKIP --> OUTPUT
```

### 5.1 業種マスタ（12区分）

| 大分類 | 中分類例 | 判定キーワード例 |
|--------|---------|----------------|
| IT・通信 | ソフトウェア, ハードウェア, Web, ゲーム | 開発, エンジニア, システム, Web, アプリ |
| 製造 | 自動車, 電機, 機械, 化学, 食品 | 工場, 製造, ライン, 生産技術, 品質管理 |
| 金融・保険 | 銀行, 証券, 保険, FinTech | 金融, 証券, 保険, 融資, 資産運用 |
| 建設・不動産 | 建設, 土木, 不動産 | 建設, 建築, 設計, 施工管理, 不動産 |
| 医療・福祉 | 病院, 介護, 調剤 | 医療, 看護, 介護, 薬剤, クリニック |
| 教育 | 学校, 塾, eラーニング | 教育, 講師, 研修, 教材, スクール |
| 人材・派遣 | 人材紹介, 派遣, アウトソース | 人材, 採用, 派遣, 紹介, キャリア |
| 商社・流通 | 商社, 物流, 小売, EC | 商社, 物流, 倉庫, 配送, 小売, EC |
| サービス | コンサル, 飲食, 旅行, エンタメ | コンサル, 飲食, ホテル, 旅行, エンタメ |
| 官公庁・公社 | 国, 地方公共団体 | 官公庁, 市役所, 区役所, 省庁 |
| その他 | 上記以外 | — |
| 不明 | 判断不能 | — |

### 5.2 職種マスタ（8区分）

| 大分類 | 中分類例 | 判定キーワード例 |
|--------|---------|----------------|
| エンジニア | Web系, 汎用系, インフラ, セキュリティ, AI/ML, 組込み, モバイル | Java, Python, AWS, 開発, プログラミング, テスト |
| プロジェクトマネジメント | PM, PMO, ブリッジSE | PM, PJM, プロジェクト管理, 進捗管理 |
| デザイナー | UI/UX, グラフィック, Webデザイン | デザイン, Figma, Photoshop, UI, UX |
| 営業・マーケティング | 法人営業, 個人営業, マーケ, PR | 営業, マーケ, 販売, 顧客, プロモーション |
| 管理部門 | 経理, 法務, 総務, 人事, 広報 | 経理, 会計, 法務, 総務, 人事, 給与 |
| コンサルタント | ITコンサル, 戦略コンサル | コンサル, 分析, 改善提案, 戦略 |
| サポート・ヘルプデスク | テクニカルサポート, カスタマーサポート | サポート, ヘルプデスク, 問合せ, 対応 |
| その他/不明 | 上記以外/判断不能 | — |

---

## 6. 高精度抽出ワークフロー

```mermaid
flowchart TD
    START[高精度抽出開始<br/>thorough-extraction] --> INPUT[入力ファイル]

    subgraph P1[Phase 1: テキスト準備]
        INPUT --> OCR[テキスト抽出/OCR]
        OCR --> TEXT[生テキスト]
    end

    subgraph P2[Phase 2: 並列3視点抽出]
        TEXT --> A1[抽出A<br/>網羅性重視]
        TEXT --> A2[抽出B<br/>正確性重視]
        TEXT --> A3[抽出C<br/>構造化重視]
        A1 --> R1[結果A]
        A2 --> R2[結果B]
        A3 --> R3[結果C]
    end

    subgraph P3[Phase 3: 結果合成]
        R1 --> SYNTH[合成エージェント<br/>最良選定 + マージ]
        R2 --> SYNTH
        R3 --> SYNTH
        SYNTH --> BEST[最良結果]
    end

    subgraph P4[Phase 4: 検証ループ<br/>最大3回]
        BEST --> V1[検証1<br/>網羅性]
        BEST --> V2[検証2<br/>正確性]
        BEST --> V3[検証3<br/>整合性]
        V1 --> JUDGE2{全検証PASS?}
        V2 --> JUDGE2
        V3 --> JUDGE2
        JUDGE2 -->|Yes| FINAL[✅ 最終結果]
        JUDGE2 -->|No + 残り回数あり| FIX2[フィードバック反映<br/>→ 再抽出]
        FIX2 --> BEST
        JUDGE2 -->|No + 上限到達| FINAL
    end

    subgraph P5[Phase 5: 出力]
        FINAL --> META[メタデータ付与<br/>iterations/confidence調整]
        META --> OUT[結果返却]
    end
```

### 6.1 各抽出エージェントの役割

| エージェント | 重視観点 | temperature | プロンプト特徴 |
|------------|---------|-------------|--------------|
| 抽出A（網羅性重視） | 情報の過不足なく抽出 | 0.1 | 「文中の全ての情報を漏らさず抽出」 |
| 抽出B（正確性重視） | 数字/固有名詞の正確性 | 0.1 | 「桁・単位を厳密にチェック」 |
| 抽出C（構造化重視） | 業種/職種の適切な分類 | 0.1 | 「スキルの必須/歓迎を区別」 |

### 6.2 検証ループの判定基準

```python
MAX_ITERATIONS = 3
iteration = 0

while iteration < MAX_ITERATIONS:
    # 3つの検証器が並列実行
    v1 = verify_completeness(extracted, original)  # 網羅性
    v2 = verify_accuracy(extracted, original)       # 正確性
    v3 = verify_consistency(extracted, original)    # 整合性

    should_retry = v1.shouldReExtract or v2.shouldReExtract or v3.shouldReExtract
    all_ok = v1.isAccurate and v2.isAccurate and v3.isAccurate
    avg_score = (v1.score + v2.score + v3.score) / 3

    if not should_retry and all_ok and avg_score >= 0.7:
        break  # ✅ 合格

    if should_retry and iteration < MAX_ITERATIONS - 1:
        # フィードバックを反映して再抽出
        extracted = re_extract_with_feedback(extracted, feedbacks)
        iteration++
    else:
        break  # 上限到達
```

---

## 7. Claude Code 操作フロー

```mermaid
flowchart TD
    START[Claude Code 起動] --> INIT[.claude/settings.json 読込]

    INIT --> CMD{ユーザー操作}

    CMD -->|/pipeline input/| PIPE[パイプライン全自動実行<br/>→ MCP run_pipeline]
    CMD -->|/extract input/sample.pdf| EXT[単一ファイル抽出<br/>→ MCP extract_case]
    CMD -->|/review 20240620-001| REV[単一案件レビュー<br/>→ MCP review_case]
    CMD -->|/advise all| ADV[全案件アドバイス<br/>→ MCP advise_case]
    CMD -->|/export| EXP[Excel/JSON出力<br/>→ MCP export_results]
    CMD -->|/status| STA[状態確認<br/>→ MCP get_status]
    CMD -->|/batch input/ --thorough| BAT[高精度バッチ<br/>→ Workflow実行]
    CMD -->|/schema| SCH[スキーマ表示<br/>→ case_schema.json読込]
    CMD -->|/schema --validate| SCHV[スキーマ検証<br/>→ MCP validate_schema]

    PIPE --> DONE[✓ 完了]
    EXT --> DONE
    REV --> DONE
    ADV --> DONE
    EXP --> DONE
    STA --> SHOW[状態表示]
    BAT --> WF[ワークフロー起動]
    WF --> DONE
    SCH --> SHOW2[スキーマ表示]
    SCHV --> SHOW3[検証結果表示]
```

### 7.1 コマンド別呼出し先

| スラッシュコマンド | 呼出し先 | 内部処理 | 応答時間 |
|------------------|---------|---------|---------|
| `/pipeline` | MCP: run_pipeline | bash run_pipeline.sh 経由 | ファイル数依存 |
| `/extract` | MCP: extract_case | ocr_helper + extractor | 15〜30秒 |
| `/review all` | Workflow: batch-review.js | 全JSON並列レビュー | 3〜5分 |
| `/advise all` | 逐次: advisor.py | 全案件アドバイス | 1〜2分 |
| `/export` | MCP: export_results | exporter.py | 1〜3秒 |
| `/status` | MCP: get_status | ファイル件数集計 | 1秒未満 |
| `/batch --thorough` | Workflow: thorough-extraction.js | 3視点抽出+検証ループ | 1〜3分/件 |
| `/schema` | 直接読込 | case_schema.json | 1秒未満 |

### 7.2 業務シナリオ別の最適コマンド

| シナリオ | 目的 | 推奨コマンド | 所要時間 |
|---------|------|-------------|---------|
| 毎朝の新着案件処理 | 全自動で素早く処理 | `/pipeline input/` | 1〜5分 |
| 重要案件の高精度抽出 | 検証付きで確実に抽出 | `/batch input/ --thorough` | 3〜10分/件 |
| 週次の品質確認 | 全案件の品質チェック | `/review all` → `/status` | 3〜5分 |
| 月次のレポート出力 | 統合データ出力 | `/export --format both` | 1〜3秒 |
| 処理状況の確認 | 進捗把握 | `/status` | 1秒 |
| 問題案件の発見 | 品質問題の洗い出し | `/review all` → FAIL案件を確認 | 3〜5分 |

---

## 8. エラーハンドリングフロー

```mermaid
flowchart TD
    START[エラー発生] --> TYPE{エラー種別}

    TYPE -->|APIエラー<br/>401/429/500| API[Claude API エラー]
    TYPE -->|ファイル不在<br/>/破損/形式異常| FILE[ファイルエラー]
    TYPE -->|OCR失敗<br/>/文字化け| OCR_ERR[OCRエラー]
    TYPE -->|JSONパース<br/>/スキーマ不適合| JSON_ERR[JSONエラー]
    TYPE -->|システム<br/>/モジュール不足| SYS_ERR[システムエラー]

    subgraph API_ERR[APIエラー処理]
        API --> RETRY{リトライ可能?}
        RETRY -->|Yes| WAIT[5秒待機]
        WAIT --> RETRY2{2回目}
        RETRY2 -->|成功| OK[✓ 処理継続]
        RETRY2 -->|失敗| RETRY3{3回目}
        RETRY3 -->|成功| OK
        RETRY3 -->|失敗| API_FAIL[✗ APIエラー<br/>処理スキップ]
    end

    subgraph FILE_ERR[ファイルエラー処理]
        FILE --> SKIP[SKIP: 次のファイルへ]
        SKIP --> LOG1[エラーログ出力]
    end

    subgraph OCR_ERR[OCRエラー]
        OCR_ERR --> OCR_RETRY{リトライ?}
        OCR_RETRY -->|Yes| OCR2[解像度変更/角度補正]
        OCR2 --> OCR_RETRY2{成功?}
        OCR_RETRY2 -->|Yes| OK
        OCR_RETRY2 -->|No| OCR_FAIL[✗ OCR失敗<br/>手動フラグ]
        OCR_RETRY -->|No| OCR_FAIL
    end

    subgraph JSON_ERR[JSONエラー]
        JSON_ERR --> PARSE{JSONパース<br/>エラー?}
        PARSE -->|Yes| SAVE_RAW[生レスポンス保存]
        SAVE_RAW --> JSON_FAIL[✗ パース失敗]
        PARSE -->|No| SCHEMA_ERR{スキーマ<br/>不適合?}
        SCHEMA_ERR -->|Yes| SCHEMA_WARN[⚠️ WARN<br/>処理継続]
        SCHEMA_ERR -->|No| OK
    end

    subgraph SYS_ERR[システムエラー]
        SYS_ERR --> CHECK_MOD{モジュール<br/>不足?}
        CHECK_MOD -->|Yes| INSTALL[モジュールインストール指示]
        INSTALL --> SYS_FAIL[✗ インストール後再実行]
        CHECK_MOD -->|No| UNKNOWN[不明なエラー]
        UNKNOWN --> SYS_FAIL
    end

    API_FAIL --> CONTINUE{全体継続?}
    LOG1 --> CONTINUE
    OCR_FAIL --> CONTINUE
    JSON_FAIL --> CONTINUE
    SCHEMA_WARN --> CONTINUE

    CONTINUE -->|Yes| NEXT[次の処理へ]
    CONTINUE -->|No| ABORT[中断]
```

### 8.1 エラーコード一覧

| コード | 種別 | メッセージ例 | リトライ | 全体影響 |
|--------|------|------------|---------|---------|
| E001 | ファイル不在 | `[ERROR] ファイルが見つかりません` | なし | スキップ |
| E002 | 未対応形式 | `[ERROR] 未対応のファイル形式です` | なし | スキップ |
| E010 | OCR失敗 | `[ERROR] OCR処理失敗: ...` | 1回 | スキップ |
| E020 | API 401 | `[ERROR] API認証エラー` | なし | **中断** |
| E021 | API 429 | `[ERROR] レート制限エラー` | 3回 | 待機後継続 |
| E022 | API 500 | `[ERROR] APIサーバーエラー` | 3回 | スキップ |
| E030 | JSONパース | `[ERROR] JSONパース失敗` | なし | スキップ |
| E031 | スキーマ不適合 | `[WARN] スキーマ検証エラー` | なし | **継続** |
| E040 | モジュール不足 | `[ERROR] anthropic が未インストール` | なし | **中断** |
| E050 | Excel出力失敗 | `[ERROR] Excel出力失敗: ...` | なし | **中断** |

### 8.2 ユーザーへの通知

```text
[OK]    成功: ファイル保存完了 / 抽出完了
[INFO]  情報: 処理開始 / 処理終了
[SKIP]  スキップ: 既に処理済み / 対象外ファイル
[WARN]  警告: スキーマ検証で軽微な問題 / 表記揺れ
[ERROR] エラー: APIエラー / ファイル破損 / 処理中断
[PROCESS] 処理中: 現在の処理ファイル名
```

---

## 9. 付録: 画面遷移・操作手順

### 9.1 Claude Code 操作マップ

```mermaid
flowchart LR
    subgraph MAIN[起動]
        HOME[claude 起動<br/>cd ses-match] --> PROMPT[プロンプト入力]
    end

    subgraph CMD[コマンド一覧]
        PROMPT --> EXTRACT[/extract<br/>案件抽出]
        PROMPT --> REVIEW[/review<br/>品質レビュー]
        PROMPT --> ADVISE[/advise<br/>業種提案]
        PROMPT --> EXPORT[/export<br/>データ出力]
        PROMPT --> PIPELINE[/pipeline<br/>全自動実行]
        PROMPT --> STATUS[/status<br/>状態確認]
        PROMPT --> BATCH[/batch<br/>バッチ処理]
        PROMPT --> SCHEMA[/schema<br/>スキーマ管理]
    end

    subgraph RES[結果]
        EXTRACT --> JSON[output/json/]
        REVIEW --> RPT[output/review/]
        ADVISE --> ADV_OUT[output/advice/]
        EXPORT --> XLSX[output/excel/]
        STATUS --> DISP[画面表示]
    end
```

### 9.2 初回セットアップ手順

```
1. 環境構築
   └─ pip install -r requirements.txt
   └─ brew install tesseract tesseract-lang
   └─ export ANTHROPIC_API_KEY=sk-...

2. 起動
   └─ cd ses-match
   └─ claude

3. 初回動作確認
   └─ /pipeline input/           # 全自動実行
   └─ /status                    # 状態確認
   └─ /export --format both       # 出力確認
```

### 9.3 日次運用サイクル

```mermaid
flowchart TD
    AM[☀ 朝: 新着案件を input/ に配置] --> PIPE[/pipeline input/ 実行]
    PIPE --> CHECK[結果確認<br/>/status で進捗]
    CHECK --> ISSUE{問題案件<br/>ある?}
    ISSUE -->|No| EXP[/export 出力]
    ISSUE -->|Yes| FIX[該当案件を<br/>--thorough で再抽出]

    FIX --> CHECK2[再確認]
    CHECK2 -->|OK| EXP

    EXP --> REPORT[レポート配布]
    REPORT --> PM[📅 月次: 品質監査]
    PM --> AUDIT[/status --detail で全体確認]
    AUDIT --> ARCHIVE[古いデータをアーカイブ]
```

### 9.4 処理状態の見方

```text
/status 実行例:

📊 案件抽出パイプライン ステータス
====================================
入力ファイル:       12 件
テキスト抽出済み:   12 件  (100%)
構造化抽出済み:     12 件  (100%)
レビュー完了:       10 件  (83%)
  PASS: 7  WARN: 2  FAIL: 1
アドバイス完了:      8 件  (67%)
平均抽出信頼度:     0.87
====================================
最近の抽出:
  20240620-001.pdf  (conf: 0.92)
  20240620-002.docx (conf: 0.85)
  20240620-003.png  (conf: 0.78)
====================================
```
