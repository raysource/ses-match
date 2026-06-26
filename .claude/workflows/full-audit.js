// ==============================================================
// 全案件監査ワークフロー
// full-audit.js
//
// 全案件を対象に包括的な監査を実行
// - 最新の不完全案件を検出
// - 品質スコアリング
// - ボトルネック分析
// - レポート生成
// ==============================================================

export const meta = {
  name: 'full-audit',
  description: '全案件の品質監査（不完全検出・スコアリング・レポート生成）',
  phases: [
    { title: 'インベントリ', detail: '全ファイルをスキャン' },
    { title: '品質分析', detail: 'スコアリングと問題検出' },
    { title: 'ボトルネック分析', detail: 'システム改善点の発見' },
    { title: 'レポート生成', detail: '監査レポートを出力' },
  ],
};

const AUDIT_SCHEMA = {
  type: 'object',
  properties: {
    inventory: {
      type: 'object',
      properties: {
        totalInputFiles: { type: 'integer' },
        extracted: { type: 'integer' },
        reviewed: { type: 'integer' },
        advised: { type: 'integer' },
        pctExtracted: { type: 'number' },
        pctReviewed: { type: 'number' },
      },
      required: ['totalInputFiles', 'extracted', 'reviewed', 'advised'],
    },
    quality: {
      type: 'object',
      properties: {
        avgConfidence: { type: 'number' },
        passRate: { type: 'number' },
        commonIssues: { type: 'array', items: { type: 'string' } },
        weakFields: { type: 'array', items: { type: 'string' } },
      },
      required: ['avgConfidence', 'passRate', 'commonIssues', 'weakFields'],
    },
    recommendations: { type: 'array', items: { type: 'string' } },
    report: { type: 'string' },
  },
  required: ['inventory', 'quality', 'recommendations', 'report'],
};

const PROJECT_ROOT = '/Users/howard/Desktop/pm/ses-match';


// ==============================================================
// メイン処理
// ==============================================================

phase('インベントリ');

log('全案件ファイルのスキャンを開始...');

// ファイル調査
const inventory = await agent(`
プロジェクト ${PROJECT_ROOT} の以下のディレクトリを調査し、ファイル数を報告してください。

調査対象:
1. input/ - 入力ファイル
2. output/text/ - テキスト抽出結果
3. output/json/ - 抽出JSON
4. output/review/ - レビューレポート
5. output/advice/ - アドバイス結果

各ディレクトリについて:
- ファイル数
- 最終更新日時が最も新しいファイル
- 空のファイル数（0バイト）

JSONで出力してください。
`, {
  label: 'ファイルインベントリ',
  phase: 'インベントリ',
  schema: {
    type: 'object',
    properties: {
      input: { type: 'object', properties: { count: { type: 'integer' }, latest: { type: 'string' }, empty: { type: 'integer' } }, required: ['count'] },
      text: { type: 'object', properties: { count: { type: 'integer' }, latest: { type: 'string' }, empty: { type: 'integer' } }, required: ['count'] },
      json: { type: 'object', properties: { count: { type: 'integer' }, latest: { type: 'string' }, empty: { type: 'integer' } }, required: ['count'] },
      review: { type: 'object', properties: { count: { type: 'integer' }, latest: { type: 'string' }, empty: { type: 'integer' } }, required: ['count'] },
      advice: { type: 'object', properties: { count: { type: 'integer' }, latest: { type: 'string' }, empty: { type: 'integer' } }, required: ['count'] },
    },
    required: ['input', 'text', 'json', 'review', 'advice'],
  },
});

if (!inventory) {
  log('インベントリ取得失敗');
  return { error: 'Inventory scan failed' };
}

log(`入力: ${inventory.input.count}件, 抽出JSON: ${inventory.json.count}件, レビュー: ${inventory.review.count}件`);


// ==============================================================
// 品質分析
// ==============================================================

phase('品質分析');

// 抽出JSONを読み取り、品質を分析
const qualityAnalysis = await agent(`
あなたはデータ品質アナリストです。
プロジェクト ${PROJECT_ROOT}/output/json/ にある全抽出JSONを分析し、品質レポートを生成してください。

分析項目：
1. 各JSONの confidence 値を集計し、平均・最低・最高を計算
2. 各案件の業種(industry.primary) 分布を集計
3. 各案件の職種(category.primary) 分布を集計
4. 空または null が多いフィールドを特定（弱いフィールド）
5. 共通する問題パターン

また、${PROJECT_ROOT}/output/review/ のレビューレポートも分析し：
- PASS/WARN/FAIL の分布
- よくある警告パターン
- 改善が必要な案件一覧

総合的な品質スコアを算出し、改善点を提案してください。

出力はJSON形式で、inventory は以下の値を使用：
inputFiles=${inventory.input.count}, extracted=${inventory.json.count}, reviewed=${inventory.review.count}, advised=${inventory.advice.count}
`, {
  label: '品質分析',
  phase: '品質分析',
  schema: AUDIT_SCHEMA,
});

