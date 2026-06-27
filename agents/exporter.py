#!/usr/bin/env python3
"""
案件情報エクスポートエージェント
抽出JSON・レビューレポート・アドバイス結果を統合しExcel出力する

使い方:
  python agents/exporter.py
  python agents/exporter.py --output output/excel/cases_export.xlsx
  python agents/exporter.py --json-dir output/json --review-dir output/review --advice-dir output/advice
"""

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    import pandas as pd  # type: ignore[import-untyped]
    HAS_PANDAS = True
except ImportError:
    HAS_PANDAS = False

try:
    from agents.analyst import compute_statistics
    HAS_ANALYST = True
except ImportError:
    HAS_ANALYST = False

try:
    from openpyxl import Workbook  # type: ignore[import-untyped]
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side  # type: ignore[import-untyped]
    from openpyxl.utils import get_column_letter  # type: ignore[import-untyped]
    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_json_files(directory: str) -> list[dict]:
    """JSONファイルを一括読み込み"""
    dir_path = PROJECT_ROOT / directory
    if not dir_path.exists():
        print(f"[WARN] ディレクトリが見つかりません: {dir_path}", file=sys.stderr)
        return []
    files = sorted(dir_path.glob('*.json'))
    results = []
    for f in files:
        try:
            with open(f, 'r', encoding='utf-8') as fp:
                data = json.load(fp)
                results.append(data)
        except Exception as e:
            print(f"[WARN] ファイル読み込み失敗: {f} - {e}", file=sys.stderr)
    print(f"[INFO] {directory}: {len(results)} ファイル読み込み", file=sys.stderr)
    return results


def build_case_rows(json_data: list[dict], review_data: list[dict], advice_data: list[dict]) -> list[dict]:
    """抽出JSON・レビュー・アドバイスをマージして行データを作成"""
    # レビュー・アドバイスを案件IDでインデックス化
    review_map = {}
    for r in review_data:
        cid = r.get('caseId', '')
        review_map[cid] = r

    advice_map = {}
    for a in advice_data:
        cid = a.get('caseId', '')
        advice_map[cid] = a

    rows = []
    for case in json_data:
        cid = case.get('caseId', '')
        review = review_map.get(cid, {})
        advice = advice_map.get(cid, {})

        # スキルをカンマ区切り文字列に
        req_skills = '; '.join([
            s.get('skill', '')
            for s in case.get('requiredSkills', []) if isinstance(s, dict)
        ])
        pref_skills = '; '.join([
            s.get('skill', '')
            for s in case.get('preferredSkills', []) if isinstance(s, dict)
        ])

        # 業種・職種を文字列に
        industry = case.get('industry') or {}
        category = case.get('category') or {}

        # アドバイスがあれば業種・職種を補完
        industry_primary = industry.get('primary', '不明')
        if industry.get('source') in ('unknown', 'advisor') and advice:
            suggestions = advice.get('industrySuggestions', [])
            if suggestions:
                industry_primary = f"{suggestions[0].get('primary', '不明')} (AI提案)"
                if not industry.get('primary') or industry.get('primary') == '不明':
                    industry_primary = suggestions[0].get('primary', '不明')

        category_primary = category.get('primary', '不明')
        if category.get('source') in ('unknown', 'advisor') and advice:
            suggestions = advice.get('categorySuggestions', [])
            if suggestions:
                category_primary = f"{suggestions[0].get('primary', '不明')} (AI提案)"
                if not category.get('primary') or category.get('primary') == '不明':
                    category_primary = suggestions[0].get('primary', '不明')

        # 給与表示
        salary = case.get('salary') or {}
        salary_str = ''
        if salary.get('min') and salary.get('max'):
            salary_str = f"{salary['min']:,}〜{salary['max']:,}{salary.get('period', '')}"
        elif salary.get('min'):
            salary_str = f"{salary['min']:,}〜{salary.get('period', '')}"

        # 勤務地
        location = case.get('location') or {}
        location_str = location.get('address', '') or location.get('city', '') or location.get('prefecture', '')

        # リモート情報
        remote = (case.get('remoteWork') or {}) or {}
        remote_allowed = remote.get('allowed', location.get('remoteAllowed', False))
        remote_str = '可' if remote_allowed else '不可'
        if remote.get('frequency'):
            remote_str += f" ({remote['frequency']})"

        # 元ファイル情報
        meta = case.get('processingMetadata') or {}
        source_file = meta.get('originalFileName', '不明')
        source_type = meta.get('originalFileType', '')
        extracted_at = meta.get('extractedAt', '')[:10] if meta.get('extractedAt') else ''

        # null安全な入れ子アクセス
        def _get_nested(obj, *keys):
            for k in keys:
                if obj is None or not isinstance(obj, dict):
                    return ''
                obj = obj.get(k)
            return obj or ''

        def _get_list(obj, key, join_str='; '):
            if obj is None:
                return ''
            items = obj.get(key, [])
            if not items:
                return ''
            return join_str.join(items)

        working_hours = case.get('workingHours') or {}
        wh_start = working_hours.get('startTime', '') if working_hours else ''
        wh_end = working_hours.get('endTime', '') if working_hours else ''
        working_hours_str = f"{wh_start}-{wh_end}" if wh_start or wh_end else ''

        row = {
            '案件ID': cid,
            'ファイル名(元)': source_file,
            'ファイル種別': source_type,
            '抽出日': extracted_at,
            '案件名': case.get('title', ''),
            '企業名': case.get('companyName', ''),
            '業種': industry_primary,
            '職種カテゴリ': category_primary,
            '勤務地': location_str,
            '給与': salary_str,
            'リモート': remote_str,
            '必要スキル': req_skills,
            '歓迎スキル': pref_skills,
            '募集人数': _get_nested(case.get('headcount'), 'min'),
            '業務内容': case.get('jobDescription', ''),
            '勤務時間': working_hours_str,
            '契約期間': _get_nested(case.get('contractPeriod'), 'notes'),
            '応募資格': _get_list(case.get('qualifications'), 'required'),
            '待遇福利厚生': _get_list(case.get('benefits'), 'other'),
            '抽出信頼度': case.get('confidence', ''),
            'レビュー評価': review.get('reviewResult', '未レビュー'),
            '備考': case.get('notes', ''),
            '元テキスト': case.get('originalText', ''),
        }
        rows.append(row)

    return rows


