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

try:
    from anthropic import Anthropic
    HAS_ANTHROPIC = True
except ImportError:
    HAS_ANTHROPIC = False


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_prompt(prompt_path: str) -> str:
    full_path = PROJECT_ROOT / prompt_path
    if not full_path.exists():
        return ""
    with open(full_path, 'r', encoding='utf-8') as f:
        return f.read()


def review_with_claude(extracted_json: dict, original_text: str, api_key: Optional[str] = None,
                       model: str = "claude-sonnet-4-6") -> tuple[dict, str]:
    """Claude APIで抽出結果をレビュー"""
    if not HAS_ANTHROPIC:
        return None, "[ERROR] anthropic パッケージがインストールされていません。"  # type: ignore[return-value]

    base_prompt = load_prompt('prompts/review_prompt.md')

    system_prompt = f"""あなたはデータ品質保証スペシャリストです。以下の指示に従って抽出結果をレビューしてください。

{base_prompt}

出力はJSON形式で、他の文章は含めないでください。"""

    user_message = f"""## 元ドキュメント
{original_text}

## 抽出JSON
{json.dumps(extracted_json, ensure_ascii=False, indent=2)}

上記の元ドキュメントと抽出JSONを比較し、JSON形式でレビュー結果を出力してください。"""

    client = Anthropic(api_key=api_key)

    try:
        response = client.messages.create(
            model=model,
            max_tokens=4096,
            temperature=0.2,
            system=system_prompt,
            messages=[{"role": "user", "content": user_message}],
            stream=True
        )

        content = ""
        for chunk in response:
            if hasattr(chunk, 'delta') and hasattr(chunk.delta, 'text') and chunk.delta.text:
                content += chunk.delta.text
        if not content:
            return {"caseId": extracted_json.get('caseId', 'unknown'),
                    "reviewResult": "ERROR",
                    "error": "レスポンスにテキストブロックが見つかりません"}, ""

        # JSONブロック抽出
        if '```json' in content:
            json_str = content.split('```json')[1].split('```')[0].strip()
        elif '```' in content:
            json_str = content.split('```')[1].split('```')[0].strip()
        else:
            json_str = content.strip()

        result = json.loads(json_str)
        return result, content

    except json.JSONDecodeError as e:
        return {
            "caseId": extracted_json.get('caseId', 'unknown'),
            "reviewResult": "ERROR",
            "error": f"JSONパース失敗: {e}",
            "rawResponse": content
        }, content
    except Exception as e:
        return {
            "caseId": extracted_json.get('caseId', 'unknown'),
            "reviewResult": "ERROR",
            "error": f"API呼び出し失敗: {e}"
        }, str(e)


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
    parser.add_argument('--api-key', help='Anthropic APIキー')
    parser.add_argument('--model', default='claude-sonnet-4-6', help='使用モデル')
    args = parser.parse_args()

    api_key = args.api_key or os.environ.get('ANTHROPIC_API_KEY')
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
