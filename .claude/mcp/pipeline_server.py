#!/usr/bin/env python3
"""
MCP Server: 案件抽出パイプライン管理
Claude Code からパイプライン操作をツールとして提供する

起動:
  python3 .claude/mcp/pipeline_server.py

設定 (settings.json):
  "mcpServers": {
    "pipeline-mcp": {
      "command": "python3",
      "args": [".claude/mcp/pipeline_server.py"]
    }
  }
"""

import json
import os
import sys
import subprocess
import glob
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

# MCP プロトコル (stdio ベース)
# リクエスト: {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
# レスポンス: {"jsonrpc": "2.0", "id": 1, "result": {...}}

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))


def log(msg: str):
    """stderr にログ出力 (stdout は MCP プロトコルで使用)"""
    print(f"[MCP] {msg}", file=sys.stderr, flush=True)


# ================================================================
# ツール実装
# ================================================================

def tool_run_pipeline(input_dir: str = "input",
                      skip_review: bool = False,
                      skip_advice: bool = False,
                      skip_export: bool = False,
                      skip_analysis: bool = False,
                      model: str = "claude-sonnet-4-6") -> dict:
    """パイプラインを実行"""
    log(f"Running pipeline: input={input_dir}, model={model}")
    script = PROJECT_ROOT / "scripts" / "run_pipeline.sh"

    env = os.environ.copy()
    if not (env.get("ANTHROPIC_API_KEY") or env.get("OPENAI_API_KEY") or env.get("DEEPSEEK_API_KEY")):
        return {"error": "APIキーが設定されていません (ANTHROPIC_API_KEY / OPENAI_API_KEY / DEEPSEEK_API_KEY)"}

    cmd = ["bash", str(script), input_dir, "--model", model]
    if skip_review:
        cmd.append("--skip-review")
    if skip_advice:
        cmd.append("--skip-advice")
    if skip_export:
        cmd.append("--skip-export")
    if skip_analysis:
        cmd.append("--skip-analysis")

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
        return {
            "success": result.returncode == 0,
            "returncode": result.returncode,
            "stdout": result.stdout[-2000:] if len(result.stdout) > 2000 else result.stdout,
            "stderr": result.stderr[-1000:] if len(result.stderr) > 1000 else result.stderr,
        }
    except subprocess.TimeoutExpired:
        return {"error": "パイプラインがタイムアウトしました (3600秒)"}
    except Exception as e:
        return {"error": str(e)}


