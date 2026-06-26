#!/bin/bash
# ==============================================================
# 案件抽出パイプライン 実行スクリプト
# 使い方: ./scripts/run_pipeline.sh [input_dir] [options]
# ==============================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_ROOT"

# デフォルト設定
INPUT_DIR="${1:-input}"
OUTPUT_TEXT_DIR="output/text"
OUTPUT_JSON_DIR="output/json"
OUTPUT_REVIEW_DIR="output/review"
OUTPUT_ADVICE_DIR="output/advice"
OUTPUT_ANALYSIS_DIR="output/analysis"
OUTPUT_EXCEL="output/excel/cases_summary.xlsx"
API_KEY="${ANTHROPIC_API_KEY:-}"
MODEL="claude-sonnet-4-6"
SKIP_OCR="${SKIP_OCR:-false}"
SKIP_REVIEW="${SKIP_REVIEW:-false}"
SKIP_ADVICE="${SKIP_ADVICE:-false}"
SKIP_EXPORT="${SKIP_EXPORT:-false}"
SKIP_ANALYSIS="${SKIP_ANALYSIS:-false}"
EXTRACT_ONLY="${EXTRACT_ONLY:-false}"
ANALYZE_IMAGES="${ANALYZE_IMAGES:-false}"

# ==============================================================
# 関数定義
# ==============================================================

print_banner() {
    echo ""
    echo "=============================================="
    echo "  案件抽出パイプライン"
    echo "  $(date '+%Y-%m-%d %H:%M:%S')"
    echo "=============================================="
    echo ""
}

print_usage() {
    cat <<'EOF'
使い方: ./scripts/run_pipeline.sh [input_dir] [options]

引数:
  input_dir          入力ファイルのディレクトリ（デフォルト: input）

オプション:
  --api-key KEY      Anthropic APIキー（環境変数ANTHROPIC_API_KEYでも可）
  --model MODEL      使用モデル（デフォルト: claude-sonnet-4-6）
  --skip-ocr         OCRをスキップ（テキスト抽出のみ）
  --skip-review      レビュー工程をスキップ
  --skip-advice      アドバイス工程をスキップ
  --skip-export      Excel出力をスキップ
  --skip-analysis    分析工程をスキップ
  --analyze-images   画像の一括分析を実行
  --extract-only     抽出のみ実行（レビュー・アドバイス・出力を一括スキップ）
  --help             このヘルプを表示

実行モード:
  # 全自動パイプライン
  ./scripts/run_pipeline.sh input/

  # 抽出のみ
  ./scripts/run_pipeline.sh input/ --extract-only

  # 特定のモデルを指定
  ./scripts/run_pipeline.sh input/ --model claude-sonnet-4-6

  # 現在のディレクトリ構成:
  #   input/          ← ここに案件ファイル（PDF/画像/txt/docx/doc/xlsx）を配置
  #   output/text/    ← テキスト抽出結果
  #   output/json/    ← 抽出JSON
  #   output/review/  ← レビューレポート
  #   output/advice/  ← アドバイス結果
  #   output/excel/   ← Excel出力
EOF
}

step() {
    echo ""
    echo "------------------------------------------------"
    echo "  [STEP] $1"
    echo "------------------------------------------------"
}

error_handler() {
    echo "[ERROR] ステップ実行中にエラーが発生しました: $1" >&2
    exit 1
}

# ==============================================================
# 引数パース
# ==============================================================

while [ $# -gt 0 ]; do
    case "$1" in
        --api-key)
            API_KEY="$2"; shift 2 ;;
        --model)
            MODEL="$2"; shift 2 ;;
        --skip-ocr)
            SKIP_OCR=true; shift ;;
        --skip-review)
            SKIP_REVIEW=true; shift ;;
        --skip-advice)
            SKIP_ADVICE=true; shift ;;
        --skip-export)
            SKIP_EXPORT=true; shift ;;
        --skip-analysis)
            SKIP_ANALYSIS=true; shift ;;
        --analyze-images)
            ANALYZE_IMAGES=true; shift ;;
        --extract-only)
            EXTRACT_ONLY=true; shift ;;
        --help)
            print_usage; exit 0 ;;
        -*)
            echo "[ERROR] 不明なオプション: $1" >&2; exit 1 ;;
        *)
            # 他の引数は無視（最初の位置引数のみ使用）
            shift ;;
    esac
done

# --extract-only は全スキップ
if [ "$EXTRACT_ONLY" = true ]; then
    SKIP_REVIEW=true
    SKIP_ADVICE=true
    SKIP_EXPORT=true
