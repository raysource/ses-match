# ses-match

案件情報抽出・レビュー・エクスポートシステム

```bash
# クイックスタート
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-...
bash scripts/run_pipeline.sh input/
```

## ドキュメント一覧

`docs/` ディレクトリに全ドキュメントを格納しています。

### 要求・設計
- [PRD](docs/PRD.md) — 製品要件定義書
- [要件定義書](docs/01_requirements.md) — REQ-001
- [基本設計書](docs/02_architecture.md) — ARC-001
- [詳細設計書](docs/03_detailed_design.md) — DET-001

### データ・API
- [データモデル定義書](docs/04_database_schema.md) — DAT-001
- [API仕様書](docs/05_api_specification.md) — API-001

### テスト・運用
- [テスト計画書](docs/06_test_plan.md) — TST-001
- [運用マニュアル](docs/07_operations_manual.md) — OPS-001

### 業務プロセス
- [業務プロセス定義書](docs/10_business_process.md) — BIZ-001（全フロー図あり）

### 環境・プロジェクト管理
- [環境構築手順書](docs/08_environment_setup.md) — ENV-001
- [プロジェクト管理計画書](docs/09_project_management.md) — PM-001

### コード設定
- [CLAUDE.md](docs/CLAUDE.md) — プロジェクトガイド（詳細版）
- `.claude/settings.json` — Claude Code 設定