def tool_extract_case(input_path: str, output_path: Optional[str] = None,
                      model: str = "claude-sonnet-4-6") -> dict:
    """単一案件を抽出"""
    input_file = Path(input_path)
    if not input_file.exists():
        return {"error": f"ファイルが見つかりません: {input_path}"}

    if not output_path:
        stem = input_file.stem
        output_path = str(PROJECT_ROOT / "output" / "json" / f"{stem}.json")

    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    # テキスト抽出が必要な場合
    text_dir = PROJECT_ROOT / "output" / "text"
    os.makedirs(text_dir, exist_ok=True)
    text_file = text_dir / f"{input_file.stem}.txt"

    if not text_file.exists():
        log(f"Extracting text: {input_file.name}")
        ocr_result = subprocess.run(
            ["python3", str(PROJECT_ROOT / "scripts" / "ocr_helper.py"),
             "-i", str(input_file), "-o", str(text_file), "--ocr"],
            capture_output=True, text=True, timeout=300
        )
        if ocr_result.returncode != 0:
            return {"error": f"テキスト抽出失敗: {ocr_result.stderr}"}

    # Claude API で抽出
    log(f"Extracting case via Claude: {input_file.name}")
    extract_result = subprocess.run(
        ["python3", str(PROJECT_ROOT / "agents" / "extractor.py"),
         "-i", str(text_file), "-o", output_path, "--model", model],
        capture_output=True, text=True, timeout=300
    )

    if extract_result.returncode != 0:
        return {"error": f"抽出失敗: {extract_result.stderr}"}

    with open(output_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    return {
        "success": True,
        "caseId": data.get("caseId", ""),
        "title": data.get("title", ""),
        "companyName": data.get("companyName", ""),
        "confidence": data.get("confidence", 0),
        "outputPath": output_path
    }


def tool_review_case(case_id: Optional[str] = None, json_path: Optional[str] = None,
                     model: str = "claude-sonnet-4-6") -> dict:
    """抽出結果をレビュー"""
    if not json_path and case_id:
        json_path = str(PROJECT_ROOT / "output" / "json" / f"{case_id}.json")

    if not json_path or not Path(json_path).exists():
        return {"error": f"抽出JSONが見つかりません: {json_path or case_id}"}

    case = json.loads(Path(json_path).read_text(encoding='utf-8'))
    text_path = PROJECT_ROOT / "output" / "text" / f"{Path(json_path).stem}.txt"

    if not text_path.exists():
        return {"error": f"元テキストが見つかりません: {text_path}"}

    out_dir = PROJECT_ROOT / "output" / "review"
    os.makedirs(out_dir, exist_ok=True)
    out_path = out_dir / f"{Path(json_path).stem}_review.json"

    result = subprocess.run(
        ["python3", str(PROJECT_ROOT / "agents" / "reviewer.py"),
         "-i", json_path, "--original", str(text_path),
         "-o", str(out_path), "--model", model],
        capture_output=True, text=True, timeout=300
    )

    if result.returncode != 0:
        return {"error": f"レビュー失敗: {result.stderr}"}

    with open(out_path, 'r', encoding='utf-8') as f:
        review = json.load(f)

    return {
        "success": True,
        "caseId": review.get("caseId", ""),
        "reviewResult": review.get("reviewResult", "ERROR"),
        "issues": review.get("issues", []),
        "outputPath": str(out_path)
    }


def tool_advise_case(case_id: Optional[str] = None, json_path: Optional[str] = None,
                     model: str = "claude-sonnet-4-6") -> dict:
    """業種・カテゴリをAI提案"""
    if not json_path and case_id:
        json_path = str(PROJECT_ROOT / "output" / "json" / f"{case_id}.json")

    if not json_path or not Path(json_path).exists():
        return {"error": f"抽出JSONが見つかりません: {json_path or case_id}"}

    text_path = PROJECT_ROOT / "output" / "text" / f"{Path(json_path).stem}.txt"
    if not text_path.exists():
        return {"error": f"元テキストが見つかりません: {text_path}"}

    out_dir = PROJECT_ROOT / "output" / "advice"
    os.makedirs(out_dir, exist_ok=True)
    out_path = out_dir / f"{Path(json_path).stem}_advice.json"

    result = subprocess.run(
        ["python3", str(PROJECT_ROOT / "agents" / "advisor.py"),
         "-i", json_path, "--text", str(text_path),
         "-o", str(out_path), "--model", model],
        capture_output=True, text=True, timeout=300
    )

    if result.returncode != 0:
        return {"error": f"アドバイス失敗: {result.stderr}"}

    with open(out_path, 'r', encoding='utf-8') as f:
        advice = json.load(f)

    return {
        "success": True,
        "caseId": advice.get("caseId", ""),
        "industrySuggestions": advice.get("industrySuggestions", []),
        "categorySuggestions": advice.get("categorySuggestions", []),
        "unclearAttributes": advice.get("unclearAttributes", {}),
        "outputPath": str(out_path)
    }


def tool_export_results(output_path: Optional[str] = None,
                        format: str = "xlsx") -> dict:
    """抽出結果をExcel/JSONにエクスポート"""
    if not output_path:
        output_path = str(PROJECT_ROOT / "output" / "excel" / "cases_summary.xlsx")

    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    cmd = ["python3", str(PROJECT_ROOT / "agents" / "exporter.py"),
           "--json-dir", str(PROJECT_ROOT / "output" / "json"),
           "--review-dir", str(PROJECT_ROOT / "output" / "review"),
           "--advice-dir", str(PROJECT_ROOT / "output" / "advice")]

    if format == "json":
        cmd.append("--no-excel")
    elif format == "both" or format == "xlsx":
        cmd.extend(["--output", output_path])

    if format == "xlsx":
        cmd.append("--no-json")

    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)

    return {
        "success": result.returncode == 0,
        "stdout": result.stdout,
        "stderr": result.stderr,
        "outputPath": output_path
    }