fi

# ==============================================================
# 事前チェック
# ==============================================================

print_banner

# APIキーチェック
if [ -z "$API_KEY" ]; then
    echo "[ERROR] Anthropic APIキーが設定されていません。"
    echo "  export ANTHROPIC_API_KEY=sk-... を設定するか、--api-key オプションを使用してください。"
    exit 1
fi

# 入力ディレクトリチェック
if [ ! -d "$INPUT_DIR" ]; then
    echo "[ERROR] 入力ディレクトリが存在しません: $INPUT_DIR"
    exit 1
fi

INPUT_FILES=$(find "$INPUT_DIR" -type f \( \
    -iname "*.pdf" -o \
    -iname "*.png" -o -iname "*.jpg" -o -iname "*.jpeg" -o \
    -iname "*.tiff" -o -iname "*.bmp" -o \
    -iname "*.txt" -o -iname "*.md" -o \
    -iname "*.docx" -o -iname "*.doc" -o \
    -iname "*.xlsx" -o -iname "*.xls" -o \
    -iname "*.html" -o -iname "*.htm" -o \
    -iname "*.csv" -o \
    -iname "*.eml" -o -iname "*.msg" -o \
    -iname "*.pptx" -o \
    -iname "*.rtf" \
\) 2>/dev/null | sort || true)

if [ -z "$INPUT_FILES" ]; then
    echo "[ERROR] 処理対象のファイルが見つかりません（$INPUT_DIR）"
    echo "  対応形式: .pdf .png .jpg .jpeg .tiff .bmp .txt .md .docx .doc .xlsx .xls"
    exit 1
fi

FILE_COUNT=$(echo "$INPUT_FILES" | wc -l | tr -d ' ')
echo "[INFO] 入力ファイル: $FILE_COUNT 件"
echo "[INFO] 使用モデル: $MODEL"
echo ""

# ==============================================================
# Step 1: テキスト抽出 (OCR)
# ==============================================================

step "1/3 テキスト抽出 (OCR)"
mkdir -p "$OUTPUT_TEXT_DIR"

for file in $INPUT_FILES; do
    filename=$(basename "$file")
    basename_noext="${filename%.*}"
    output_txt="$OUTPUT_TEXT_DIR/${basename_noext}.txt"

    if [ -f "$output_txt" ] && [ -s "$output_txt" ]; then
        echo "[SKIP] 既に抽出済み: $filename -> $output_txt"
        continue
    fi

    echo "[PROCESS] $filename -> テキスト抽出中..."

    # ファイル形式に応じて処理
    ext=$(echo "${filename##*.}" | tr '[:upper:]' '[:lower:]')
    case "$ext" in
        pdf)
            if [ "$SKIP_OCR" = true ]; then
                python3 scripts/ocr_helper.py -i "$file" -o "$output_txt" --ocr=false
            else
                python3 scripts/ocr_helper.py -i "$file" -o "$output_txt" --ocr
            fi
            ;;
        png|jpg|jpeg|tiff|bmp)
            python3 scripts/ocr_helper.py -i "$file" -o "$output_txt" --lang jpn
            ;;
        txt|md)
            cp "$file" "$output_txt"
            echo "[OK] テキストコピー: $output_txt"
            ;;
        docx)
            python3 scripts/ocr_helper.py -i "$file" -o "$output_txt"
            ;;
        doc)
            python3 scripts/ocr_helper.py -i "$file" -o "$output_txt"
            ;;
        xlsx|xls)
            python3 scripts/ocr_helper.py -i "$file" -o "$output_txt"
            ;;
        html|htm|csv|eml|msg|pptx|rtf)
            python3 scripts/ocr_helper.py -i "$file" -o "$output_txt"
            ;;
        *)
            echo "[SKIP] 未対応形式: $filename"
            continue
            ;;
    esac

    # 結果確認
    if [ -f "$output_txt" ] && [ -s "$output_txt" ]; then
        lines=$(wc -l < "$output_txt")
        echo "[OK] $filename -> $lines 行抽出"
    else
        echo "[WARN] $filename -> テキスト抽出結果が空です"
    fi
done

echo "[DONE] Step 1 完了"

# ==============================================================
# Step 2: Claude APIで構造化データ抽出
# ==============================================================

step "2/3 構造化データ抽出 (Claude API)"

export ANTHROPIC_API_KEY="$API_KEY"

python3 agents/extractor.py \
    --input-dir "$OUTPUT_TEXT_DIR" \
    --output-dir "$OUTPUT_JSON_DIR" \
    --model "$MODEL"

