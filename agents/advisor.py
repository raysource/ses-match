#!/usr/bin/env python3
"""
カテゴリ・業種アドバイザーエージェント
業種/職種が不明な案件にAIが提案を行う

使い方:
  python agents/advisor.py --input output/json/sample.json --text output/text/sample.txt
  python agents/advisor.py --input-dir output/json/ --text-dir output/text/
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


def advise_with_claude(extracted_json: dict, original_text: str, api_key: Optional[str] = None,
                       model: Optional[str] = None) -> tuple[dict, str]:
    """LLM APIで業種・職種を提案（DeepSeek / Claude 両対応）"""
    if not HAS_LLM:
        return None, "[ERROR] LLMクライアントが利用できません。\npip install anthropic または pip install openai"  # type: ignore[return-value]

    if model is None:
        model = get_default_model()

    base_prompt = load_prompt('prompts/advise_prompt.md')

    system_prompt = f"""あなたは日本の人材業界に精通したキャリアアドバイザーです。以下の指示に従って分析してください。

{base_prompt}

出力はJSON形式で、他の文章は含めないでください。"""

    # 現在の業種/職種が不明な場合のみアドバイスを求める
    industry_status = "不明"
    category_status = "不明"
    if extracted_json.get('industry', {}).get('source') == 'document':
        industry_status = f"文書記載: {extracted_json['industry']['primary']}"
    if extracted_json.get('category', {}).get('source') == 'document':
        category_status = f"文書記載: {extracted_json['category']['primary']}"

    user_message = f"""以下の案件情報を分析し、業種と職種カテゴリを提案してください。

## 案件情報
案件ID: {extracted_json.get('caseId', 'unknown')}
タイトル: {extracted_json.get('title', '不明')}
企業名: {extracted_json.get('companyName', '不明')}
現在の業種: {industry_status}
現在の職種: {category_status}
業務内容: {extracted_json.get('jobDescription', '記載なし')}

## 元文書
{original_text}

## 指示
- 業種が「不明」または advisor 提案が必要な場合は、文書内容から最適な業種を提案
- 職種カテゴリも同様に提案
- 提案できない場合は「判断不可」とし理由を記載
- JSON形式で出力してください。"""

    content, error = call_llm(
        system_prompt=system_prompt,
        user_message=user_message,
        model=model,
        api_key=api_key,
        max_tokens=4096,
        temperature=0.3,
    )

    if error:
        return {"caseId": extracted_json.get('caseId', 'unknown'),
                "error": error}, ""

    result = extract_json_from_response(content)
    if result is None:
        return {
            "caseId": extracted_json.get('caseId', 'unknown'),
            "error": "JSONパース失敗",
            "rawResponse": content
        }, content

    return result, content


def advise_case(input_json_path: str, text_path: str, output_path: Optional[str] = None,
                api_key: Optional[str] = None, model: str = "claude-sonnet-4-6") -> dict:
    """単一案件のアドバイス"""
    with open(input_json_path, 'r', encoding='utf-8') as f:
        extracted = json.load(f)
    with open(text_path, 'r', encoding='utf-8') as f:
        original_text = f.read()

    start_time = time.time()
    result, raw = advise_with_claude(extracted, original_text, api_key=api_key, model=model)
    result['processingTimeMs'] = int((time.time() - start_time) * 1000)

    if output_path:
        os.makedirs(os.path.dirname(output_path) or '.', exist_ok=True)
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        print(f"[OK] アドバイス保存: {output_path}", file=sys.stderr)

    return result


def advise_batch(input_dir: str, text_dir: str, output_dir: str,
                 api_key: Optional[str] = None, model: str = "claude-sonnet-4-6"):
    """一括アドバイス"""
    in_path = PROJECT_ROOT / input_dir
    txt_path = PROJECT_ROOT / text_dir
    out_path = PROJECT_ROOT / output_dir
    os.makedirs(out_path, exist_ok=True)

    json_files = sorted(in_path.glob('*.json'))
    for jf in json_files:
        stem = jf.stem
        # マルチケース対応: 元テキストのファイル名から _NN サフィックスを除去
        import re
        base_stem = re.sub(r'_\d{2}$', '', stem)
        original = txt_path / f"{base_stem}.txt"
        if not original.exists():
            original = txt_path / f"{stem}.txt"
        if not original.exists():
            continue

        out_file = out_path / f"{stem}_advice.json"
        if out_file.exists():
            continue

        print(f"\n--- アドバイス: {stem} ---", file=sys.stderr)
        advise_case(str(jf), str(original), output_path=str(out_file),
                   api_key=api_key, model=model)


def main():
    parser = argparse.ArgumentParser(description='カテゴリ・業種アドバイザーエージェント')
    parser.add_argument('--input', '-i', help='抽出JSONファイル')
    parser.add_argument('--text', '-t', help='元テキストファイル')
    parser.add_argument('--output', '-o', help='出力アドバイスファイル')
    parser.add_argument('--input-dir', help='抽出JSONディレクトリ（一括）')
    parser.add_argument('--text-dir', help='元テキストディレクトリ（一括）')
    parser.add_argument('--output-dir', default='output/advice', help='出力ディレクトリ')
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
        advise_batch(args.input_dir, args.text_dir or 'output/text',
                    args.output_dir, api_key=api_key, model=args.model)
    elif args.input and args.text:
        advise_case(args.input, args.text, output_path=args.output,
                   api_key=api_key, model=args.model)
    else:
        parser.print_help()


if __name__ == '__main__':
    main()