def tool_get_status() -> dict:
    """パイプラインの状態を取得"""
    json_dir = PROJECT_ROOT / "output" / "json"
    review_dir = PROJECT_ROOT / "output" / "review"
    advice_dir = PROJECT_ROOT / "output" / "advice"
    text_dir = PROJECT_ROOT / "output" / "text"

    json_files = list(json_dir.glob("*.json")) if json_dir.exists() else []
    review_files = list(review_dir.glob("*_review.json")) if review_dir.exists() else []
    advice_files = list(advice_dir.glob("*_advice.json")) if advice_dir.exists() else []
    text_files = list(text_dir.glob("*.txt")) if text_dir.exists() else []
    input_files = list((PROJECT_ROOT / "input").glob("*.*")) if (PROJECT_ROOT / "input").exists() else []

    # 抽出統計
    total_confidence = 0
    pass_count = warn_count = fail_count = 0
    for jf in json_files:
        try:
            data = json.loads(jf.read_text(encoding='utf-8'))
            total_confidence += data.get("confidence", 0) or 0
            # 対応するレビューを探す
            review_file = review_dir / f"{jf.stem}_review.json"
            if review_file.exists():
                review = json.loads(review_file.read_text(encoding='utf-8'))
                result = review.get("reviewResult", "")
                if result == "PASS":
                    pass_count += 1
                elif result == "WARN":
                    warn_count += 1
                elif result == "FAIL":
                    fail_count += 1
        except Exception:
            pass

    avg_confidence = round(total_confidence / len(json_files), 2) if json_files else 0

    return {
        "inputFiles": len([f for f in input_files if f.name != '.gitkeep']),
        "textExtracted": len(text_files),
        "extracted": len(json_files),
        "reviewed": len(review_files),
        "advised": len(advice_files),
        "summary": {
            "avgConfidence": avg_confidence,
            "passCount": pass_count,
            "warnCount": warn_count,
            "failCount": fail_count
        },
        "recentExtractions": sorted([f.stem for f in json_files], reverse=True)[:10]
            if json_files else [],
        "lastUpdated": datetime.now().isoformat()
    }


def tool_list_cases(status: str = "all") -> dict:
    """抽出済み案件一覧を取得"""
    json_dir = PROJECT_ROOT / "output" / "json"
    review_dir = PROJECT_ROOT / "output" / "review"
    if not json_dir.exists():
        return {"cases": [], "total": 0}

    cases = []
    for jf in sorted(json_dir.glob("*.json")):
        try:
            data = json.loads(jf.read_text(encoding='utf-8'))
            case = {
                "caseId": data.get("caseId", jf.stem),
                "title": data.get("title", ""),
                "companyName": data.get("companyName", ""),
                "confidence": data.get("confidence", 0),
                "file": jf.name,
                "updatedAt": data.get("processingMetadata", {}).get("extractedAt", "")
            }
            # レビューステータス
            review_file = review_dir / f"{jf.stem}_review.json"
            if review_file.exists():
                try:
                    review = json.loads(review_file.read_text(encoding='utf-8'))
                    case["reviewStatus"] = review.get("reviewResult", "UNKNOWN")
                except Exception:
                    case["reviewStatus"] = "UNKNOWN"
            else:
                case["reviewStatus"] = "NOT_REVIEWED"

            if status == "all" or case["reviewStatus"].lower() == status.lower():
                cases.append(case)
        except Exception:
            cases.append({"caseId": jf.stem, "error": "parse_error", "file": jf.name})

    return {"cases": cases, "total": len(cases)}


def tool_validate_schema(json_dir: Optional[str] = None) -> dict:
    """抽出JSONをスキーマに対して検証"""
    if not json_dir:
        json_dir = str(PROJECT_ROOT / "output" / "json")

    schema_path = PROJECT_ROOT / "schemas" / "case_schema.json"
    if not schema_path.exists():
        return {"error": "スキーマファイルが見つかりません"}

    try:
        from jsonschema import validate, ValidationError  # type: ignore[import-untyped]
        schema = json.loads(schema_path.read_text(encoding='utf-8'))
    except ImportError:
        return {"error": "jsonschema がインストールされていません"}
    except Exception as e:
        return {"error": f"スキーマ読み込み失敗: {e}"}

    json_files = list(Path(json_dir).glob("*.json"))
    results = []
    errors = 0
    for jf in json_files:
        try:
            data = json.loads(jf.read_text(encoding='utf-8'))
            validate(instance=data, schema=schema)
            results.append({"file": jf.name, "valid": True, "errors": []})
        except ValidationError as e:
            errors += 1
            results.append({"file": jf.name, "valid": False, "errors": [e.message]})
        except Exception as e:
            errors += 1
            results.append({"file": jf.name, "valid": False, "errors": [str(e)]})

    return {
        "total": len(results),
        "valid": len(results) - errors,
        "errors": errors,
        "details": results
    }