echo "[DONE] Step 2 完了"

# ==============================================================
# Step 3a: レビュー（スキップ可能）
# ==============================================================

if [ "$SKIP_REVIEW" = false ]; then
    step "3a/3 抽出結果レビュー"

    python3 agents/reviewer.py \
        --input-dir "$OUTPUT_JSON_DIR" \
        --original-dir "$OUTPUT_TEXT_DIR" \
        --output-dir "$OUTPUT_REVIEW_DIR" \
        --model "$MODEL"

    echo "[DONE] Step 3a 完了"
else
    echo "[SKIP] レビュー工程をスキップ"
fi

# ==============================================================
# Step 3b: アドバイス（スキップ可能）
# ==============================================================

if [ "$SKIP_ADVICE" = false ]; then
    step "3b/3 カテゴリ・業種アドバイス"

    python3 agents/advisor.py \
        --input-dir "$OUTPUT_JSON_DIR" \
        --text-dir "$OUTPUT_TEXT_DIR" \
        --output-dir "$OUTPUT_ADVICE_DIR" \
        --model "$MODEL"

    echo "[DONE] Step 3b 完了"
else
    echo "[SKIP] アドバイス工程をスキップ"
fi

# ==============================================================
# Step 4: Excel/JSON出力（スキップ可能）
# ==============================================================

if [ "$SKIP_EXPORT" = false ]; then
    step "4/4 Excel/JSON出力"

    python3 agents/exporter.py \
        --json-dir "$OUTPUT_JSON_DIR" \
        --review-dir "$OUTPUT_REVIEW_DIR" \
        --advice-dir "$OUTPUT_ADVICE_DIR" \
        --output "$OUTPUT_EXCEL"

    echo "[DONE] Step 4 完了"
else
    echo "[SKIP] 出力工程をスキップ"
fi

# ==============================================================
# Step 5: クロスケース分析（スキップ可能）
# ==============================================================

if [ "$SKIP_ANALYSIS" = false ]; then
    step "5/5 クロスケース分析"

    python3 agents/analyst.py \
        --json-dir "$OUTPUT_JSON_DIR" \
        --output "$OUTPUT_ANALYSIS_DIR/analysis_report.json"

    echo "[DONE] Step 5 完了"
else
    echo "[SKIP] 分析工程をスキップ"
fi

# ==============================================================
# 画像一括分析（オプション）
# ==============================================================

if [ "$ANALYZE_IMAGES" = true ] && [ -d "$INPUT_DIR" ]; then
    echo ""
    echo "------------------------------------------------"
    echo "  [OPTION] 画像一括分析"
    echo "------------------------------------------------"
    python3 scripts/ocr_helper.py --analyze-images "$INPUT_DIR" \
        2>/dev/null | python3 -c "import sys,json; d=json.load(sys.stdin); print(f'  画像: {d[\"totalImages\"]} / 成功: {d[\"successCount\"]} / エラー: {d[\"errorCount\"]}')" || true
fi

# ==============================================================
# 完了
# ==============================================================

echo ""
echo "=============================================="
echo "  パイプライン完了"
echo "=============================================="
echo ""
echo "出力先:"
echo "  テキスト:    $OUTPUT_TEXT_DIR/"
echo "  JSON抽出:    $OUTPUT_JSON_DIR/"
echo "  レビュー:    $OUTPUT_REVIEW_DIR/"
echo "  アドバイス:  $OUTPUT_ADVICE_DIR/"
echo "  分析:        $OUTPUT_ANALYSIS_DIR/"
echo "  Excel:       $OUTPUT_EXCEL"
echo ""
echo "[INFO] 抽出ファイル数:"
[ -d "$OUTPUT_JSON_DIR" ] && echo "  JSON: $(ls -1 $OUTPUT_JSON_DIR/*.json 2>/dev/null | wc -l)" || echo "  JSON: 0"
[ -d "$OUTPUT_REVIEW_DIR" ] && echo "  レビュー: $(ls -1 $OUTPUT_REVIEW_DIR/*.json 2>/dev/null | wc -l)" || echo "  レビュー: 0"
[ -d "$OUTPUT_ADVICE_DIR" ] && echo "  アドバイス: $(ls -1 $OUTPUT_ADVICE_DIR/*.json 2>/dev/null | wc -l)" || echo "  アドバイス: 0"
[ -d "$OUTPUT_ANALYSIS_DIR" ] && echo "  分析: $(ls -1 $OUTPUT_ANALYSIS_DIR/*.json 2>/dev/null | wc -l)" || echo "  分析: 0"
echo ""