if (!qualityAnalysis) {
  log('品質分析失敗');
  return { error: 'Quality analysis failed' };
}

log(`品質: 平均信頼度=${qualityAnalysis.quality.avgConfidence}, PASS率=${qualityAnalysis.quality.passRate}%`);


// ==============================================================
// ボトルネック分析
// ==============================================================

phase('ボトルネック分析');

// 処理パイプラインの各ステップの変換率を分析
const extractRate = inventory.input.count > 0
  ? Math.round((inventory.json.count / inventory.input.count) * 100)
  : 0;
const reviewRate = inventory.json.count > 0
  ? Math.round((inventory.review.count / inventory.json.count) * 100)
  : 0;
const adviceRate = inventory.json.count > 0
  ? Math.round((inventory.advice.count / inventory.json.count) * 100)
  : 0;

log(`変換率: 抽出=${extractRate}%, レビュー=${reviewRate}%, アドバイス=${adviceRate}%`);

// ボトルネック分析
const bottlenecks = await agent(`
案件抽出パイプラインのボトルネック分析をしてください。

処理ステップごとの変換率:
1. 入力ファイル → テキスト抽出: ${inventory.text.count}/${inventory.input.count}
2. テキスト → 構造化JSON抽出: ${inventory.json.count}/${inventory.text.count}
3. JSON → レビュー: ${inventory.review.count}/${inventory.json.count}
4. JSON → アドバイス: ${inventory.advice.count}/${inventory.json.count}

品質問題:
- 平均信頼度: ${qualityAnalysis.quality.avgConfidence}
- PASS率: ${qualityAnalysis.quality.passRate}%
- 共通問題: ${JSON.stringify(qualityAnalysis.quality.commonIssues)}
- 弱いフィールド: ${JSON.stringify(qualityAnalysis.quality.weakFields)}

分析して以下の情報を提供してください：
1. 最もボトルネックになっているステップと理由
2. 品質を最も向上させるための具体的な改善アクション（3つまで）
3. 優先的に対処すべき案件（FAIL案件のうち重要度が高いもの）
4. プロンプトやスキーマの改善提案
`, {
  label: 'ボトルネック分析',
  phase: 'ボトルネック分析',
  schema: {
    type: 'object',
    properties: {
      mainBottleneck: { type: 'string' },
      bottleneckReason: { type: 'string' },
      improvements: { type: 'array', items: { type: 'string' }, maxItems: 3 },
      priorityCases: { type: 'array', items: { type: 'string' } },
      promptImprovements: { type: 'array', items: { type: 'string' } },
    },
    required: ['mainBottleneck', 'improvements'],
  },
});


// ==============================================================
// レポート生成
// ==============================================================

phase('レポート生成');

// 総合監査レポートを生成
const auditReport = `
# 案件抽出パイプライン 監査レポート
生成日時: ${new Date().toISOString()}

## 1. インベントリ
| 項目 | 数 |
|------|-----|
| 入力ファイル | ${inventory.input.count} |
| テキスト抽出済み | ${inventory.text.count} |
| 構造化抽出済み | ${inventory.json.count} |
| レビュー完了 | ${inventory.review.count} |
| アドバイス完了 | ${inventory.advice.count} |

## 2. 変換率
- 入力→抽出: ${extractRate}%
- 抽出→レビュー: ${reviewRate}%
- 抽出→アドバイス: ${adviceRate}%

## 3. 品質スコア
- 平均抽出信頼度: ${qualityAnalysis.quality.avgConfidence}
- PASS率: ${qualityAnalysis.quality.passRate}%
- 共通問題: ${qualityAnalysis.quality.commonIssues.join(', ')}
- 弱いフィールド: ${qualityAnalysis.quality.weakFields.join(', ')}

## 4. ボトルネック
- 主なボトルネック: ${bottlenecks?.mainBottleneck || '分析不可'}
- 理由: ${bottlenecks?.bottleneckReason || ''}

## 5. 改善提案
${(bottlenecks?.improvements || []).map((imp, i) => `${i + 1}. ${imp}`).join('\n')}

## 6. レコメンデーション
${qualityAnalysis.recommendations.map((r, i) => `${i + 1}. ${r}`).join('\n')}
`;

log('監査レポート生成完了');

return {
  auditDate: new Date().toISOString(),
  inventory: qualityAnalysis.inventory,
  quality: qualityAnalysis.quality,
  bottlenecks: bottlenecks || { mainBottleneck: '分析不可', improvements: [] },
  recommendations: qualityAnalysis.recommendations,
  report: auditReport,
  conversionRates: {
    extractionRate: extractRate,
    reviewRate: reviewRate,
    adviceRate: adviceRate,
  },
  summary: `【監査結果】全${inventory.input.count}件中${inventory.json.count}件抽出完了（${extractRate}%）、` +
    `品質PASS率${qualityAnalysis.quality.passRate}%、平均信頼度${qualityAnalysis.quality.avgConfidence}。` +
    `${bottlenecks ? '主なボトルネック: ' + bottlenecks.mainBottleneck : ''}`,
};
