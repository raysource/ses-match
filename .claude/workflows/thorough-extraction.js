// ==============================================================
// 高精度案件抽出ワークフロー
// thorough-extraction.js
//
// 複数エージェントが協調して案件を高精度に抽出
// - 3つの異なる視点で同時抽出し、最良結果を合成
// - 結果を adversarially verify
// - PASSしない場合はループして改善
// ==============================================================

export const meta = {
  name: 'thorough-extraction',
  description: '複数エージェントによる高精度案件抽出（3視点抽出→検証→ループ改善）',
  phases: [
    { title: 'テキスト準備', detail: 'OCR/テキスト抽出' },
    { title: '並列抽出', detail: '3視点で同時抽出' },
    { title: '結果合成', detail: '最良結果を選定' },
    { title: '検証', detail: '品質検証とループ改善' },
    { title: '出力', detail: 'JSON/Excel出力' },
  ],
};

const CASE_SCHEMA = {
  type: 'object',
  properties: {
    caseId: { type: 'string' },
    title: { type: 'string' },
    companyName: { type: 'string' },
    industry: {
      type: 'object',
      properties: {
        primary: { type: 'string' },
        subcategory: { type: 'string' },
        confidence: { type: 'number' },
        source: { type: 'string', enum: ['document', 'advisor', 'unknown'] },
      },
      required: ['primary', 'confidence', 'source'],
    },
    category: {
      type: 'object',
      properties: {
        primary: { type: 'string' },
        subcategory: { type: 'string' },
        confidence: { type: 'number' },
        source: { type: 'string', enum: ['document', 'advisor', 'unknown'] },
      },
      required: ['primary', 'confidence', 'source'],
    },
    location: { type: 'object' },
    salary: { type: 'object' },
    workingHours: { type: 'object' },
    contractPeriod: { type: 'object' },
    requiredSkills: { type: 'array' },
    preferredSkills: { type: 'array' },
    headcount: { type: 'object' },
    jobDescription: { type: 'string' },
    qualifications: { type: 'object' },
    benefits: { type: 'object' },
    selectionProcess: { type: 'array' },
    startDate: { type: 'string' },
    remoteWork: { type: 'object' },
    notes: { type: 'string' },
    confidence: { type: 'number', minimum: 0, maximum: 1 },
    rawTextSnippets: { type: 'object' },
    processingMetadata: { type: 'object' },
  },
  required: ['caseId', 'title', 'companyName', 'industry', 'category', 'location', 'jobDescription', 'confidence'],
};

const VERIFY_SCHEMA = {
  type: 'object',
  properties: {
    isAccurate: { type: 'boolean' },
    completenessScore: { type: 'number', minimum: 0, maximum: 1 },
    issues: { type: 'array', items: { type: 'string' } },
    missingFields: { type: 'array', items: { type: 'string' } },
    shouldReExtract: { type: 'boolean' },
    feedback: { type: 'string' },
  },
  required: ['isAccurate', 'completenessScore', 'issues', 'shouldReExtract', 'feedback'],
};


// ==============================================================
// メイン処理
// ==============================================================

phase('テキスト準備');

// args からファイル情報を取得
const inputFile = args?.inputFile || args?.[0];
if (!inputFile) {
  log('エラー: inputFile が指定されていません。使用例: --args \'{"inputFile": "input/sample.pdf"}\'');
  return { error: 'inputFile required' };
}

log(`処理対象: ${inputFile}`);

// テキスト抽出（OCR含む）
const textResult = await agent(`
次の案件ファイルからテキストを抽出してください。

ファイル: ${inputFile}

1. ファイル形式を判別
2. 必要に応じてOCRを実行（日本語OCR）
3. 抽出したテキストをそのまま返す

注意: ファイルがPDF/画像の場合は OCR を適用すること。
ファイルが存在しない、または読み取れない場合はエラーを報告すること。
`, {
  label: `テキスト抽出: ${inputFile}`,
  phase: 'テキスト準備',
});

if (!textResult || textResult.startsWith('[ERROR]')) {
  log(`テキスト抽出失敗: ${textResult}`);
  return { error: 'テキスト抽出失敗', detail: textResult };
}

const originalText = textResult;
log(`テキスト抽出完了: ${originalText.length} 文字`);


// ==============================================================
// 3視点での並列抽出
// ==============================================================

phase('並列抽出');

log('3つの異なる視点で並列抽出を開始');

