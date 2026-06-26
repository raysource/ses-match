// ==============================================================
// 一括レビューワークフロー
// batch-review.js
//
// 全抽出済み案件を並列レビュー + 一括エクスポート
// - 既存抽出JSONを検出
// - 未レビュー案件のみ並列レビュー
// - 集計結果をエクスポート
// ==============================================================

export const meta = {
  name: 'batch-review',
  description: '全抽出済み案件を並列レビューし、結果を集計・エクスポート',
  phases: [
    { title: '案件スキャン', detail: '抽出済みJSONを検出' },
    { title: '並列レビュー', detail: '各案件を個別レビュー' },
    { title: 'アドバイス', detail: '業種/カテゴリを提案' },
    { title: '集計・出力', detail: '結果を統合してExcel出力' },
  ],
};

const REVIEW_SCHEMA = {
  type: 'object',
  properties: {
    caseId: { type: 'string' },
    reviewResult: { type: 'string', enum: ['PASS', 'WARN', 'FAIL'] },
    overallAssessment: { type: 'string' },
    checkResults: {
      type: 'object',
      properties: {
        completeness: {
          type: 'object',
          properties: {
            status: { type: 'string', enum: ['OK', 'WARN', 'FAIL'] },
            missingFields: { type: 'array', items: { type: 'string' } },
            details: { type: 'string' },
          },
          required: ['status', 'details'],
        },
        accuracy: {
          type: 'object',
          properties: {
            status: { type: 'string', enum: ['OK', 'WARN', 'FAIL'] },
            issues: { type: 'array', items: { type: 'string' } },
            details: { type: 'string' },
          },
          required: ['status', 'details'],
        },
        consistency: {
          type: 'object',
          properties: {
            status: { type: 'string', enum: ['OK', 'WARN', 'FAIL'] },
            issues: { type: 'array', items: { type: 'string' } },
            details: { type: 'string' },
          },
          required: ['status', 'details'],
        },
      },
      required: ['completeness', 'accuracy', 'consistency'],
    },
    recommendedActions: { type: 'array', items: { type: 'string' } },
  },
  required: ['caseId', 'reviewResult', 'checkResults'],
};

const ADVICE_SCHEMA = {
  type: 'object',
  properties: {
    caseId: { type: 'string' },
    industrySuggestions: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          primary: { type: 'string' },
          subcategory: { type: 'string' },
          confidence: { type: 'number' },
          rationale: { type: 'string' },
          evidence: { type: 'array', items: { type: 'string' } },
        },
        required: ['primary', 'confidence', 'rationale'],
      },
    },
    categorySuggestions: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          primary: { type: 'string' },
          subcategory: { type: 'string' },
          confidence: { type: 'number' },
          rationale: { type: 'string' },
          evidence: { type: 'array', items: { type: 'string' } },
        },
        required: ['primary', 'confidence', 'rationale'],
      },
    },
  },
  required: ['caseId'],
};

const PROJECT_ROOT = '/Users/howard/Desktop/pm/ses-match';


// ==============================================================
// メイン処理
// ==============================================================

phase('案件スキャン');

log('抽出済みJSONをスキャン中...');

// ファイル一覧は args から渡すか、直接パスを指定
const jsonDir = args?.jsonDir || PROJECT_ROOT + '/output/json';
const textDir = args?.textDir || PROJECT_ROOT + '/output/text';

// agent でファイル一覧を取得 (Bash が使えない場合の代替)
const fileList = await agent(`
プロジェクトの ${jsonDir} ディレクトリと ${textDir} ディレクトリにあるファイル一覧を調べてください。

以下の形式で返してください：
{
  "jsonFiles": ["file1.json", "file2.json", ...],
  "textFiles": ["file1.txt", "file2.txt", ...]
}

注意：ディレクトリが存在しない場合は空配列を返してください。
`, {
  label: 'ファイル一覧取得',
  phase: '案件スキャン',
  schema: {
    type: 'object',
    properties: {
      jsonFiles: { type: 'array', items: { type: 'string' } },
      textFiles: { type: 'array', items: { type: 'string' } },
    },
    required: ['jsonFiles', 'textFiles'],
  },
});

if (!fileList || !fileList.jsonFiles || fileList.jsonFiles.length === 0) {
  log('抽出JSONが見つかりません。先に /extract で抽出を実行してください。');
  return { error: 'No extracted cases found', jsonFiles: [] };
}

// JSONファイルとテキストファイルのマッピング
const cases = fileList.jsonFiles
  .filter((f) => f.endsWith('.json'))
  .map((jf) => {
    const stem = jf.replace('.json', '');
    const textFile = fileList.textFiles.find((tf) => tf.startsWith(stem));
    return {
      jsonFile: jsonDir + '/' + jf,
      textFile: textDir + '/' + (textFile || stem + '.txt'),
      caseId: stem,
    };
  });

log(`${cases.length} 件の案件を検出`);


// ==============================================================
// 並列レビュー
// ==============================================================

phase('並列レビュー');

