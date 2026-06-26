#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
案件抽出システム ドキュメント→Excel 変換スクリプト
docs/*.md の全ドキュメントを日本ユーザー向けExcel形式に変換する

使い方:
  python scripts/docs_to_excel.py
  python scripts/docs_to_excel.py --dir docs/ --output docs/excel/
"""

import argparse
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

try:
    from openpyxl import Workbook  # type: ignore[import-untyped]
    from openpyxl.styles import (  # type: ignore[import-untyped]
        Font, PatternFill, Alignment, Border, Side, NamedStyle, numbers
    )
    from openpyxl.utils import get_column_letter  # type: ignore[import-untyped]
    from openpyxl.worksheet.page import PageMargins  # type: ignore[import-untyped]
    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False
    print("[ERROR] openpyxl が必要です: pip install openpyxl", file=sys.stderr)
    sys.exit(1)


# ================================================================
# スタイル定義（日本ユーザー向け）
# ================================================================

FONT_JAPANESE = 'Yu Gothic UI'
FONT_MONO = 'Consolas'

# カラーパレット
COLOR_HEADER = '1F4E79'       # 濃紺ヘッダー
COLOR_HEADER_TEXT = 'FFFFFF'  # 白文字
COLOR_TITLE_BG = 'D6E4F0'    # タイトル行薄青
COLOR_ODD_ROW = 'F2F7FB'     # 奇数行薄青
COLOR_SUBHEADER = '4472C4'   # サブヘッダー青
COLOR_ACCENT = 'ED7D31'      # アクセント橙
COLOR_GREEN = 'E2EFDA'      # PASS緑
COLOR_YELLOW = 'FFF3CD'     # WARN黄
COLOR_RED = 'FCE4EC'        # FAIL赤
COLOR_WHITE = 'FFFFFF'

# 罫線
THIN_BORDER = Border(
    left=Side(style='thin', color='B0B0B0'),
    right=Side(style='thin', color='B0B0B0'),
    top=Side(style='thin', color='B0B0B0'),
    bottom=Side(style='thin', color='B0B0B0'),
)

HEADER_BORDER = Border(
    left=Side(style='thin', color='1F4E79'),
    right=Side(style='thin', color='1F4E79'),
    top=Side(style='thin', color='1F4E79'),
    bottom=Side(style='medium', color='1F4E79'),
)


def jp_font(bold=False, size=10, color='333333'):
    """日本語フォント定義"""
    return Font(name=FONT_JAPANESE, bold=bold, size=size, color=color)


def header_fill():
    return PatternFill(start_color=COLOR_HEADER, end_color=COLOR_HEADER, fill_type='solid')


def odd_fill():
    return PatternFill(start_color=COLOR_ODD_ROW, end_color=COLOR_ODD_ROW, fill_type='solid')


def title_fill():
    return PatternFill(start_color=COLOR_TITLE_BG, end_color=COLOR_TITLE_BG, fill_type='solid')


def wrap_align(horizontal='left', vertical='top'):
    return Alignment(horizontal=horizontal, vertical=vertical, wrap_text=True)


def center_align():
    return Alignment(horizontal='center', vertical='center', wrap_text=True)


# ================================================================
# MD → テーブル抽出 & Excel生成
# ================================================================

def parse_markdown_tables(md_text: str) -> list[dict]:
    """
    Markdownからテーブルとセクション情報を抽出する

    Returns:
        list of {section, level, headers, rows, caption}
    """
    lines = md_text.split('\n')
    tables = []
    current_section = '概要'
    current_level = 1

    i = 0
    while i < len(lines):
        line = lines[i]

        # セクション見出し
        heading_match = re.match(r'^(#{1,6})\s+(.+)$', line)
        if heading_match:
            current_level = len(heading_match.group(1))
            current_section = heading_match.group(2).strip()
            # セクション番号を除去したclean nameも保持
            clean_name = re.sub(r'^[\d.]+[\s　]*', '', current_section)
            i += 1
            continue

        # テーブル検出（| で始まる行）
        if line.strip().startswith('|') and line.strip().endswith('|'):
            # ヘッダー行
            header_line = line.strip()
            i += 1

            # セパレーター行（|---|---|）
            if i < len(lines) and re.match(r'^\|[\s\-:]+\|', lines[i].strip()):
                i += 1
            else:
                continue

            # ヘッダー解析
            headers = [h.strip() for h in header_line.split('|')[1:-1]]

            # データ行
            rows = []
            while i < len(lines):
                data_line = lines[i].strip()
                if not data_line.startswith('|') or not data_line.endswith('|'):
                    break
                cells = [c.strip() for c in data_line.split('|')[1:-1]]
                if cells:
                    rows.append(cells)
                i += 1

            if headers and rows:
                # 次のセクションまたは空行までキャプションを探す
                caption = ''
                if i < len(lines):
                    next_line = lines[i].strip()
                    if next_line and not next_line.startswith('#') and not next_line.startswith('|'):
                        caption = next_line[:100]

                tables.append({
                    'section': clean_name if clean_name else current_section,
                    'level': current_level,
                    'headers': headers,
                    'rows': rows,
                    'caption': caption,
                })
            continue

        i += 1

    return tables


def extract_meta_from_md(md_text: str) -> dict:
    """文書メタデータを抽出"""
    meta = {
        'title': '',
        'doc_number': '',
        'version': '',
        'date': '',
        'author': '',
    }

    lines = md_text.split('\n')

    # 2番目の#見出しを文書タイトルとして採用
    # 1番目は共通システム名、2番目が個別文書名
    headings = []
    for line in lines:
        m = re.match(r'^(#{2,3})\s+(.+)$', line)
        if m:
            headings.append(m.group(2).strip())

    if headings:
        meta['title'] = headings[0]
    else:
        # fallback: 最初の#見出し
        title_match = re.search(r'^#\s+(.+)$', md_text, re.MULTILINE)
        if title_match:
            meta['title'] = title_match.group(1).strip()

    # 文書番号・バージョン・作成日・作成者
    patterns = {
        'doc_number': r'文書番号[：:]\s*(\S+)',
        'version': r'バージョン[：:]\s*([\d.]+)',
        'date': r'作成日[：:]\s*([\d\-]+)',
        'author': r'作成者[：:]\s*(.+)',
    }
    for key, pattern in patterns.items():
        m = re.search(pattern, md_text)
        if m:
            meta[key] = m.group(1).strip()

    return meta


def estimate_col_width_jp(text: str) -> float:
    """日本語文字を考慮した列幅計算（英字1=1, 日本語=2）"""
    width = 0.0
    for ch in text:
        if ord(ch) > 0x2E80:  # CJK系
            width += 2.2
        elif ch in (' ', '　'):
            width += 1
        else:
            width += 1.1
    return min(max(width + 2, 8), 60)


def setup_sheet_style(ws, orientation='landscape'):
    """シートの印刷設定（A4縦/横）"""
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.orientation = orientation
    ws.page_margins = PageMargins(
        left=0.5, right=0.5, top=0.6, bottom=0.6,
        header=0.3, footer=0.3
    )
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    return ws


def write_title_block(ws, meta: dict, start_row=1):
    """タイトルブロックを書き込む"""
    # 文書番号・バージョン（右上）
    if meta.get('doc_number'):
        ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=8)
        ws.cell(row=1, column=1, value=meta['doc_number']).font = jp_font(bold=True, size=14, color=COLOR_HEADER)
        ws.cell(row=1, column=1).alignment = Alignment(horizontal='left', vertical='center')
        ws.row_dimensions[1].height = 30

    # システム名
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=8)
    cell = ws.cell(row=2, column=1, value='案件情報抽出・レビュー・エクスポートシステム')
    cell.font = jp_font(bold=False, size=11, color='666666')
    cell.alignment = Alignment(horizontal='left', vertical='center')
    ws.row_dimensions[2].height = 22

    # タイトル
    title = meta.get('title', '')
    ws.merge_cells(start_row=3, start_column=1, end_row=3, end_column=8)
    cell = ws.cell(row=3, column=1, value=title)
    cell.font = jp_font(bold=True, size=16, color=COLOR_HEADER)
    cell.alignment = Alignment(horizontal='left', vertical='center')
    cell.fill = PatternFill(start_color=COLOR_TITLE_BG, end_color=COLOR_TITLE_BG, fill_type='solid')
    ws.row_dimensions[3].height = 36

    # メタ情報行
    meta_row = 4
    meta_info = []
    if meta.get('version'):
        meta_info.append(f"バージョン: {meta['version']}")
    if meta.get('date'):
        meta_info.append(f"作成日: {meta['date']}")
    if meta.get('author'):
        meta_info.append(f"作成者: {meta['author']}")

    ws.merge_cells(start_row=meta_row, start_column=1, end_row=meta_row, end_column=8)
    cell = ws.cell(row=meta_row, column=1, value='  |  '.join(meta_info))
    cell.font = jp_font(bold=False, size=9, color='888888')
    cell.alignment = Alignment(horizontal='left', vertical='center')
    ws.row_dimensions[meta_row].height = 20

    return meta_row + 1  # 次の行番号


def write_revision_history(ws, start_row: int, md_text: str) -> int:
    """改訂履歴テーブルを書き込む"""
    # 改訂履歴セクションを探す
    history_section = re.search(
        r'## 改訂履歴\n\n(.*?)(?=\n## )', md_text, re.DOTALL
    )

    if not history_section:
        return start_row

    # セクション見出し
    ws.merge_cells(start_row=start_row, start_column=1, end_row=start_row, end_column=8)
    cell = ws.cell(row=start_row, column=1, value='改訂履歴')
    cell.font = jp_font(bold=True, size=11, color=COLOR_HEADER)
    cell.fill = PatternFill(start_color=COLOR_TITLE_BG, end_color=COLOR_TITLE_BG, fill_type='solid')
    ws.row_dimensions[start_row].height = 24
    start_row += 1

    # 改訂履歴テーブルをパース
    history_text = history_section.group(1)
    lines = [l.strip() for l in history_text.split('\n') if l.strip()]

    # テーブル行を探す
    headers = ['版', '日付', '変更内容', '作成者']
    for col, h in enumerate(headers, 1):
        cell = ws.cell(row=start_row, column=col, value=h)
        cell.font = jp_font(bold=True, size=9, color=COLOR_HEADER_TEXT)
        cell.fill = header_fill()
        cell.alignment = center_align()
        cell.border = HEADER_BORDER
    ws.row_dimensions[start_row].height = 22
    start_row += 1

    for line in lines:
        if line.startswith('|'):
            cells = [c.strip() for c in line.split('|')[1:-1]]
            if len(cells) >= 4:
                for col, val in enumerate(cells[:4], 1):
                    cell = ws.cell(row=start_row, column=col, value=val.strip())
                    cell.font = jp_font(size=9)
                    cell.alignment = wrap_align()
                    cell.border = THIN_BORDER
                ws.row_dimensions[start_row].height = max(18, 14 * (len(cells[2]) // 50 + 1) if len(cells) > 2 else 18)
                start_row += 1

    # 列幅
    ws.column_dimensions['A'].width = 8
    ws.column_dimensions['B'].width = 14
    ws.column_dimensions['C'].width = 45
    ws.column_dimensions['D'].width = 15

    return start_row + 1


def write_table_to_sheet(ws, start_row: int, table: dict) -> int:
    """1つのテーブルをシートに書き込む"""
    headers = table['headers']
    rows = table['rows']
    section = table['section']
    caption = table['caption']

    if not headers or not rows:
        return start_row

    # セクション見出し
    ws.merge_cells(start_row=start_row, start_column=1,
                   end_row=start_row, end_column=len(headers))
    cell = ws.cell(row=start_row, column=1, value=section)
    cell.font = jp_font(bold=True, size=11, color='FFFFFF')
    cell.fill = PatternFill(
        start_color=COLOR_SUBHEADER, end_color=COLOR_SUBHEADER, fill_type='solid'
    )
    cell.alignment = Alignment(horizontal='left', vertical='center')
    ws.row_dimensions[start_row].height = 26
    start_row += 1

    # ヘッダー行
    for col, h in enumerate(headers, 1):
        cell = ws.cell(row=start_row, column=col, value=h)
        cell.font = jp_font(bold=True, size=9, color=COLOR_HEADER_TEXT)
        cell.fill = header_fill()
        cell.alignment = center_align()
        cell.border = HEADER_BORDER
    ws.row_dimensions[start_row].height = 24
    start_row += 1

    # データ行
    for idx, row_data in enumerate(rows):
        for col, val in enumerate(row_data, 1):
            if col > len(headers):
                break
            cell = ws.cell(row=start_row, column=col, value=val)
            cell.font = jp_font(size=9)
            cell.alignment = wrap_align()
            cell.border = THIN_BORDER

            # 奇数行背景色
            if idx % 2 == 1:
                cell.fill = odd_fill()

        ws.row_dimensions[start_row].height = max(20, min(120, 16 * max(
            (len(str(c)) // 40 + 1) for c in row_data[:len(headers)]
        )))
        start_row += 1

    # キャプション
    if caption:
        ws.merge_cells(start_row=start_row, start_column=1,
                       end_row=start_row, end_column=len(headers))
        cell = ws.cell(row=start_row, column=1, value=caption)
        cell.font = jp_font(size=8, color='888888')
        cell.alignment = Alignment(horizontal='left', vertical='center')
        ws.row_dimensions[start_row].height = 18
        start_row += 1

    # 列幅自動調整
    for col, h in enumerate(headers, 1):
        max_width = estimate_col_width_jp(h)
        for row_data in rows:
            if col <= len(row_data):
                w = estimate_col_width_jp(str(row_data[col - 1]))
                if w > max_width:
                    max_width = w
        ws.column_dimensions[get_column_letter(col)].width = min(max_width, 60)

    return start_row + 1  # 空行


def write_free_text_section(ws, start_row: int, title: str, content_lines: list, col_count: int = 8) -> int:
    """フリーテキストセクションを書き込む"""
    # セクション見出し
    ws.merge_cells(start_row=start_row, start_column=1,
                   end_row=start_row, end_column=col_count)
    cell = ws.cell(row=start_row, column=1, value=title)
    cell.font = jp_font(bold=True, size=11, color='FFFFFF')
    cell.fill = PatternFill(
        start_color=COLOR_ACCENT, end_color=COLOR_ACCENT, fill_type='solid'
    )
    cell.alignment = Alignment(horizontal='left', vertical='center')
    ws.row_dimensions[start_row].height = 26
    start_row += 1

    # コンテンツ
    for line in content_lines:
        ws.merge_cells(start_row=start_row, start_column=1,
                       end_row=start_row, end_column=col_count)
        cell = ws.cell(row=start_row, column=1, value=line)
        cell.font = jp_font(size=9)
        cell.alignment = wrap_align()
        cell.border = THIN_BORDER
        ws.row_dimensions[start_row].height = max(18, 16 * (len(line) // 80 + 1))
        start_row += 1

    return start_row + 1


def generate_document_excel(md_path: str, output_path: str):
    """1つのMD文書をExcelに変換"""
    with open(md_path, 'r', encoding='utf-8') as f:
        md_text = f.read()

    meta = extract_meta_from_md(md_text)
    tables = parse_markdown_tables(md_text)

    # 文書名からシート名に使う部分を抽出
    filename = Path(md_path).stem
    sheet_name = filename[3:] if filename[:2].isdigit() else filename
    sheet_name = sheet_name[:31]  # Excel制限31文字

    wb = Workbook()
    ws = wb.active
    ws.title = sheet_name

    # スタイル設定
    setup_sheet_style(ws, 'landscape' if len(md_text) > 3000 else 'portrait')
    ws.freeze_panes = 'A2'

    # 記述言語
    ws.sheet_view.showGridLines = True

    row = 1
    row = write_title_block(ws, meta, row)
    row = write_revision_history(ws, row, md_text)

    # 残りのテーブルを書き込み
    for table in tables:
        row = write_table_to_sheet(ws, row, table)

    # 目次を最初の列に追加（必要に応じて）
    # シート名に日付を付与
    today = datetime.now().strftime('%Y%m%d')

    # フッター
    ws.oddFooter.center.text = f"&8{meta.get('doc_number', '')} / &P / &N"
    ws.oddFooter.right.text = f"&8{datetime.now().strftime('%Y/%m/%d')}"

    # 保存
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    wb.save(output_path)
    print(f"[OK] {output_path}")

    return output_path


# ================================================================
# インデックスExcel（全ドキュメント一覧）
# ================================================================

def generate_index_excel(doc_files: list, output_path: str):
    """全ドキュメント一覧のインデックスExcelを生成"""
    wb = Workbook()
    ws = wb.active
    ws.title = 'ドキュメント一覧'
    setup_sheet_style(ws, 'portrait')
    ws.freeze_panes = 'A2'

    # タイトル
    ws.merge_cells('A1:F1')
    cell = ws.cell(row=1, column=1, value='案件抽出・レビューシステム  ドキュメント一覧')
    cell.font = jp_font(bold=True, size=16, color=COLOR_HEADER)
    cell.alignment = Alignment(horizontal='left', vertical='center')
    cell.fill = title_fill()
    ws.row_dimensions[1].height = 40

    ws.merge_cells('A2:F2')
    cell = ws.cell(row=2, column=1, value=f"作成日: {datetime.now().strftime('%Y-%m-%d')}   |   全 {len(doc_files)} ファイル")
    cell.font = jp_font(size=9, color='888888')
    cell.alignment = Alignment(horizontal='left', vertical='center')
    ws.row_dimensions[2].height = 20

    # ヘッダー
    headers = ['No.', '文書番号', '文書名', 'バージョン', 'ファイル名', '状態']
    for col, h in enumerate(headers, 1):
        cell = ws.cell(row=3, column=col, value=h)
        cell.font = jp_font(bold=True, size=10, color=COLOR_HEADER_TEXT)
        cell.fill = header_fill()
        cell.alignment = center_align()
        cell.border = HEADER_BORDER
    ws.row_dimensions[3].height = 24

    # データ
    for idx, doc in enumerate(doc_files, 1):
        meta = doc.get('meta', {})
        row_data = [
            idx,
            meta.get('doc_number', ''),
            meta.get('title', doc['filename']),
            meta.get('version', ''),
            doc['filename'],
            '✅ 完了',
        ]
        for col, val in enumerate(row_data, 1):
            cell = ws.cell(row=idx + 3, column=col, value=val)
            cell.font = jp_font(size=9)
            cell.alignment = wrap_align()
            cell.border = THIN_BORDER
            if idx % 2 == 0:
                cell.fill = odd_fill()

        # 状態セルの色分け
        status_cell = ws.cell(row=idx + 3, column=6)
        status_cell.fill = PatternFill(
            start_color=COLOR_GREEN, end_color=COLOR_GREEN, fill_type='solid'
        )

        ws.row_dimensions[idx + 3].height = 22

    # 列幅
    col_widths = [6, 12, 45, 10, 25, 12]
    for col, w in enumerate(col_widths, 1):
        ws.column_dimensions[get_column_letter(col)].width = w

    wb.save(output_path)
    print(f"[OK] {output_path}")


# ================================================================
# メイン処理
# ================================================================

def main():
    parser = argparse.ArgumentParser(description='ドキュメント→Excel変換')
    parser.add_argument('--dir', default='docs/', help='MDファイルのディレクトリ')
    parser.add_argument('--output', default='docs/excel/', help='出力先ディレクトリ')
    parser.add_argument('--single', help='単一ファイルを変換（テスト用）')
    args = parser.parse_args()

    docs_dir = Path(args.dir)
    output_dir = Path(args.output)
    os.makedirs(output_dir, exist_ok=True)

    if args.single:
        # 単一変換
        md_path = Path(args.single)
        if md_path.exists():
            out_name = md_path.stem + '.xlsx'
            generate_document_excel(str(md_path), str(output_dir / out_name))
        return

    # 全MDファイルを取得（番号順にソート）
    md_files = sorted(docs_dir.glob('*.md'))
    md_files = [f for f in md_files if f.stem != 'CLAUDE']  # CLAUDE.md 除外

    if not md_files:
        print(f"[ERROR] {docs_dir} にMDファイルが見つかりません", file=sys.stderr)
        return

    doc_list = []
    for md_file in md_files:
        try:
            out_name = md_file.stem + '.xlsx'
            output_path = output_dir / out_name

            # メタデータ読み込み
            with open(md_file, 'r', encoding='utf-8') as f:
                md_text = f.read()
            meta = extract_meta_from_md(md_text)

            # Excel生成
            generate_document_excel(str(md_file), str(output_path))

            doc_list.append({
                'filename': md_file.name,
                'meta': meta,
            })
        except Exception as e:
            print(f"[ERROR] {md_file.name}: {e}", file=sys.stderr)

    # インデックスExcel生成
    index_path = output_dir / '_index.xlsx'
    generate_index_excel(doc_list, str(index_path))

    # サマリー表示
    print(f"\n{'='*50}")
    print(f"[SUMMARY] {len(doc_list)} ファイルを変換")
    print(f"[OUTPUT] {output_dir.resolve()}")
    print(f"[INDEX]  {index_path}")

    for d in doc_list:
        meta = d['meta']
        print(f"  {meta.get('doc_number', '---'):8s}  {meta.get('title', d['filename']):30s}")


if __name__ == '__main__':
    main()