const extractionPrompts = [
  {
    label: '抽出: 網羅性重視',
    prompt: `あなたは徹底的に網羅するデータ抽出スペシャリストです。
以下の案件文書から、JSONスキーマに従って情報を抽出してください。

【最重要ルール】
- 文中に登場する全ての情報を漏らさず抽出すること
- 数値・日付・固有名詞は原文ママ
- 不明な項目は null にする（推測しない）
- 各値の根拠となった原文を rawTextSnippets に必ず記録すること

【案件文書】
${originalText}

出力はJSONのみ。`,
  },
  {
    label: '抽出: 正確性重視',
    prompt: `あなたは正確性を最優先するデータ検証スペシャリストです。
以下の案件文書から、JSONスキーマに従って情報を抽出してください。

【最重要ルール】
- 数字の桁・単位を厳密にチェックすること（万円/千円/円の区別）
- 会社名・技術名の表記揺れを吸収して正規化すること
- 確信度（confidence）は根拠の確かさに基づいて厳しめに付与すること
- 「〜かもしれない」「〜と思われる」は抽出しない
- 給与の min/max が逆転していないか確認すること

【案件文書】
${originalText}

出力はJSONのみ。`,
  },
  {
    label: '抽出: 構造化重視',
    prompt: `あなたは業務知識に精通したITリクルーターです。
以下の案件文書から、JSONスキーマに従って情報を抽出してください。

【最重要ルール】
- 業種・職種は文脈から判断可能な場合のみ primary を設定し、source を 'document' とすること
- スキルは mandatory/optional を正しく区別すること
- 勤務地・給与・契約期間は構造化して抽出すること
- リモート可否・言語要件など見落としがちな条件もチェックすること
- 顧客業界や案件の背景情報も notes に残すこと

【案件文書】
${originalText}

出力はJSONのみ。`,
  },
];

const extractionResults = await parallel(
  extractionPrompts.map((ep) => () =>
    agent(ep.prompt, {
      label: ep.label,
      phase: '並列抽出',
      schema: CASE_SCHEMA,
    })
  )
);

const validResults = extractionResults.filter(Boolean);
log(`${validResults.length}/${extractionPrompts.length} の抽出が成功`);

if (validResults.length === 0) {
  return { error: '全ての抽出が失敗しました' };
}


// ==============================================================
// 結果合成
// ==============================================================

phase('結果合成');

// 合成エージェント: 3つの結果から最良を選定
const synthesisResult = await agent(`
あなたは3人のエキスパートが別々に抽出した案件データを統合するスペシャリストです。

以下の3つの抽出結果を分析し、最も信頼性の高い1つを選んでください。
選定基準：
1. 全ての必須フィールドが埋まっていること
2. 矛盾した値がないこと
3. 元文書の内容を最もよく反映していること
4. rawTextSnippets が正確であること

また、他2つの結果から「このフィールドの値はこちらの方が正確」という情報があれば、
最良結果にマージしてください。

【抽出結果1】
${JSON.stringify(validResults[0], null, 2)}

${validResults.length > 1 ? `【抽出結果2】
${JSON.stringify(validResults[1], null, 2)}` : ''}

${validResults.length > 2 ? `【抽出結果3】
${JSON.stringify(validResults[2], null, 2)}` : ''}

出力は改善後の JSON のみ。
元のスキーマを維持すること。
`, {
  label: '結果合成・最良選定',
  phase: '結果合成',
  schema: CASE_SCHEMA,
});

if (!synthesisResult) {
  log('合成失敗、最初の有効結果を使用');
  var mergedResult = validResults[0];
} else {
  var mergedResult = synthesisResult;
}

log(`合成完了: caseId=${mergedResult.caseId}, title=${mergedResult.title}`);


// ==============================================================
// 検証とループ改善
// ==============================================================

phase('検証');

let currentResult = mergedResult;
let iteration = 0;
const MAX_ITERATIONS = 3;

