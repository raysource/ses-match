#!/usr/bin/env python3
"""
案件情報抽出エージェント
Claude APIを使用して案件ドキュメントから構造化データを抽出する

使い方:
  python agents/extractor.py --input output/text/sample.txt --output output/json/sample.json
  python agents/extractor.py --input-dir output/text/ --output-dir output/json/
"""

import argparse
import json
import os
import sys
import time
import glob
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

# プロジェクトルートをパスに追加
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from anthropic import Anthropic
    HAS_ANTHROPIC = True
except ImportError:
    HAS_ANTHROPIC = False

try:
    from jsonschema import validate, ValidationError  # type: ignore[import-untyped]
    HAS_JSONSCHEMA = True
except ImportError:
    HAS_JSONSCHEMA = False


# プロジェクトルート
PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_prompt(prompt_path: str) -> str:
    """プロンプトテンプレートを読み込む"""
    full_path = PROJECT_ROOT / prompt_path
    if not full_path.exists():
        print(f"[WARN] プロンプトファイルが見つかりません: {full_path}", file=sys.stderr)
        return ""
    with open(full_path, 'r', encoding='utf-8') as f:
        return f.read()


def load_schema(schema_path: str) -> dict:
    """JSONスキーマを読み込む"""
    full_path = PROJECT_ROOT / schema_path
    with open(full_path, 'r', encoding='utf-8') as f:
        return json.load(f)


def load_case_schema() -> dict:
    """案件スキーマを読み込む"""
    return load_schema('schemas/case_schema.json')


def extract_with_claude(text: str, api_key: Optional[str] = None, model: str = "claude-sonnet-4-6") -> tuple[Optional[dict], str]:
    """Claude APIで案件情報を抽出する"""
    if not HAS_ANTHROPIC:
        return None, "[ERROR] anthropic パッケージがインストールされていません。\npip install anthropic"

    base_prompt = load_prompt('prompts/extract_prompt.md')
    schema = load_case_schema()

    # Claudeへのプロンプトを構築
    system_prompt = f"""あなたは案件情報抽出スペシャリストです。以下の指示に従って、案件文書から構造化データを抽出してください。

{base_prompt}

【出力スキーマ】
出力は以下のJSONスキーマに従ってください。必ず有効なJSONのみを出力し、他の文章は含めないでください。"""

    user_message = f"""以下の案件文書から情報を抽出し、JSON形式で出力してください。

--- 案件文書 ---
{text}
--- 文書ここまで ---

スキーマに従ったJSONのみを出力してください。"""

    client = Anthropic(api_key=api_key)

    try:
        response = client.messages.create(
            model=model,
            max_tokens=32768,
            temperature=0.1,
            system=system_prompt,
            messages=[{"role": "user", "content": user_message}],
            stream=True
        )

        content = ""
        for chunk in response:
            if hasattr(chunk, 'delta') and hasattr(chunk.delta, 'text') and chunk.delta.text:
                content += chunk.delta.text

        if not content:
            return None, "[ERROR] レスポンスにテキストが見つかりません"

        # JSONブロックを抽出（```json ... ``` で囲まれている場合）
        if '```json' in content:
            json_str = content.split('```json')[1].split('```')[0].strip()
        elif '```' in content:
            json_str = content.split('```')[1].split('```')[0].strip()
        else:
            json_str = content.strip()

        result = json.loads(json_str)
        return result, content

    except json.JSONDecodeError as e:
        return None, f"[ERROR] JSONパース失敗: {e}\n\n生レスポンス:\n{content}"
    except Exception as e:
        return None, f"[ERROR] API呼び出し失敗: {e}"


def validate_against_schema(data: dict) -> list[str]:
    """抽出結果をスキーマに対して検証"""
    if not HAS_JSONSCHEMA:
        return ["[WARN] jsonschemaが未インストールのためスキーマ検証をスキップします"]

    schema = load_case_schema()
    errors = []

    try:
        validate(instance=data, schema=schema)
    except ValidationError as e:
        errors.append(f"スキーマ検証エラー: {e.message}")

    # 必須フィールドの存在チェック
    for field in schema.get('required', []):
        if field not in data or data[field] is None:
            errors.append(f"必須フィールド欠落: {field}")

    return errors


def generate_case_id(base_id: Optional[str] = None) -> str:
    """案件IDを生成 (YYYYMMDD-XXX) - プロセス内で一意の連番"""
    global _case_id_counter
    _case_id_counter += 1
    today = datetime.now().strftime('%Y%m%d')
    if base_id:
        return f"{today}-{base_id}"
    return f"{today}-{_case_id_counter:03d}"


_case_id_counter = 0