def build_review_rows(review_data: list[dict]) -> list[dict]:
    """レビューレポートの行データ"""
    rows = []
    for r in review_data:
        issues = []

        # 各チェック結果から問題を収集
        for check_key in ['completeness', 'accuracy', 'consistency', 'biasCheck']:
            check = r.get('checkResults', {}).get(check_key, {})
            if check.get('status') != 'OK':
                for issue in check.get('issues', []):
                    issues.append(f"[{check_key}] {issue}")

        detailed = []
        fb = r.get('fieldByFieldReview', {})
        if fb:
            for field, review_info in fb.items():
                if isinstance(review_info, dict) and review_info.get('status') != 'OK':
                    detailed.append(f"{field}: {review_info.get('comment', '')}")

        row = {
            '案件ID': r.get('caseId', ''),
            '総合評価': r.get('reviewResult', ''),
            '問題フィールド': '; '.join(detailed) or '-',
            '問題詳細': '; '.join(issues) or '-',
            '推奨アクション': '; '.join(r.get('recommendedActions', [])) or '-',
        }
        rows.append(row)
    return rows


def build_advice_rows(advice_data: list[dict]) -> list[dict]:
    """アドバイスサマリーの行データ"""
    rows = []
    for a in advice_data:
        cid = a.get('caseId', '')

        # 業種提案
        ind_suggestions = a.get('industrySuggestions', [])
        for idx, sug in enumerate(ind_suggestions):
            row = {
                '案件ID': cid,
                '提案対象': f"業種 (候補{idx+1})",
                'AI提案': f"{sug.get('primary', '')} {sug.get('subcategory', '')}",
                '確信度': sug.get('confidence', ''),
                '根拠': sug.get('rationale', ''),
                'エビデンス': '; '.join(sug.get('evidence', [])),
            }
            rows.append(row)

        # 職種提案
        cat_suggestions = a.get('categorySuggestions', [])
        for idx, sug in enumerate(cat_suggestions):
            row = {
                '案件ID': cid,
                '提案対象': f"職種 (候補{idx+1})",
                'AI提案': f"{sug.get('primary', '')} {sug.get('subcategory', '')}",
                '確信度': sug.get('confidence', ''),
                '根拠': sug.get('rationale', ''),
                'エビデンス': '; '.join(sug.get('evidence', [])),
            }
            rows.append(row)

        # 不明属性
        unclear = a.get('unclearAttributes', {})
        for field, reason in unclear.items():
            row = {
                '案件ID': cid,
                '提案対象': f"不明属性: {field}",
                'AI提案': '特定不可',
                '確信度': '',
                '根拠': reason,
                'エビデンス': '',
            }
            rows.append(row)

    return rows