def tool_run_analysis(json_dir: Optional[str] = None,
                       output_path: Optional[str] = None) -> dict:
    """全案件の横断分析を実行"""
    if not json_dir:
        json_dir = str(PROJECT_ROOT / "output" / "json")
    if not output_path:
        output_path = str(PROJECT_ROOT / "output" / "analysis" / "analysis_report.json")

    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    cmd = ["python3", str(PROJECT_ROOT / "agents" / "analyst.py"),
           "--json-dir", json_dir, "--output", output_path]

    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)

    if result.returncode != 0:
        return {"error": f"分析失敗: {result.stderr}"}

    try:
        with open(output_path, 'r', encoding='utf-8') as f:
            report = json.load(f)
        return {
            "success": True,
            "totalCases": report.get("totalCases", 0),
            "avgConfidence": report.get("confidenceStats", {}).get("avg", 0),
            "remotePercentage": report.get("remoteRatio", {}).get("remotePercentage", 0),
            "topSkills": list(report.get("topSkills", {}).keys())[:5],
            "industryCount": len(report.get("industryDistribution", {})),
            "outputPath": output_path,
        }
    except Exception as e:
        return {"error": f"分析結果読み込み失敗: {e}"}


# ================================================================
# MCP ツール定義
# ================================================================

TOOLS: dict[str, dict[str, Any]] = {
    "run_pipeline": {
        "description": "案件抽出パイプラインを全自動実行 (OCR→抽出→レビュー→アドバイス→エクスポート)",
        "inputSchema": {
            "type": "object",
            "properties": {
                "input_dir": {"type": "string", "default": "input", "description": "入力ディレクトリ"},
                "skip_review": {"type": "boolean", "default": False, "description": "レビューをスキップ"},
                "skip_advice": {"type": "boolean", "default": False, "description": "アドバイスをスキップ"},
                "skip_export": {"type": "boolean", "default": False, "description": "エクスポートをスキップ"},
                "skip_analysis": {"type": "boolean", "default": False, "description": "分析をスキップ"},
                "model": {"type": "string", "default": "claude-sonnet-4-6", "description": "使用モデル"}
            }
        },
        "handler": tool_run_pipeline
    },
    "extract_case": {
        "description": "単一の案件ファイルから情報を抽出 (PDF/画像/Word/Excel/テキスト対応)",
        "inputSchema": {
            "type": "object",
            "properties": {
                "input_path": {"type": "string", "description": "入力ファイルパス"},
                "output_path": {"type": "string", "description": "出力JSONパス（省略可）"},
                "model": {"type": "string", "default": "claude-sonnet-4-6"}
            },
            "required": ["input_path"]
        },
        "handler": tool_extract_case
    },
    "review_case": {
        "description": "抽出結果を元文書と比較してレビュー (PASS/WARN/FAIL)",
        "inputSchema": {
            "type": "object",
            "properties": {
                "case_id": {"type": "string", "description": "案件ID（例: 20240620-001）"},
                "json_path": {"type": "string", "description": "抽出JSONのパス（case_id代替）"},
                "model": {"type": "string", "default": "claude-sonnet-4-6"}
            }
        },
        "handler": tool_review_case
    },
    "advise_case": {
        "description": "業種・職種が不明な案件にAI提案を行う",
        "inputSchema": {
            "type": "object",
            "properties": {
                "case_id": {"type": "string", "description": "案件ID"},
                "json_path": {"type": "string", "description": "抽出JSONのパス"},
                "model": {"type": "string", "default": "claude-sonnet-4-6"}
            }
        },
        "handler": tool_advise_case
    },
    "export_results": {
        "description": "全抽出結果をExcel/JSONにエクスポート",
        "inputSchema": {
            "type": "object",
            "properties": {
                "output_path": {"type": "string", "description": "出力ファイルパス"},
                "format": {"type": "string", "enum": ["xlsx", "json", "both"], "default": "xlsx"}
            }
        },
        "handler": tool_export_results
    },
    "get_status": {
        "description": "パイプラインの処理状態を取得（件数・信頼度・エラー）",
        "inputSchema": {"type": "object", "properties": {}},
        "handler": tool_get_status
    },
    "list_cases": {
        "description": "抽出済み案件一覧を取得（レビューステータス付き）",
        "inputSchema": {
            "type": "object",
            "properties": {
                "status": {"type": "string", "enum": ["all", "PASS", "WARN", "FAIL", "NOT_REVIEWED"], "default": "all"}
            }
        },
        "handler": tool_list_cases
    },
    "validate_schema": {
        "description": "抽出JSONをスキーマに対してバリデーション",
        "inputSchema": {
            "type": "object",
            "properties": {
                "json_dir": {"type": "string", "description": "JSONディレクトリ"}
            }
        },
        "handler": tool_validate_schema
    },
    "run_analysis": {
        "description": "全案件の横断分析を実行（業種/職種分布、スキル統計、信頼度分析）",
        "inputSchema": {
            "type": "object",
            "properties": {
                "json_dir": {"type": "string", "description": "抽出JSONディレクトリ（省略可）"},
                "output_path": {"type": "string", "description": "出力JSONパス（省略可）"}
            }
        },
        "handler": tool_run_analysis
    }
}


