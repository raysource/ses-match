#!/usr/bin/env python3
"""
案件抽出レビューエージェント
Claude APIを使用して抽出結果の品質を検証する

使い方:
  python agents/reviewer.py --input output/json/sample.json --original output/text/sample.txt
  python agents/reviewer.py --input-dir output/json/ --original-dir output/text/
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from llm_client import call_llm, extract_json_from_response, HAS_LLM, get_default_model


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_prompt(prompt_path: str) -> str:
    full_path = PROJECT_ROOT / prompt_path
    if not full_path.exists():
        return ""
    with open(full_path, 'r', encoding='utf-8') as f:
        return f.read()


def review_with_claude(extracted_json: dict, original_text: str, api_key: Optional[str] = None,
                       model: Optional[str] = None) -> tuple[dict, str]:
    """LLM APIで抽出結果をレビュー（DeepSeek / Claude 両対応）"""
    if not HAS_LLM:
        return None, "[ERROR] LLMクライアントが利用できません。\npip install anthropic または pip install openai"  # type: ignore[return-value]

    if model is None:
        model = get_default_model()

    base_prompt = load_prompt('prompts/review_prompt.md')

    system_prompt = f"""あなたはデータ品質保証スペシャリストです。以下の指示に従って抽出結果をレビューしてください。

{base_prompt}

出力はJSON形式で、他の文章は含めないでください。"""

    user_message = f"""## 元ドキュメント
{original_text}

## 抽出JSON
{json.dumps(extracted_json, ensure_ascii=False, indent=2)}

上記の元ドキュメントと抽出JSONを比較し、JSON形式でレビュー結果を出力してください。"""

    content, error = call_llm(
        system_prompt=system_prompt,
        user_message=user_message,
        model=model,
        api_key=api_key,
        max_tokens=4096,
        temperature=0.2,
    )

    if error:
        return {"caseId": extracted_json.get('caseId', 'unknown'),
                "reviewResult": "ERROR",
                "error": error}, ""

    # JSONブロック抽出
    result = extract_json_from_response(content)
    if result is None:
        return {
            "caseId": extracted_json.get('caseId', 'unknown'),
            "reviewResult": "ERROR",
            "error": f"JSONパース失敗",
            "rawResponse": content
        }, content

    return result, content


def review_case(input_json_path: str, original_text_path: str, output_path: Optional[str] = None,
                api_key: Optional[str] = None, model: str = "claude-sonnet-4-6") -> dict:
    """単一案件のレビュー"""
    # JSON読み込み
    with open(input_json_path, 'r', encoding='utf-8') as f:
        extracted = json.load(f)

    # 元テキスト読み込み
    with open(original_text_path, 'r', encoding='utf-8') as f:
        original_text = f.read()

    start_time = time.time()

    print(f"[INFO] レビュー開始: {extracted.get('caseId', 'unknown')}", file=sys.stderr)
    review_result, raw = review_with_claude(extracted, original_text, api_key=api_key, model=model)

    # メタデータ追加
    review_result['reviewedAt'] = time.strftime('%Y-%m-%dT%H:%M:%S')
    review_result['processingTimeMs'] = int((time.time() - start_time) * 1000)

    if output_path:
        os.makedirs(os.path.dirname(output_path) or '.', exist_ok=True)
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(review_result, f, ensure_ascii=False, indent=2)
        print(f"[OK] レビュー保存: {output_path}", file=sys.stderr)

    return review_result


def review_batch(input_dir: str, original_dir: str, output_dir: str,
                 api_key: Optional[str] = None, model: str = "claude-sonnet-4-6"):
    """複数案件の一括レビュー"""
    input_path = PROJECT_ROOT / input_dir
    orig_path = PROJECT_ROOT / original_dir
    out_path = PROJECT_ROOT / output_dir
    os.makedirs(out_path, exist_ok=True)

    json_files = sorted(input_path.glob('*.json'))

    if not json_files:
        print(f"[ERROR] レビュー対象のJSONが見つかりません: {input_path}", file=sys.stderr)
        return

    results = []
    for jf in json_files:
        # マルチケース対応: 元テキストのファイル名から _NN サフィックスを除去
        stem = jf.stem
        import re
        base_stem = re.sub(r'_\d{2}$', '', stem)
        orig_txt = orig_path / f"{base_stem}.txt"
        if not orig_txt.exists():
            orig_txt = orig_path / f"{stem}.txt"
        if not orig_txt.exists():
            print(f"[SKIP] 元テキストが見つかりません: {orig_txt}", file=sys.stderr)
            continue

        out_file = out_path / f"{stem}_review.json"
        if out_file.exists():
            print(f"[SKIP] 既にレビュー済み: {out_file}", file=sys.stderr)
            with open(out_file, 'r', encoding='utf-8') as f:
                results.append(json.load(f))
            continue

        print(f"\n--- レビュー: {stem} ---", file=sys.stderr)
        result = review_case(
            str(jf), str(orig_txt),
            output_path=str(out_file),
            api_key=api_key, model=model
        )
        results.append(result)

    # サマリー表示
    print(f"\n{'='*60}", file=sys.stderr)
    print(f"[SUMMARY] レビュー完了: {len(results)}/{len(json_files)} 件", file=sys.stderr)
    for r in results:
        verdict = r.get('reviewResult', 'ERROR')
        case_id = r.get('caseId', 'unknown')
        print(f"  {case_id}: {verdict}", file=sys.stderr)

    return results


def main():
    parser = argparse.ArgumentParser(description='案件抽出レビューエージェント')
    parser.add_argument('--input', '-i', help='抽出JSONファイル')
    parser.add_argument('--original', help='元テキストファイル')
    parser.add_argument('--output', '-o', help='出力レビューファイル')
    parser.add_argument('--input-dir', help='抽出JSONディレクトリ（一括）')
    parser.add_argument('--original-dir', help='元テキストディレクトリ（一括）')
    parser.add_argument('--output-dir', default='output/review', help='レビュー出力ディレクトリ')
    default_model = get_default_model()
    parser.add_argument('--api-key', help='APIキー（環境変数 ANTHROPIC_API_KEY / OPENAI_API_KEY も可）')
    parser.add_argument('--model', default=default_model,
                       help=f'使用モデル（デフォルト: {default_model}）')
    args = parser.parse_args()

    api_key = args.api_key or os.environ.get('ANTHROPIC_API_KEY') or os.environ.get('OPENAI_API_KEY') or os.environ.get('DEEPSEEK_API_KEY')
    if not api_key:
        print("[ERROR] APIキーが必要です", file=sys.stderr)
        sys.exit(1)

    if args.input_dir:
        review_batch(args.input_dir, args.original_dir or 'output/text',
                    args.output_dir, api_key=api_key, model=args.model)
    elif args.input and args.original:
        review_case(args.input, args.original, output_path=args.output,
                   api_key=api_key, model=args.model)
    else:
        parser.print_help()


if __name__ == '__main__':
    main()