def build_analysis_rows(stats: dict) -> list[dict]:
    """業種・職種分布・信頼度統計の行データ"""
    rows: list[dict] = []
    total = stats.get('totalCases', 0)
    if total == 0:
        return rows

    # 業種分布
    for ind, cnt in stats.get('industryDistribution', {}).items():
        pct = round(cnt / max(total, 1) * 100, 1)
        rows.append({'分析カテゴリ': '業種分布', '名称': ind, '件数': cnt, '割合': f"{pct}%"})
    # 職種分布
    for cat, cnt in stats.get('categoryDistribution', {}).items():
        pct = round(cnt / max(total, 1) * 100, 1)
        rows.append({'分析カテゴリ': '職種分布', '名称': cat, '件数': cnt, '割合': f"{pct}%"})
    # スキルTOP10
    for skill, cnt in list(stats.get('topSkills', {}).items())[:10]:
        rows.append({'分析カテゴリ': 'スキル頻度', '名称': skill, '件数': cnt, '割合': ''})
    return rows


def build_format_rows(stats: dict) -> list[dict]:
    """ファイル形式内訳・信頼度・リモート比率の行データ"""
    rows: list[dict] = []
    total = stats.get('totalCases', 0)
    if total == 0:
        return rows

    # ファイル形式
    for fmt, cnt in stats.get('formatBreakdown', {}).items():
        pct = round(cnt / max(total, 1) * 100, 1)
        rows.append({'指標': 'ファイル形式', '内訳': fmt, '値': str(cnt), '備考': f"{pct}%"})

    # 信頼度
    cs = stats.get('confidenceStats', {})
    rows.append({'指標': '平均信頼度', '内訳': '', '値': str(cs.get('avg', 0)), '備考': ''})
    rows.append({'指標': '信頼度範囲', '内訳': '', '値': f"{cs.get('min', 0)}〜{cs.get('max', 0)}", '備考': ''})

    # リモート
    rr = stats.get('remoteRatio', {})
    rows.append({'指標': 'リモート比率', '内訳': '可', '値': str(rr.get('remoteAllowed', 0)),
                 '備考': f"{rr.get('remotePercentage', 0)}%"})
    rows.append({'指標': 'リモート比率', '内訳': '不可', '値': str(total - rr.get('remoteAllowed', 0)),
                 '備考': f"{round((total - rr.get('remoteAllowed', 0)) / max(total, 1) * 100, 1)}%"})

    # レビュー分布
    for verdict, cnt in stats.get('reviewDistribution', {}).items():
        pct = round(cnt / max(total, 1) * 100, 1)
        rows.append({'指標': 'レビュー評価', '内訳': verdict, '値': str(cnt), '備考': f"{pct}%"})

    # 抽出推移
    for month, cnt in stats.get('extractionTimeline', {}).items():
        rows.append({'指標': '抽出推移', '内訳': month, '値': str(cnt), '備考': ''})

    return rows


