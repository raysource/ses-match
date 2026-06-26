#!/usr/bin/env python3
"""
OCR Helper - 案件ドキュメントからのテキスト抽出
対応フォーマット: PDF, PNG, JPG, JPEG, TIFF, BMP, DOC, DOCX, XLSX, TXT, MD,
                  HTML, CSV, EML, MSG, PPTX, RTF

使い方:
  python ocr_helper.py --input path/to/file.pdf --output output/text.txt
  python ocr_helper.py --input path/to/image.png --lang jpn --output output/text.txt
  python ocr_helper.py --input path/to/file.html --output output/text.txt
  python ocr_helper.py --analyze-images path/to/images/
  python ocr_helper.py --metadata path/to/image.jpg
"""

import argparse
import sys
import os
import csv
import email
import json
from email import policy
from pathlib import Path
from typing import Optional

# プロジェクトルートをパスに追加
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# === OCR (Tesseract) ===
try:
    import pytesseract  # type: ignore[import-untyped]
    from PIL import Image
    from PIL.ExifTags import TAGS as EXIF_TAGS
    HAS_OCR = True
except ImportError:
    HAS_OCR = False

# === PDF (PyMuPDF) ===
try:
    import fitz  # type: ignore[import-untyped]  # PyMuPDF
    HAS_PDF = True
except ImportError:
    HAS_PDF = False

# === PDF → Image (OCR fallback) ===
try:
    from pdf2image import convert_from_path
    HAS_PDF2IMG = True
except ImportError:
    HAS_PDF2IMG = False

# === Word (.docx) ===
try:
    import docx
    HAS_DOCX = True
except ImportError:
    HAS_DOCX = False

# === Excel (.xlsx) ===
try:
    from openpyxl import load_workbook  # type: ignore[import-untyped]
    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False

# === HTML ===
try:
    from lxml import html  # type: ignore[import-untyped]
    from lxml.html import fromstring  # type: ignore[import-untyped]
    HAS_LXML = True
except ImportError:
    HAS_LXML = False

# === Outlook .msg ===
try:
    import extract_msg  # type: ignore[import-untyped]
    HAS_MSG = True
except ImportError:
    HAS_MSG = False

# === PowerPoint (.pptx) ===
try:
    from pptx import Presentation  # type: ignore[import-untyped]
    HAS_PPTX = True
except ImportError:
    HAS_PPTX = False

# === RTF ===
try:
    from striprtf.striprtf import rtf_to_text  # type: ignore[import-untyped]
    HAS_RTF_LIB = True
except ImportError:
    HAS_RTF_LIB = False


SUPPORTED_EXTENSIONS = {
    '.pdf': 'PDF',
    '.png': '画像',
    '.jpg': '画像',
    '.jpeg': '画像',
    '.tiff': '画像',
    '.tif': '画像',
    '.bmp': '画像',
    '.docx': 'Word',
    '.doc': 'Word',
    '.xlsx': 'Excel',
    '.xls': 'Excel',
    '.txt': 'テキスト',
    '.md': 'Markdown',
    '.html': 'HTML',
    '.htm': 'HTML',
    '.csv': 'CSV',
    '.eml': 'Email',
    '.msg': 'Email',
    '.pptx': 'PowerPoint',
    '.rtf': 'RTF',
}


def detect_file_type(file_path: str) -> str:
    """ファイルの種類を判別"""
    ext = os.path.splitext(file_path)[1].lower()
    return SUPPORTED_EXTENSIONS.get(ext, '不明')


# ================================================================
# 画像処理 (OCR + メタデータ)
# ================================================================

