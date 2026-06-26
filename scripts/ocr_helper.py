#!/usr/bin/env python3
"""
OCR Helper - 案件ドキュメントからのテキスト抽出
対応フォーマット: PDF, PNG, JPG, JPEG, TIFF, BMP, DOC, DOCX, XLSX, TXT, MD

使い方:
  python ocr_helper.py --input path/to/file.pdf --output output/text.txt
  python ocr_helper.py --input path/to/image.png --lang jpn --output output/text.txt
  python ocr_helper.py --input path/to/file.xlsx --output output/text.txt
  python ocr_helper.py --input path/to/file.doc --output output/text.txt
"""

import argparse
import sys
import os
from pathlib import Path

# プロジェクトルートをパスに追加
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    import pytesseract  # type: ignore[import-untyped]
    from PIL import Image
    HAS_OCR = True
except ImportError:
    HAS_OCR = False

try:
    import fitz  # type: ignore[import-untyped]  # PyMuPDF
    HAS_PDF = True
except ImportError:
    HAS_PDF = False

try:
    from pdf2image import convert_from_path
    HAS_PDF2IMG = True
except ImportError:
    HAS_PDF2IMG = False

try:
    import docx
    HAS_DOCX = True
except ImportError:
    HAS_DOCX = False

try:
    from openpyxl import load_workbook  # type: ignore[import-untyped]
    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False


SUPPORTED_EXTENSIONS = {
    '.pdf': 'PDF',
    '.png': '画像',
    '.jpg': '画像',
    '.jpeg': '画像',
    '.tiff': '画像',
    '.bmp': '画像',
    '.docx': 'Word',
    '.doc': 'Word',
    '.xlsx': 'Excel',
    '.xls': 'Excel',
    '.txt': 'テキスト',
    '.md': 'Markdown',
}


def detect_file_type(file_path: str) -> str:
    """ファイルの種類を判別"""
    ext = os.path.splitext(file_path)[1].lower()
    return SUPPORTED_EXTENSIONS.get(ext, '不明')


def extract_text_from_image(image_path: str, lang: str = 'jpn') -> str:
    """画像からOCRでテキスト抽出（日本語対応）"""
    if not HAS_OCR:
        return "[ERROR] pytesseract がインストールされていません。\n" \
               "pip install pytesseract を実行し、tesseract-ocrをインストールしてください。\n" \
               "Mac: brew install tesseract tesseract-lang\n" \
               "参考: https://github.com/tesseract-ocr/tesseract"

    try:
        image = Image.open(image_path)
        # 日本語OCRは jpn + jpn_vert を指定
        text = pytesseract.image_to_string(image, lang=f'{lang}+jpn_vert')
        return text.strip()
    except Exception as e:
        return f"[ERROR] OCR処理失敗: {e}"


def extract_text_from_pdf(pdf_path: str, use_ocr: bool = False, lang: str = 'jpn') -> str:
    """PDFからテキスト抽出（テキスト抽出 + 必要に応じてOCR）"""
    if not HAS_PDF:
        return "[ERROR] PyMuPDF がインストールされていません。\npip install PyMuPDF"

    doc = fitz.open(pdf_path)
    full_text = []
    ocr_pages = []

    for page_num, page in enumerate(doc):
        # まずテキスト抽出を試みる
        page_text = page.get_text().strip()

        if page_text:
            full_text.append(f"--- ページ {page_num + 1} (テキスト) ---\n{page_text}")
        elif use_ocr:
            # テキストがない場合はOCR
            ocr_pages.append(page_num + 1)
            if HAS_PDF2IMG and HAS_OCR:
                images = convert_from_path(pdf_path, first_page=page_num+1, last_page=page_num+1)
                for img in images:
                    ocr_text = pytesseract.image_to_string(img, lang=f'{lang}+jpn_vert')
                    full_text.append(f"--- ページ {page_num + 1} (OCR) ---\n{ocr_text.strip()}")
            else:
                full_text.append(f"--- ページ {page_num + 1} (画像ページ - OCR未実行) ---\n" \
                                f"[OCRスキップ: pdf2image または pytesseract が未インストール]")

    doc.close()

    if ocr_pages:
        full_text.insert(0, f"[INFO] OCR適用ページ: {ocr_pages}")

    return '\n\n'.join(full_text)


def extract_text_from_docx(docx_path: str) -> str:
    """Word文書(.docx)からテキスト抽出"""
    if not HAS_DOCX:
        return "[ERROR] python-docx がインストールされていません。\npip install python-docx"

    doc = docx.Document(docx_path)
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
    # テーブル内のテキストも抽出
    table_texts = []
    for table in doc.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                table_texts.append(' | '.join(cells))
    all_text = '\n'.join(paragraphs)
    if table_texts:
        all_text += '\n\n--- テーブル内容 ---\n' + '\n'.join(table_texts)
    return all_text