def export_to_excel(case_rows: list[dict], review_rows: list[dict],
                    advice_rows: list[dict], output_path: str,
                    stats: dict | None = None):
    """5シートのExcelファイルを生成"""
    if not HAS_OPENPYXL:
        print("[ERROR] openpyxlが必要です: pip install openpyxl", file=sys.stderr)
        return

    wb = Workbook()

    # スタイル定義
    header_fill = PatternFill(start_color='4472C4', end_color='4472C4', fill_type='solid')
    header_font_white = Font(name='Yu Gothic UI', bold=True, size=11, color='FFFFFF')
    body_font = Font(name='Yu Gothic UI', size=10)
    thin_border = Border(
        left=Side(style='thin', color='D9D9D9'),
        right=Side(style='thin', color='D9D9D9'),
        top=Side(style='thin', color='D9D9D9'),
        bottom=Side(style='thin', color='D9D9D9')
    )

    def write_header(ws, headers: list[str]):
        for col, h in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=h)
            cell.font = header_font_white
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
            cell.border = thin_border

    def write_rows(ws, headers: list[str], data: list[dict]):
        for row_idx, row_data in enumerate(data, 2):
            for col_idx, h in enumerate(headers, 1):
                cell = ws.cell(row=row_idx, column=col_idx, value=row_data.get(h, ''))
                cell.font = body_font
                cell.border = thin_border
                cell.alignment = Alignment(vertical='top', wrap_text=True)

    # ===== シート1: 案件一覧 =====
    ws1 = wb.active
    ws1.title = "案件一覧"

    if case_rows:
        headers = list(case_rows[0].keys())
        write_header(ws1, headers)
        for row_idx, row_data in enumerate(case_rows, 2):
            for col_idx, header in enumerate(headers, 1):
                cell = ws1.cell(row=row_idx, column=col_idx, value=row_data.get(header, ''))
                cell.font = body_font
                cell.border = thin_border
                cell.alignment = Alignment(vertical='top', wrap_text=True)
                if header == 'レビュー評価':
                    if row_data[header] == 'PASS':
                        cell.fill = PatternFill(start_color='E2EFDA', end_color='E2EFDA', fill_type='solid')
                    elif row_data[header] == 'FAIL':
                        cell.fill = PatternFill(start_color='FCE4EC', end_color='FCE4EC', fill_type='solid')
                    elif row_data[header] == 'WARN':
                        cell.fill = PatternFill(start_color='FFF3CD', end_color='FFF3CD', fill_type='solid')

        col_widths = {
            '案件ID': 16, 'ファイル名(元)': 35, 'ファイル種別': 12, '抽出日': 12,
            '案件名': 35, '企業名': 25, '業種': 15, '職種カテゴリ': 15,
            '勤務地': 25, '給与': 20, 'リモート': 12, '必要スキル': 35, '歓迎スキル': 30,
            '募集人数': 10, '業務内容': 50, '勤務時間': 15, '契約期間': 15,
            '応募資格': 30, '待遇福利厚生': 25, '抽出信頼度': 12, 'レビュー評価': 12, '備考': 30, '元テキスト': 60
        }
        for col_idx, header in enumerate(headers, 1):
            ws1.column_dimensions[get_column_letter(col_idx)].width = col_widths.get(header, 15)
        ws1.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{len(case_rows)+1}"
        ws1.freeze_panes = 'A2'

    # ===== シート2: レビューレポート =====
    ws2 = wb.create_sheet("レビューレポート")
    if review_rows:
        headers2 = list(review_rows[0].keys())
        write_header(ws2, headers2)
        for row_idx, row_data in enumerate(review_rows, 2):
            for col_idx, header in enumerate(headers2, 1):
                cell = ws2.cell(row=row_idx, column=col_idx, value=row_data.get(header, ''))
                cell.font = body_font
                cell.border = thin_border
                cell.alignment = Alignment(vertical='top', wrap_text=True)
                if header == '総合評価':
                    if row_data[header] == 'PASS':
                        cell.fill = PatternFill(start_color='E2EFDA', end_color='E2EFDA', fill_type='solid')
                    elif row_data[header] == 'FAIL':
                        cell.fill = PatternFill(start_color='FCE4EC', end_color='FCE4EC', fill_type='solid')
                    elif row_data[header] == 'WARN':
                        cell.fill = PatternFill(start_color='FFF3CD', end_color='FFF3CD', fill_type='solid')
        for col_idx in range(1, len(headers2) + 1):
            ws2.column_dimensions[get_column_letter(col_idx)].width = 25

    # ===== シート3: アドバイスサマリー =====
    ws3 = wb.create_sheet("アドバイスサマリー")
    if advice_rows:
        headers3 = list(advice_rows[0].keys())
        orange_fill = PatternFill(start_color='ED7D31', end_color='ED7D31', fill_type='solid')
        for col, header in enumerate(headers3, 1):
            cell = ws3.cell(row=1, column=col, value=header)
            cell.font = header_font_white
            cell.fill = orange_fill
            cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
            cell.border = thin_border
        for row_idx, row_data in enumerate(advice_rows, 2):
            for col_idx, header in enumerate(headers3, 1):
                cell = ws3.cell(row=row_idx, column=col_idx, value=row_data.get(header, ''))
                cell.font = body_font
                cell.border = thin_border
                cell.alignment = Alignment(vertical='top', wrap_text=True)
        for col_idx in range(1, len(headers3) + 1):
            ws3.column_dimensions[get_column_letter(col_idx)].width = 25

    # ===== シート4: 分析統計 =====
    if stats:
        ws4 = wb.create_sheet("分析統計")
        analysis_rows = build_analysis_rows(stats)
        if analysis_rows:
            headers4 = list(analysis_rows[0].keys())
            write_header(ws4, headers4)
            write_rows(ws4, headers4, analysis_rows)
            ws4.column_dimensions['A'].width = 16
            ws4.column_dimensions['B'].width = 30
            ws4.column_dimensions['C'].width = 10
            ws4.column_dimensions['D'].width = 10
            ws4.freeze_panes = 'A2'

        # ===== シート5: ファイル分析 =====
        ws5 = wb.create_sheet("ファイル分析")
        format_rows = build_format_rows(stats)
        if format_rows:
            headers5 = list(format_rows[0].keys())
            write_header(ws5, headers5)
            write_rows(ws5, headers5, format_rows)
            ws5.column_dimensions['A'].width = 16
            ws5.column_dimensions['B'].width = 16
            ws5.column_dimensions['C'].width = 12
            ws5.column_dimensions['D'].width = 12
            ws5.freeze_panes = 'A2'

    # ファイル保存
    wb.save(output_path)
    print(f"[OK] Excel出力完了: {output_path} ({wb.sheetnames})", file=sys.stderr)