def assess_image_quality(metadata: dict) -> dict:
    """画像品質を判定（OCR適性評価）"""
    w = metadata.get('width', 0) or 0
    h = metadata.get('height', 0) or 0
    dpi = metadata.get('dpi', (72, 72))
    avg_dpi = (dpi[0] + dpi[1]) / 2 if isinstance(dpi, (list, tuple)) else 72

    issues = []
    if w < 800 or h < 600:
        issues.append('解像度不足 (低解像度画像)')
    elif w < 1200 or h < 800:
        issues.append('画面用 (OCRに適度)')

    if avg_dpi < 100:
        issues.append('低DPI (テキストOCRに不向き)')
    elif avg_dpi < 200:
        issues.append('中程度DPI')
    else:
        issues.append('高解像度 (OCR最適)')

    mode = metadata.get('mode', '')
    if mode in ('L', '1'):
        quality_label = 'グレースケール/白黒 (OCR向き)'
    elif mode == 'RGB':
        quality_label = 'カラー (OK)'
    elif mode == 'CMYK':
        quality_label = 'CMYK (要変換)'
        issues.append('CMYK形式: RGB変換推奨')
    else:
        quality_label = f'{mode}形式'

    serious = [i for i in issues if '不向き' in i or '不足' in i]
    return {
        'quality': quality_label,
        'verdict': '注意' if serious else '互換',
        'issues': issues,
    }


def extract_image_metadata(image_path: str) -> dict:
    """画像メタデータを抽出（解像度/DPI/EXIF/カラーモード）"""
    metadata: dict = {
        'filePath': image_path,
        'fileName': os.path.basename(image_path),
        'fileSize': os.path.getsize(image_path),
    }

    if not HAS_OCR:
        metadata['error'] = 'Pillow未インストール'
        return metadata

    try:
        img = Image.open(image_path)
        metadata['format'] = img.format or ''
        metadata['mode'] = img.mode
        metadata['width'], metadata['height'] = img.size
        metadata['aspectRatio'] = round(img.width / img.height, 4) if img.height > 0 else 0

        # DPI
        dpi = img.info.get('dpi', (72, 72))
        metadata['dpi'] = list(dpi) if isinstance(dpi, (tuple, list)) else [dpi, dpi]

        # EXIF
        exif = img.getexif()
        if exif:
            exif_data = {}
            for tag_id, value in exif.items():
                tag_name = EXIF_TAGS.get(tag_id, str(tag_id))
                if tag_name in ('Make', 'Model', 'DateTimeOriginal',
                                'Orientation', 'Software', 'XResolution', 'YResolution'):
                    exif_data[tag_name] = str(value)
            if exif_data:
                metadata['exif'] = exif_data

        # Multi-page TIFF
        if hasattr(img, 'n_frames') and img.n_frames > 1:
            metadata['pageCount'] = img.n_frames

        # Quality assessment
        metadata['quality'] = assess_image_quality(metadata)

        return metadata
    except Exception as e:
        metadata['error'] = str(e)
        return metadata


def extract_text_from_image(image_path: str, lang: str = 'jpn') -> str:
    """画像からOCRでテキスト抽出（日本語対応・マルチページTIFF対応）"""
    if not HAS_OCR:
        return "[ERROR] pytesseract がインストールされていません。\n" \
               "pip install pytesseract を実行し、tesseract-ocrをインストールしてください。"

    try:
        img = Image.open(image_path)

        # Multi-page TIFF
        if hasattr(img, 'n_frames') and img.n_frames > 1:
            pages = []
            for i in range(img.n_frames):
                img.seek(i)
                text = pytesseract.image_to_string(img, lang=f'{lang}+jpn_vert')
                pages.append(f"--- ページ {i+1} ---\n{text.strip()}")
            return '\n\n'.join(pages)

        # Single frame
        text = pytesseract.image_to_string(img, lang=f'{lang}+jpn_vert')
        return text.strip()
    except Exception as e:
        return f"[ERROR] OCR処理失敗: {e}"


