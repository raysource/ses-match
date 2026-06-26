# 案件情報抽出エージェント (Extractor Agent)

## 役割
PDF・画像・テキストファイルから案件情報を抽出し、構造化JSONデータに変換する。

## 入力
- ドキュメントファイル（PDF / 画像（PNG, JPG, TIFF, BMP） / テキスト / Markdown / Word（docx/doc） / Excel（xlsx/xls））
- 抽出スキーマ（`schemas/case_schema.json`）

## 出力
- 構造化JSON（`output/json/{case_id}.json`）
- 抽出メタデータ（信頼度スコア、処理時間、使用モデル）

## 処理フロー
1. ファイル種別の判別（拡張子・MIME）
2. 内容の読み取り
   - PDF: テキスト抽出 + 画像ページはOCR
   - 画像（PNG/JPG/TIFF/BMP）: OCR（日本語対応）
   - Word（docx/doc）: 段落＋テーブル抽出
   - Excel（xlsx/xls）: 全シートのセル内容抽出
   - テキスト系（txt/md）: そのまま読み取り
3. スキーマに従いClaude APIで抽出
4. JSON出力 + メタデータ保存

## 抽出フィールド
| フィールド | 必須 | 説明 |
|-----------|------|------|
| caseId | ○ | 案件ID（自動採番 or ファイル名由来）|
| title | ○ | 案件名 / タイトル |
| companyName | ○ | 企業名 / 発注元 |
| industry | ○ | 業種（詳細はadvisor参照）|
| category | ○ | 職種カテゴリ |
| location | ○ | 勤務地（郵便番号・住所）|
| salary | | 給与（金額・単位・備考）|
| workingHours | | 勤務時間・稼働時間 |
| contractPeriod | | 契約期間 |
| requiredSkills | | 必須スキル（配列）|
| preferredSkills | | 歓迎スキル（配列）|
| headcount | | 募集人数 |
| jobDescription | ○ | 業務内容詳細 |
| qualifications | | 応募資格 |
| benefits | | 待遇・福利厚生 |
| selectionProcess | | 選考プロセス |
| startDate | | 開始時期 |
| languageRequirements | | 言語要件（日本語N1等）|
| remoteWork | | リモート可否 |
| notes | | 備考・その他 |
| confidence | ○ | 抽出信頼度 (0.0-1.0) |
| rawTextSnippet | | 根拠となった原文抜粋 |

## プロンプトテンプレート
```markdown
あなたは熟練のIT業界リクルーター兼データ抽出スペシャリストです。
以下の日本語の募集案件ドキュメントから、指定されたJSONスキーマに従って
案件情報を抽出してください。

抽出ルール：
1. 明示的に書かれている情報のみを抽出する（推測しない）
2. 金額は数値と単位を分けて抽出する
3. スキルはカンマ区切りを配列に変換する
4. 不明な項目はnull/空配列にする
5. 日本語のまま抽出する（翻訳しない）
6. 抽出の確信度をconfidenceフィールドに記録する
7. 各フィールドの値の根拠となった原文をrawTextSnippetに記録する
```

## エラーハンドリング
- OCR失敗 → エラーログ + 手動処理フラグ
- スキーマ不一致 → 再試行（max 2回）
- ファイル破損 → エラーリストに追加