# ================================================================
# MCP プロトコルハンドラ
# ================================================================

def handle_request(request: dict) -> dict:
    method = request.get("method", "")
    req_id = request.get("id")
    params = request.get("params", {})

    if method == "tools/list":
        return {
            "jsonrpc": "2.0", "id": req_id,
            "result": {
                "tools": [
                    {
                        "name": name,
                        "description": info["description"],
                        "inputSchema": info["inputSchema"]
                    }
                    for name, info in TOOLS.items()
                ]
            }
        }

    elif method == "tools/call":
        tool_name = params.get("name", "")
        tool_args = params.get("arguments", {})

        if tool_name not in TOOLS:
            return {
                "jsonrpc": "2.0", "id": req_id,
                "error": {"code": -32601, "message": f"不明なツール: {tool_name}"}
            }

        try:
            result = TOOLS[tool_name]["handler"](**tool_args)
            return {
                "jsonrpc": "2.0", "id": req_id,
                "result": {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False, indent=2)}]}
            }
        except Exception as e:
            return {
                "jsonrpc": "2.0", "id": req_id,
                "error": {"code": -32000, "message": str(e)}
            }

    elif method == "initialize":
        return {
            "jsonrpc": "2.0", "id": req_id,
            "result": {
                "protocolVersion": "2025-03-26",
                "capabilities": {"tools": {}},
                "serverInfo": {
                    "name": "ses-match-pipeline-mcp",
                    "version": "2.0.0"
                }
            }
        }

    elif method == "notifications/initialized":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    else:
        return {
            "jsonrpc": "2.0", "id": req_id,
            "error": {"code": -32601, "message": f"未実装メソッド: {method}"}
        }


def main():
    log(f"Starting MCP server (PID: {os.getpid()})")
    log(f"Project root: {PROJECT_ROOT}")

    # 環境変数チェック
    api_key = (os.environ.get("ANTHROPIC_API_KEY") or
               os.environ.get("OPENAI_API_KEY") or
               os.environ.get("DEEPSEEK_API_KEY") or "")
    if not api_key:
        log("WARNING: APIキーが設定されていません (ANTHROPIC_API_KEY / OPENAI_API_KEY / DEEPSEEK_API_KEY)")

    # stdio で MCP プロトコルをハンドル
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
            response = handle_request(request)
            sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
            sys.stdout.flush()
        except json.JSONDecodeError:
            log(f"Invalid JSON received: {line[:200]}")
        except Exception as e:
            log(f"Handler error: {e}")


if __name__ == "__main__":
    main()