def batch_analyze_images(image_dir: str, lang: str = 'jpn') -> dict:
    """複数画像の一括分析（テキスト抽出 + メタデータ）"""
    import glob
    ext_patterns = ('*.png', '*.jpg', '*.jpeg', '*.tiff', '*.tif', '*.bmp')
    files: list[str] = []
    for pattern in ext_patterns:
        files.extend(glob.glob(os.path.join(image_dir, pattern)))
    files.sort()

    results = []
    for f in files:
        meta = extract_image_metadata(f)
        text = extract_text_from_image(f, lang=lang)
        meta['textLength'] = len(text)
        meta['textPreview'] = text[:200]
        if text.startswith('[ERROR]'):
            meta['error'] = text
        results.append(meta)

    return {
        'totalImages': len(results),
        'successCount': len([r for r in results if 'error' not in r]),
        'errorCount': len([r for r in results if 'error' in r]),
        'results': results,
    }


# ================================================================
# テキスト抽出（各種フォーマット）
# ================================================================

def extract_text_from_pdf(pdf_path: str, use_ocr: bool = False, lang: str = 'jpn') -> str:
    """PDFからテキスト抽出（テキスト抽出 + 必要に応じてOCR）"""
    if not HAS_PDF:
        return "[ERROR] PyMuPDF がインストールされていません。\npip install PyMuPDF"

    doc = fitz.open(pdf_path)
    full_text: list[str] = []
    ocr_pages: list[int] = []

    for page_num, page in enumerate(doc):
        page_text = page.get_text().strip()

        if page_text:
            full_text.append(f"--- ページ {page_num + 1} (テキスト) ---\n{page_text}")
        elif use_ocr:
            ocr_pages.append(page_num + 1)
            if HAS_PDF2IMG and HAS_OCR:
                images = convert_from_path(pdf_path, first_page=page_num+1, last_page=page_num+1)
                for img in images:
                    ocr_text = pytesseract.image_to_string(img, lang=f'{lang}+jpn_vert')
                    full_text.append(f"--- ページ {page_num + 1} (OCR) ---\n{ocr_text.strip()}")
            else:
                full_text.append(f"--- ページ {page_num + 1} (画像ページ - OCR未実行) ---\n"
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
    table_texts: list[str] = []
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
    import subprocess
    import shutil
    import tempfile

    if shutil.which('antiword'):
        try:
            result = subprocess.run(['antiword', doc_path], capture_output=True, text=True, timeout=30)
            if result.returncode == 0 and result.stdout.strip():
                return result.stdout.strip()
        except Exception:
            pass

    if shutil.which('textutil'):
        try:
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

    if shutil.which('catdoc'):
        try:
            result = subprocess.run(['catdoc', doc_path], capture_output=True, text=True, timeout=30)
            if result.returncode == 0 and result.stdout.strip():
                return result.stdout.strip()
        except Exception:
            pass

    return f"[WARN] .doc ファイルのテキスト抽出に失敗しました: {doc_path}\n" \
           f"対応策: 1) brew install antiword catdoc  2) Wordで開いて .docx で保存"


def extract_text_from_xlsx(xlsx_path: str) -> str:
    """Excelファイルからテキスト抽出"""
    if not HAS_OPENPYXL:
        return "[ERROR] openpyxl がインストールされていません。\npip install openpyxl"

    try:
        wb = load_workbook(xlsx_path, read_only=True, data_only=True)
        all_text: list[str] = []
        sheet_names = wb.sheetnames
        all_text.append(f"[INFO] シート一覧: {', '.join(sheet_names)}")

        for sheet_name in sheet_names:
            ws = wb[sheet_name]
            rows_text: list[str] = []
            for row in ws.iter_rows(values_only=True):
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


def extract_text_from_html(html_path: str) -> str:
    """HTMLファイルからテキスト抽出"""
    if not HAS_LXML:
        return "[ERROR] lxml がインストールされていません。\npip install lxml"

    try:
        with open(html_path, 'r', encoding='utf-8', errors='replace') as f:
            content = f.read()
        tree = html.fromstring(content)
        # Remove non-content elements
        for el in tree.xpath('//script | //style | //noscript | //header | //footer | //nav'):
            parent = el.getparent()
            if parent is not None:
                parent.remove(el)
        text = tree.text_content()
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        return '\n'.join(lines)
    except Exception as e:
        return f"[ERROR] HTML解析失敗: {e}"


def extract_text_from_csv(csv_path: str) -> str:
    """CSVファイルからテキスト抽出（UTF-8/SJIS自動判別）"""
    def try_read_csv(path: str, enc: str) -> list[str]:
        rows: list[str] = []
        with open(path, 'r', encoding=enc, errors='replace') as f:
            reader = csv.reader(f)
            for row in reader:
                cells = [c.strip() for c in row if c.strip()]
                if cells:
                    rows.append(' | '.join(cells))
        return rows

    try:
        # Try UTF-8 with BOM first (Excel export)
        try:
            rows = try_read_csv(csv_path, 'utf-8-sig')
        except UnicodeDecodeError:
            rows = try_read_csv(csv_path, 'shift_jis')

        if not rows:
            return "[INFO] CSVファイルは空です"

        result: list[str] = []
        result.append("--- ヘッダー ---")
        result.append(rows[0])
        result.append(f"--- データ行: {len(rows)-1} 件 ---")
        result.extend(rows[1:])
        return '\n'.join(result)
    except Exception as e:
        return f"[ERROR] CSV読み取り失敗: {e}"


def extract_text_from_eml(eml_path: str) -> str:
    """EMLファイル（メール）からテキスト抽出"""
    try:
        with open(eml_path, 'rb') as f:
            msg = email.message_from_binary_file(f, policy=policy.default)

        parts: list[str] = [
            f"件名: {msg.get('subject', '')}",
            f"送信元: {msg.get('from', '')}",
            f"送信日時: {msg.get('date', '')}",
            f"宛先: {msg.get('to', '')}",
        ]

        body: str | None = None
        if msg.is_multipart():
            for part in msg.walk():
                ctype = part.get_content_type()
                if ctype == 'text/plain':
                    payload = part.get_content()
                    if payload:
                        body = payload
                    break
                elif ctype == 'text/html' and body is None:
                    payload = part.get_content()
                    if payload and HAS_LXML:
                        body = html.fromstring(payload).text_content()
        else:
            body = msg.get_content()

        if body:
            parts.append(f"\n--- 本文 ---\n{body.strip()}")

        return '\n'.join(parts)
    except Exception as e:
        return f"[ERROR] EML読み取り失敗: {e}"


def extract_text_from_msg(msg_path: str) -> str:
    """Outlook .msgファイルからテキスト抽出"""
    if not HAS_MSG:
        return "[ERROR] extract-msg がインストールされていません。\npip install extract-msg"

    try:
        msg = extract_msg.Message(msg_path)
        parts: list[str] = [
            f"件名: {msg.subject or ''}",
            f"送信元: {msg.sender or ''}",
            f"送信日時: {msg.date or ''}",
            f"宛先: {msg.to or ''}",
        ]

        body = msg.body or getattr(msg, 'htmlBody', None) or ''
        if body:
            if HAS_LXML and '<' in body:
                body = html.fromstring(body).text_content()
            parts.append(f"\n--- 本文 ---\n{body.strip()}")

        return '\n'.join(parts)
    except Exception as e:
        return f"[ERROR] MSG読み取り失敗: {e}"


def extract_text_from_pptx(pptx_path: str) -> str:
    """PowerPoint(.pptx)からテキスト抽出"""
    if not HAS_PPTX:
        return "[ERROR] python-pptx がインストールされていません。\npip install python-pptx"

    try:
        prs = Presentation(pptx_path)
        all_text: list[str] = []
        for slide_num, slide in enumerate(prs.slides, 1):
            slide_texts: list[str] = []
            for shape in slide.shapes:
                if hasattr(shape, 'text') and shape.text.strip():
                    slide_texts.append(shape.text.strip())
                if hasattr(shape, 'has_table') and shape.has_table:
                    table = shape.table
                    for row in table.rows:
                        cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                        if cells:
                            slide_texts.append(' | '.join(cells))
            if slide_texts:
                all_text.append(f"--- スライド {slide_num} ---")
                all_text.extend(slide_texts)
        return '\n'.join(all_text)
    except Exception as e:
        return f"[ERROR] PPTX読み取り失敗: {e}"


def extract_text_from_rtf(rtf_path: str) -> str:
    """RTFファイルからテキスト抽出（striprtf優先 → textutil fallback）"""
    if HAS_RTF_LIB:
        try:
            with open(rtf_path, 'r', encoding='utf-8', errors='replace') as f:
                rtf_content = f.read()
            text = rtf_to_text(rtf_content).strip()
            if text:
                return text
        except Exception:
            pass

    # Fallback: macOS textutil
    import shutil
    import subprocess
    import tempfile
    if shutil.which('textutil'):
        try:
            with tempfile.NamedTemporaryFile(suffix='.txt', delete=False, mode='w') as tmp:
                tmp_path = tmp.name
            subprocess.run(['textutil', '-convert', 'txt', '-output', tmp_path, rtf_path],
                           capture_output=True, text=True, timeout=30)
            with open(tmp_path, 'r', encoding='utf-8', errors='replace') as f:
                text = f.read()
            os.unlink(tmp_path)
            if text.strip():
                return text.strip()
        except Exception:
            pass

    return f"[ERROR] RTF抽出失敗: {rtf_path}\npip install striprtf または textutil をインストール"


# ================================================================
# メイン分岐
# ================================================================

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
    elif file_type == 'HTML':
        return extract_text_from_html(file_path)
    elif file_type == 'CSV':
        return extract_text_from_csv(file_path)
    elif file_type == 'Email':
        ext = os.path.splitext(file_path)[1].lower()
        if ext == '.eml':
            return extract_text_from_eml(file_path)
        else:
            return extract_text_from_msg(file_path)
    elif file_type == 'PowerPoint':
        return extract_text_from_pptx(file_path)
    elif file_type == 'RTF':
        return extract_text_from_rtf(file_path)
    else:
        return f"[ERROR] 未対応のファイル形式です: {file_path}"


def main():
    parser = argparse.ArgumentParser(
        description='案件文書のテキスト抽出 (OCR対応)',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
対応フォーマット:
  PDF, PNG, JPG, JPEG, TIFF, BMP, DOC, DOCX, XLSX, XLS,
  TXT, MD, HTML, CSV, EML, MSG, PPTX, RTF

使用例:
  %(prog)s --input document.pdf --output output.txt
  %(prog)s --input image.png --lang jpn --output output.txt
  %(prog)s --metadata image.jpg
  %(prog)s --analyze-images ./images/
        """
    )
    parser.add_argument('--input', '-i', help='入力ファイルパス')
    parser.add_argument('--output', '-o', help='出力テキストファイルパス（省略時は標準出力）')
    parser.add_argument('--lang', '-l', default='jpn', help='OCR言語（デフォルト: jpn）')
    parser.add_argument('--ocr', action='store_true', help='PDFスキャン画像にOCRを試行')
    parser.add_argument('--metadata', help='画像メタデータをJSON表示')
    parser.add_argument('--analyze-images', help='画像一括分析（ディレクトリパス）')
    args = parser.parse_args()

    # Image metadata mode
    if args.metadata:
        meta = extract_image_metadata(args.metadata)
        print(json.dumps(meta, ensure_ascii=False, indent=2))
        return

    # Batch image analysis mode
    if args.analyze_images:
        result = batch_analyze_images(args.analyze_images, lang=args.lang)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    # Normal text extraction mode
    if not args.input:
        parser.print_help()
        return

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