def extract_case(file_path: str, output_path: Optional[str] = None, api_key: Optional[str] = None,
                 model: str = "claude-sonnet-4-6") -> dict:
    """案件抽出のメイン処理（マルチケース対応）"""
    # テキスト読み込み
    with open(file_path, 'r', encoding='utf-8') as f:
        text = f.read()

    start_time = time.time()

    print(f"[INFO] Claude APIで抽出開始... ({model})", file=sys.stderr)
    result, raw_response = extract_with_claude(text, api_key=api_key, model=model)

    processing_time = int((time.time() - start_time) * 1000)

    if result is None:
        print(f"[ERROR] 抽出失敗", file=sys.stderr)
        print(raw_response, file=sys.stderr)
        return {"error": raw_response}

    # マルチケース対応: result に "cases" キーがあれば複数案件として処理
    cases_list = result.get('cases') if isinstance(result, dict) and isinstance(result.get('cases'), list) else [result]

    # 各ケースに caseId, processingMetadata を付与して保存
    saved_cases = []
    base_output_path = output_path

    for idx, case in enumerate(cases_list):
        case['caseId'] = generate_case_id()
        case['processingMetadata'] = {
            'extractedAt': datetime.now().isoformat(),
            'modelUsed': model,
            'originalFileType': os.path.splitext(file_path)[1],
            'originalFileName': os.path.basename(file_path),
            'ocrRequired': False,
            'processingTimeMs': processing_time,
            'caseIndex': idx if len(cases_list) > 1 else None,
            'totalCases': len(cases_list) if len(cases_list) > 1 else None,
        }

        # スキーマ検証
        validation_errors = validate_against_schema(case)
        if validation_errors:
            print(f"[WARN] スキーマ検証で {len(validation_errors)} 件の警告:", file=sys.stderr)
            for err in validation_errors:
                print(f"  - {err}", file=sys.stderr)

        # 出力
        if base_output_path:
            if len(cases_list) > 1:
                # マルチケース: ファイル名に連番を付加
                p = Path(base_output_path)
                case_output = str(p.parent / f"{p.stem}_{idx+1:02d}{p.suffix}")
            else:
                case_output = base_output_path

            os.makedirs(os.path.dirname(case_output) or '.', exist_ok=True)
            with open(case_output, 'w', encoding='utf-8') as f:
                json.dump(case, f, ensure_ascii=False, indent=2)
            print(f"[OK] JSON保存: {case_output}", file=sys.stderr)

        saved_cases.append(case)

    if len(cases_list) > 1:
        print(f"[INFO] マルチケース: {len(cases_list)} 件の案件を抽出しました", file=sys.stderr)

    return saved_cases[0] if len(saved_cases) == 1 else {"cases": saved_cases}


def extract_batch(input_dir: str, output_dir: str, api_key: Optional[str] = None,
                  model: str = "claude-sonnet-4-6"):
    """複数ファイルの一括抽出"""
    input_path = PROJECT_ROOT / input_dir
    output_path = PROJECT_ROOT / output_dir

    if not input_path.exists():
        print(f"[ERROR] 入力ディレクトリが存在しません: {input_path}", file=sys.stderr)
        return

    os.makedirs(output_path, exist_ok=True)

    # テキストファイルを検索
    files = sorted(input_path.glob('*.txt'))
    if not files:
        files = sorted(input_path.glob('*.*'))

    if not files:
        print(f"[ERROR] 処理対象ファイルが見つかりません: {input_path}", file=sys.stderr)
        return

    results = []
    for file_path in files:
        case_id = file_path.stem
        out_file = output_path / f"{case_id}.json"

        print(f"\n{'='*60}", file=sys.stderr)
        print(f"[INFO] 処理中: {file_path.name}", file=sys.stderr)

        if out_file.exists():
            print(f"[SKIP] 既に出力済み: {out_file}", file=sys.stderr)
            with open(out_file, 'r', encoding='utf-8') as f:
                results.append(json.load(f))
            continue

        result = extract_case(
            str(file_path),
            output_path=str(out_file),
            api_key=api_key,
            model=model
        )

        if 'error' not in result:
            if 'cases' in result:
                results.extend(result['cases'])
            else:
                results.append(result)

    print(f"\n{'='*60}", file=sys.stderr)
    print(f"[SUMMARY] 処理完了: {len(results)}/{len(files)} ファイル", file=sys.stderr)

    return results


def main():
    parser = argparse.ArgumentParser(description='案件情報抽出エージェント')
    parser.add_argument('--input', '-i', help='入力テキストファイル')
    parser.add_argument('--input-dir', help='入力テキストディレクトリ（一括処理）')
    parser.add_argument('--output', '-o', help='出力JSONファイル')
    parser.add_argument('--output-dir', help='出力JSONディレクトリ（一括処理）')
    parser.add_argument('--api-key', help='Anthropic APIキー（環境変数 ANTHROPIC_API_KEY も可）')
    parser.add_argument('--model', default='claude-sonnet-4-6',
                       help='使用モデル（デフォルト: claude-sonnet-4-6）')
    args = parser.parse_args()

    api_key = args.api_key or os.environ.get('ANTHROPIC_API_KEY')
    if not api_key:
        print("[ERROR] Anthropic APIキーが必要です。--api-key または環境変数 ANTHROPIC_API_KEY を設定してください。", file=sys.stderr)
        sys.exit(1)

    if args.input_dir:
        extract_batch(args.input_dir, args.output_dir or 'output/json',
                     api_key=api_key, model=args.model)
    elif args.input:
        extract_case(args.input, output_path=args.output,
                    api_key=api_key, model=args.model)
    else:
        parser.print_help()


if __name__ == '__main__':
    main()