def export_to_json_all(case_rows: list[dict], review_rows: list[dict],
                       advice_rows: list[dict], output_dir: str,
                       stats: dict | None = None):
    """統合データをJSONで出力"""
    out_path = PROJECT_ROOT / output_dir
    os.makedirs(out_path, exist_ok=True)

    consolidated: dict = {
        'exportDate': datetime.now().isoformat(),
        'totalCases': len(case_rows),
        'summary': {
            'total': len(case_rows),
            'reviewed': len([r for r in review_rows if r.get('総合評価')]),
            'passCount': len([r for r in review_rows if r.get('総合評価') == 'PASS']),
            'warnCount': len([r for r in review_rows if r.get('総合評価') == 'WARN']),
            'failCount': len([r for r in review_rows if r.get('総合評価') == 'FAIL']),
        },
        'cases': case_rows,
        'reviews': review_rows,
        'advice': advice_rows,
    }

    if stats:
        consolidated['analysis'] = stats

    json_path = out_path / 'consolidated_data.json'
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(consolidated, f, ensure_ascii=False, indent=2)
    print(f"[OK] JSON出力完了: {json_path}", file=sys.stderr)

    return consolidated


def main():
    parser = argparse.ArgumentParser(description='案件エクスポートエージェント')
    parser.add_argument('--output', '-o', default='output/excel/cases_summary.xlsx',
                       help='出力Excelファイル')
    parser.add_argument('--json-dir', default='output/json', help='抽出JSONディレクトリ')
    parser.add_argument('--review-dir', default='output/review', help='レビューディレクトリ')
    parser.add_argument('--advice-dir', default='output/advice', help='アドバイスディレクトリ')
    parser.add_argument('--output-json-dir', default='output/consolidated', help='統合JSON出力先')
    parser.add_argument('--no-excel', action='store_true', help='Excel出力をスキップ')
    parser.add_argument('--no-json', action='store_true', help='統合JSON出力をスキップ')
    args = parser.parse_args()

    # データ読み込み
    print("[INFO] データ読み込み...", file=sys.stderr)
    json_data = load_json_files(args.json_dir)
    review_data = load_json_files(args.review_dir)
    advice_data = load_json_files(args.advice_dir)

    if not json_data:
        print("[ERROR] 抽出JSONが見つかりません", file=sys.stderr)
        sys.exit(1)

    # 行データ作成
    print("[INFO] データ整形...", file=sys.stderr)
    case_rows = build_case_rows(json_data, review_data, advice_data)
    review_rows = build_review_rows(review_data)
    advice_rows = build_advice_rows(advice_data)

    # 分析統計
    stats: dict | None = None
    if HAS_ANALYST:
        print("[INFO] 分析統計計算中...", file=sys.stderr)
        try:
            stats = compute_statistics(json_data)
        except Exception as e:
            print(f"[WARN] 分析統計計算失敗: {e}", file=sys.stderr)

    # Excel出力
    if not args.no_excel:
        output_path = PROJECT_ROOT / args.output
        os.makedirs(output_path.parent, exist_ok=True)
        export_to_excel(case_rows, review_rows, advice_rows, str(output_path), stats)

    # JSON出力
    if not args.no_json:
        export_to_json_all(case_rows, review_rows, advice_rows, args.output_json_dir, stats)

    print(f"\n{'='*50}", file=sys.stderr)
    print(f"[SUMMARY]", file=sys.stderr)
    print(f"  案件数: {len(json_data)}", file=sys.stderr)
    print(f"  レビュー数: {len(review_data)}", file=sys.stderr)
    print(f"  アドバイス数: {len(advice_data)}", file=sys.stderr)
    if not args.no_excel:
        print(f"  Excel: {PROJECT_ROOT / args.output}", file=sys.stderr)
    if not args.no_json:
        print(f"  JSON統合: {PROJECT_ROOT / args.output_json_dir / 'consolidated_data.json'}", file=sys.stderr)
    print(f"{'='*50}", file=sys.stderr)


if __name__ == '__main__':
    main()
