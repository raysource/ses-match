#!/usr/bin/env python3
"""
案件分析エージェント - 全案件の横断統計・トレンド分析
抽出JSONを入力とし、統計レポートをJSON出力する

使い方:
  python agents/analyst.py --json-dir output/json/ --output output/analysis/analysis_report.json
"""

import argparse
import json
import os
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_json_files(directory: str) -> list[dict]:
    """JSONファイルを一括読み込み"""
    dir_path = PROJECT_ROOT / directory
    if not dir_path.exists():
        print(f"[WARN] ディレクトリが見つかりません: {dir_path}", file=sys.stderr)
        return []
    files = sorted(dir_path.glob('*.json'))
    results: list[dict] = []
    for f in files:
        try:
            with open(f, 'r', encoding='utf-8') as fp:
                data = json.load(fp)
                results.append(data)
        except Exception as e:
            print(f"[WARN] 読み込み失敗: {f} - {e}", file=sys.stderr)
    print(f"[INFO] {directory}: {len(results)} ファイル読み込み", file=sys.stderr)
    return results


def compute_statistics(cases: list[dict]) -> dict:
    """全案件の統計情報を計算"""
    total = len(cases)
    if total == 0:
        return {'totalCases': 0, 'message': '分析対象データがありません'}

    # 業種分布
    industry_counter: Counter[str] = Counter()
    for c in cases:
        ind = c.get('industry', {})
        if isinstance(ind, dict):
            industry_counter[ind.get('primary', '不明')] += 1

    # 職種分布
    category_counter: Counter[str] = Counter()
    for c in cases:
        cat = c.get('category', {})
        if isinstance(cat, dict):
            category_counter[cat.get('primary', '不明')] += 1

    # スキル集計（必須 + 歓迎）
    all_skills: Counter[str] = Counter()
    for c in cases:
        for sk in c.get('requiredSkills', []) + c.get('preferredSkills', []):
            if isinstance(sk, dict) and sk.get('skill'):
                all_skills[sk['skill']] += 1

    # 給与統計
    salaries: list[dict] = []
    for c in cases:
        sal = c.get('salary', {})
        if isinstance(sal, dict):
            min_v = sal.get('min')
            max_v = sal.get('max')
            period = sal.get('period', '不明')
            if min_v is not None and max_v is not None:
                salaries.append({
                    'min': float(min_v), 'max': float(max_v),
                    'avg': (float(min_v) + float(max_v)) / 2,
                    'period': period,
                })

    # リモートワーク比率
    remote_count = sum(
        1 for c in cases
        if isinstance(c.get('remoteWork'), dict) and c.get('remoteWork', {}).get('allowed')
    )

    # 信頼度統計
    confidence_values = [float(c.get('confidence', 0) or 0) for c in cases]

    # ファイル形式分布
    format_counter: Counter[str] = Counter()
    for c in cases:
        meta = c.get('processingMetadata', {})
        ext = meta.get('originalFileType', '不明')
        format_counter[ext] += 1

    # 抽出時期分布（月別）
    monthly_counter: Counter[str] = Counter()
    for c in cases:
        meta = c.get('processingMetadata', {})
        extracted_at = meta.get('extractedAt', '')
        if extracted_at and len(extracted_at) >= 7:
            monthly_counter[extracted_at[:7]] += 1

    # レビュー結果分布
    review_dir = PROJECT_ROOT / 'output' / 'review'
    review_counter: Counter[str] = Counter()
    if review_dir.exists():
        for c in cases:
            cid = c.get('caseId', '')
            review_file = review_dir / f"{cid}_review.json"
            if review_file.exists():
                try:
                    with open(review_file, 'r', encoding='utf-8') as f:
                        review = json.load(f)
                    review_counter[review.get('reviewResult', 'UNKNOWN')] += 1
                except Exception:
                    review_counter['UNKNOWN'] += 1
            else:
                review_counter['未レビュー'] += 1

    return {
        'totalCases': total,
        'generatedAt': datetime.now().isoformat(),
        'industryDistribution': dict(industry_counter.most_common()),
        'categoryDistribution': dict(category_counter.most_common()),
        'topSkills': dict(all_skills.most_common(20)),
        'salaryStats': {
            'totalListed': len(salaries),
            'avgMin': round(sum(s['min'] for s in salaries) / len(salaries)) if salaries else 0,
            'avgMax': round(sum(s['max'] for s in salaries) / len(salaries)) if salaries else 0,
            'avgAvg': round(sum(s['avg'] for s in salaries) / len(salaries)) if salaries else 0,
            'byPeriod': {},
        },
        'remoteRatio': {
            'total': total,
            'remoteAllowed': remote_count,
            'remotePercentage': round(remote_count / total * 100, 1) if total > 0 else 0,
        },
        'confidenceStats': {
            'avg': round(sum(confidence_values) / len(confidence_values), 2) if confidence_values else 0,
            'min': min(confidence_values) if confidence_values else 0,
            'max': max(confidence_values) if confidence_values else 0,
        },
        'reviewDistribution': dict(review_counter.most_common()),
        'formatBreakdown': dict(format_counter.most_common()),
        'extractionTimeline': dict(sorted(monthly_counter.items())),
    }


def main():
    parser = argparse.ArgumentParser(description='全案件横断分析')
    parser.add_argument('--json-dir', default='output/json', help='抽出JSONディレクトリ')
    parser.add_argument('--output', default='output/analysis/analysis_report.json',
                        help='出力JSONパス')
    args = parser.parse_args()

    print("[INFO] 分析データ読み込み...", file=sys.stderr)
    cases = load_json_files(args.json_dir)

    if not cases:
        print("[ERROR] 抽出JSONが見つかりません", file=sys.stderr)
        sys.exit(1)

    print("[INFO] 統計計算中...", file=sys.stderr)
    stats = compute_statistics(cases)

    # 出力
    output_path = PROJECT_ROOT / args.output
    os.makedirs(output_path.parent, exist_ok=True)
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)
    print(f"[OK] 分析レポート保存: {output_path}", file=sys.stderr)

    # サマリー表示
    print(f"\n{'='*50}", file=sys.stderr)
    print(f"[SUMMARY] 分析完了: {stats['totalCases']} 件", file=sys.stderr)
    print(f"  業種カテゴリ: {len(stats.get('industryDistribution', {}))} 種", file=sys.stderr)
    print(f"  職種カテゴリ: {len(stats.get('categoryDistribution', {}))} 種", file=sys.stderr)
    print(f"  トップスキル: {list(stats.get('topSkills', {}).keys())[:3]}", file=sys.stderr)
    print(f"  平均信頼度: {stats.get('confidenceStats', {}).get('avg', '-')}", file=sys.stderr)
    print(f"  リモート比率: {stats.get('remoteRatio', {}).get('remotePercentage', 0)}%", file=sys.stderr)
    print(f"{'='*50}", file=sys.stderr)


if __name__ == '__main__':
    main()