// 各案件を並列レビュー
const reviews = await pipeline(
  cases,

  // Stage 1: レビュー実行
  async (case_) => {
    const reviewResult = await agent(`
あなたは案件データ品質保証スペシャリストです。
以下の案件データをレビューしてください。

【案件ID】${case_.caseId}
【抽出JSON】${case_.jsonFile}
【元テキスト】${case_.textFile}

レビュー観点：
1. 網羅性 - 元文書の全情報が抽出されているか
2. 正確性 - 数値・固有名詞に誤りがないか
3. 整合性 - 矛盾がないか
4. 推測・捏造が含まれていないか

出力はJSON形式で、各チェックの status は OK/WARN/FAIL としてください。
${case_.textFile.startsWith('[ERROR]') ? '※元テキストファイルが見つからない可能性があります。可能な範囲でレビューしてください。' : ''}
`, {
      label: `レビュー: ${case_.caseId}`,
      phase: '並列レビュー',
      schema: REVIEW_SCHEMA,
    });

    return { ...case_, review: reviewResult };
  },

  // Stage 2: 結果のMap（レビュー結果から要約を作成）
  (result) => {
    if (!result || !result.review) return null;
    return {
      caseId: result.caseId,
      jsonFile: result.jsonFile,
      textFile: result.textFile,
      review: result.review,
      summary: {
        result: result.review.reviewResult,
        hasIssues: result.review.reviewResult !== 'PASS',
        issueCount: [
          ...(result.review.checkResults?.completeness?.issues || []),
          ...(result.review.checkResults?.accuracy?.issues || []),
          ...(result.review.checkResults?.consistency?.issues || []),
        ].length,
      },
    };
  }
);

const validReviews = reviews.filter(Boolean);
const passCount = validReviews.filter((r) => r.summary.result === 'PASS').length;
const warnCount = validReviews.filter((r) => r.summary.result === 'WARN').length;
const failCount = validReviews.filter((r) => r.summary.result === 'FAIL').length;

log(`レビュー結果: PASS=${passCount} WARN=${warnCount} FAIL=${failCount}`);


// ==============================================================
// アドバイス（業種/カテゴリが不明な案件のみ）
// ==============================================================

phase('アドバイス');

// FAIL案件はアドバイス前に抽出を再試行
const failCases = validReviews.filter((r) => r.summary.result === 'FAIL');
if (failCases.length > 0) {
  log(`${failCases.length} 件のFAIL案件に対してアドバイス前に再抽出を推奨します`);

  // アドバイス対象：FAIL以外で業種/職種が不明な案件
  const adviseTargets = validReviews
    .filter((r) => r.summary.result !== 'FAIL');

  log(`${adviseTargets.length} 件にアドバイスを実行`);
}

// アドバイス実行
const adviceResults = await parallel(
  validReviews
    .filter((r) => r.summary.result !== 'FAIL')
    .map((r) => () =>
      agent(`
以下の案件の業種と職種カテゴリを分析し、提案してください。

【案件ID】${r.caseId}
【レビュー結果】${r.summary.result}

元文書と抽出JSONを分析し、以下の情報を提供してください：
1. 最適な業種（複数候補を確信度順に）
2. 最適な職種カテゴリ（複数候補を確信度順に）
3. 各提案の根拠（元文書の該当箇所を引用）
4. 不明な属性があればその理由

抽出JSON: ${r.jsonFile}
元テキスト: ${r.textFile}
`, {
        label: `アドバイス: ${r.caseId}`,
        phase: 'アドバイス',
        schema: ADVICE_SCHEMA,
      })
    )
);

const validAdvice = adviceResults.filter(Boolean);
log(`${validAdvice.length} 件のアドバイス完了`);


// ==============================================================
// 集計・出力
// ==============================================================

phase('集計・出力');

// 集計結果を構築
const summary = {
  totalCases: cases.length,
  reviewed: validReviews.length,
  passed: passCount,
  warned: warnCount,
  failed: failCount,
  advised: validAdvice.length,
};

log('=== レビューサマリー ===');
log(`総案件数: ${summary.totalCases}`);
log(`レビュー完了: ${summary.reviewed}`);
log(`PASS: ${summary.passed}`);
log(`WARN: ${summary.warned}`);
log(`FAIL: ${summary.failed}`);
log(`アドバイス完了: ${summary.advised}`);

// 結果を返す
return {
  summary,
  reviews: validReviews.map((r) => ({
    caseId: r.caseId,
    reviewResult: r.summary.result,
    issues: r.summary.issueCount,
    missingFields: r.review.checkResults?.completeness?.missingFields || [],
    actions: r.review.recommendedActions || [],
  })),
  advice: validAdvice.map((a) => ({
    caseId: a.caseId,
    industrySuggestion: a.industrySuggestions?.[0]?.primary || '不明',
    categorySuggestion: a.categorySuggestions?.[0]?.primary || '不明',
  })),
  statistics: {
    passRate: summary.totalCases > 0 ? Math.round((summary.passed / summary.totalCases) * 100) : 0,
    extractionHealth: summary.totalCases > 0
      ? Math.round(((summary.passed + summary.warned) / summary.totalCases) * 100)
      : 0,
    needsAttention: summary.failed,
  },
  exportCommand: `/export --format both`,
};