def extract_text_from_doc(doc_path: str) -> str:
    """旧形式Word文書(.doc)からテキスト抽出"""
    # python-docx は .doc を直接読めないため、代替手段を試行
    # antiword, textract, catdoc などの外部ツールにフォールバック
    import subprocess
    import shutil

    # antiword を試す（Mac: brew install antiword）
    if shutil.which('antiword'):
        try:
            result = subprocess.run(['antiword', doc_path], capture_output=True, text=True, timeout=30)
            if result.returncode == 0 and result.stdout.strip():
                return result.stdout.strip()
        except Exception:
            pass

    # textutil を試す（macOS標準）
    if shutil.which('textutil'):
        try:
            import tempfile
            with tempfile.NamedTemporaryFile(suffix='.txt', delete=False, mode='w') as tmp:
                tmp_path = tmp.name
            subprocess.run(['textutil', '-convert', 'txt', '-output', tmp_path, doc_path],
                         capture_output=True, text=True, timeout=30)
            with open(tmp_path, 'r', encoding='utf-8', errors='replace') as f:
                text = f.read()
            os.unlink(tmp_path)
            if text.strip():
                return text.strip()
        except Exception:
            pass

    # catdoc を試す
    if shutil.which('catdoc'):
        try:
            result = subprocess.run(['catdoc', doc_path], capture_output=True, text=True, timeout=30)
            if result.returncode == 0 and result.stdout.strip():
                return result.stdout.strip()
        except Exception:
            pass

    return f"[WARN] .doc ファイルのテキスト抽出に失敗しました: {doc_path}\n" \
           f"対応策: \n" \
           f"  1) brew install antiword catdoc (Mac)\n" \
           f"  2) Wordで開いて .docx 形式で保存し直す\n" \
           f"  3) pip install textract"


def extract_text_from_xlsx(xlsx_path: str) -> str:
    """Excelファイルからテキスト抽出"""
    if not HAS_OPENPYXL:
        return "[ERROR] openpyxl がインストールされていません。\npip install openpyxl"

    try:
        wb = load_workbook(xlsx_path, read_only=True, data_only=True)
        all_text = []
        sheet_names = wb.sheetnames
        all_text.append(f"[INFO] シート一覧: {', '.join(sheet_names)}")

        for sheet_name in sheet_names:
            ws = wb[sheet_name]
            rows_text = []
            for row in ws.iter_rows(values_only=True):
                # None を除去し、文字列にして連結
                cell_values = [str(c) for c in row if c is not None and str(c).strip()]
                if cell_values:
                    rows_text.append(' | '.join(cell_values))
            if rows_text:
                all_text.append(f"\n--- シート: {sheet_name} ---")
                all_text.extend(rows_text)

        wb.close()
        return '\n'.join(all_text)
    except Exception as e:
        return f"[ERROR] Excel読み取り失敗: {e}"


def extract_text(file_path: str, use_ocr: bool = False, lang: str = 'jpn') -> str:
    """ファイルからテキストを抽出（自動判別）"""
    file_type = detect_file_type(file_path)

    if not os.path.exists(file_path):
        return f"[ERROR] ファイルが見つかりません: {file_path}"

    if file_type == 'PDF':
        return extract_text_from_pdf(file_path, use_ocr=use_ocr, lang=lang)
    elif file_type == '画像':
        return extract_text_from_image(file_path, lang=lang)
    elif file_type == 'Word':
        ext = os.path.splitext(file_path)[1].lower()
        if ext == '.docx':
            return extract_text_from_docx(file_path)
        else:
            return extract_text_from_doc(file_path)
    elif file_type == 'Excel':
        return extract_text_from_xlsx(file_path)
    elif file_type in ('テキスト', 'Markdown'):
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()
    else:
        return f"[ERROR] 未対応のファイル形式です: {file_path}"


def main():
    parser = argparse.ArgumentParser(description='案件文書のテキスト抽出 (OCR対応)')
    parser.add_argument('--input', '-i', required=True, help='入力ファイルパス')
    parser.add_argument('--output', '-o', help='出力テキストファイルパス（省略時は標準出力）')
    parser.add_argument('--lang', '-l', default='jpn', help='OCR言語（デフォルト: jpn）')
    parser.add_argument('--ocr', action='store_true', help='PDFスキャン画像にOCRを試行')
    args = parser.parse_args()

    print(f"[INFO] ファイル種別: {detect_file_type(args.input)}", file=sys.stderr)
    print(f"[INFO] テキスト抽出開始...", file=sys.stderr)

    text = extract_text(args.input, use_ocr=args.ocr, lang=args.lang)

    if args.output:
        os.makedirs(os.path.dirname(args.output) or '.', exist_ok=True)
        with open(args.output, 'w', encoding='utf-8') as f:
            f.write(text)
        print(f"[OK] テキストを保存: {args.output}", file=sys.stderr)
    else:
        print(text)


if __name__ == '__main__':
    main()