while (iteration < MAX_ITERATIONS) {
  iteration++;

  // 3つの検証器が並列でチェック
  const verifications = await parallel([
    () => agent(`
【役割】あなたは案件データの網羅性チェッカーです。

以下の抽出結果と元文書を比較し、網羅性を検証してください。

【元文書】
${originalText}

【抽出結果】
${JSON.stringify(currentResult, null, 2)}

チェック項目：
1. 案件名は正確に抽出されているか
2. 企業名は正しいか
3. 給与情報は全て抽出されているか
4. スキル要件に抜けがないか
5. 勤務地・勤務時間・契約期間は漏れなく抽出されているか
6. 原文にあって抽出にない情報はないか
`, {
      label: `検証: 網羅性 (#${iteration})`,
      phase: '検証',
      schema: VERIFY_SCHEMA,
    }),

    () => agent(`
【役割】あなたは案件データの正確性チェッカーです。

以下の抽出結果と元文書を比較し、正確性を検証してください。

【元文書】
${originalText}

【抽出結果】
${JSON.stringify(currentResult, null, 2)}

チェック項目：
1. 数字の桁は正しいか（万円/円の間違いがないか）
2. 金額の単位（月額/年収/時給）は正しいか
3. 会社名・技術名の表記に誤りがないか
4. 日付の解釈は正しいか
5. 給与の min/max が逆転していないか
6. 推測で値を補完していないか
`, {
      label: `検証: 正確性 (#${iteration})`,
      phase: '検証',
      schema: VERIFY_SCHEMA,
    }),

    () => agent(`
【役割】あなたは案件データの整合性チェッカーです。

以下の抽出結果と元文書を比較し、整合性を検証してください。

【元文書】
${originalText}

【抽出結果】
${JSON.stringify(currentResult, null, 2)}

チェック項目：
1. 業種と職種の組み合わせに矛盾がないか
2. 勤務地とリモート可否の間に矛盾がないか
3. 必須スキルと業務内容に関連性があるか
4. 給与と勤務時間・契約期間のバランスに矛盾がないか
5. 必須フィールドに欠落がないか
6. rawTextSnippets と実際の抽出値が整合しているか
`, {
      label: `検証: 整合性 (#${iteration})`,
      phase: '検証',
      schema: VERIFY_SCHEMA,
    }),
  ]);

  const validVerifications = verifications.filter(Boolean);
  const shouldReExtract = validVerifications.some((v) => v.shouldReExtract);
  const allAccurate = validVerifications.every((v) => v.isAccurate);
  const avgScore = validVerifications.reduce((s, v) => s + (v.completenessScore || 0), 0) / (validVerifications.length || 1);

  // 結果をログ
  log(`検証 #${iteration}: 正確=${allAccurate}, 再抽出要=${shouldReExtract}, 平均スコア=${avgScore.toFixed(2)}`);

  if (!shouldReExtract && allAccurate && avgScore >= 0.7) {
    log('検証通過！');
    // 改善フィードバックを適用
    const feedbacks = validVerifications.map((v) => v.feedback).filter(Boolean).join('\n');
    if (feedbacks && iteration < MAX_ITERATIONS - 1) {
      currentResult = await agent(`
以下の指摘を反映して、抽出結果を改善してください。

【現在の抽出結果】
${JSON.stringify(currentResult, null, 2)}

【改善フィードバック】
${feedbacks}

【元文書】
${originalText}

指摘を反映した改善後のJSONのみを出力してください。
`, {
        label: `改善適用 (#${iteration})`,
        phase: '検証',
        schema: CASE_SCHEMA,
      }) || currentResult;
    }
    break;
  }

  if (shouldReExtract && iteration < MAX_ITERATIONS) {
    log(`検証失敗、再抽出を試行 (#${iteration + 1})`);

    // フィードバックを収集して再抽出
    const feedbackText = validVerifications
      .map((v) => `- ${v.issues.join(', ')}`)
      .filter(Boolean)
      .join('\n');

    currentResult = await agent(`
前回の抽出に以下の問題がありました。指摘を反映して再抽出してください。

【元文書】
${originalText}

【前回の抽出結果】
${JSON.stringify(currentResult, null, 2)}

【指摘事項】
${feedbackText}

【改善点】
- 指摘された問題を全て修正すること
- 確信度（confidence）は適切に調整すること
- rawTextSnippets は正確な根拠を示すこと
`, {
      label: `再抽出 (#${iteration + 1})`,
      phase: '検証',
      schema: CASE_SCHEMA,
    }) || currentResult;
  }
}

// confidence を検証結果に基づき調整
const finalVerifications = verifications.filter(Boolean);
const finalAvgScore = finalVerifications.reduce((s, v) => s + (v.completenessScore || 0), 0) / (finalVerifications.length || 1);
currentResult.confidence = Math.min(1, Math.round(((currentResult.confidence || 0.5) + finalAvgScore) / 2 * 100) / 100);

// メタデータ
currentResult.processingMetadata = currentResult.processingMetadata || {};
currentResult.processingMetadata.extractedAt = new Date().toISOString();
currentResult.processingMetadata.modelUsed = 'claude-sonnet-4-6';
currentResult.processingMetadata.processingMethod = 'multi-agent-thorough';
currentResult.processingMetadata.iterations = iteration;

log(`最終信頼度: ${currentResult.confidence}, 検証反復回数: ${iteration}`);


// ==============================================================
// 出力
// ==============================================================

phase('出力');

// 結果を返す
return {
  caseId: currentResult.caseId,
  title: currentResult.title,
  companyName: currentResult.companyName,
  confidence: currentResult.confidence,
  data: currentResult,
  verificationSummary: {
    iterations: iteration,
    avgCompletenessScore: finalAvgScore,
    verifications: finalVerifications.map((v) => ({
      isAccurate: v.isAccurate,
      completenessScore: v.completenessScore,
      issues: v.issues,
    })),
  },
};
