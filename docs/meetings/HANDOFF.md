# 引き継ぎ書：V字モデル型マルチエージェント開発オーケストレータ（DiscordToolDev_agent）

最終更新: 2026-12-29

## 1. プロジェクトの目的・背景

- **今回の題材**: Discord で使用可能なツール（新規開発）を作成するマルチエージェント開発フローを構築する。
- **本当のゴール**: このエージェント構築は**練習**であり、将来的に **組込み系業務**（および業務アプリ等）へ応用できるプロセス設計・オーケストレーション技術・再利用可能な資産を身につけること。
- **基本思想**: **「中身（題材）は Discord ツール、型（プロセスと品質管理）は組込み基準（V字モデル／ASPICE 寄り）」**。

---

## 2. 確定した方針

| 項目 | 決定内容 |
|---|---|
| 開発対象（題材） | Discord ツール（新規作成）。Python（`discord.py`）想定 |
| オーケストレータ方式 | **薄い自前 Python スクリプト（ステートマシン型）**。自由会話型マルチエージェントではなく、工程遷移・差戻し回数・機械チェック・人間承認をコードで決定論的に制御する |
| LLM 実行バックエンド | **2段階方針**<br>1. **まずは `agy -p`（Antigravity CLI ヘッドレス実行）で動くものを作る**（APIキー不要ですぐ着手）<br>2. **将来的に Gemini API 等の直接呼び出しに差し替え可能にする**（API の学習・閉域網や CI/CD・組込み業務への移植性確保） |
| 人間の関与（HITL） | **上流は必須承認、下流はエージェントが詰まったときに介入・承認** |
| 既存規約・標準 | 現時点ではなし。本プロジェクトで最小ベースラインをゼロから定義する |
| 作業ディレクトリ | `/Users/yuki/LLM/DiscordToolDev_agent`（VS Code へ移行して実装を進める） |

---

## 3. 組込み応用を見据えた 4 つの設計原則

1. **ドメイン差し替え構造（Profile 化）**
   - オーケストレータ・スキーマ・ID 検証器には「Discord」「Python」固有の知識を書かない。
   - 技術固有ルール（規約、静的解析、テストコマンド、異常系チェックリスト）は `profiles/` 配下に隔離する。
   - 今回：`profiles/discord_py/` → 将来：`profiles/embedded_c/`（MISRA 指針、clang-tidy/cppcheck、CMake/Unity/HIL など）へ差し替え可能にする。
2. **LLM バックエンド抽象化（HAL 的設計）**
   - `LLMBackend` インターフェースを定義し、オーケストレータ本体は具体実装に依存させない。
   - `AgyBackend`（Step 1）と `GeminiApiBackend`（Step 2）を差し替えられるようにする。
3. **ハードウェア抽象化（Core / Adapter 分離）**
   - Discord API を「実機ハードウェア／外部ペリフェラル」とみなす。
   - **Core 層（純粋ロジック）**：状態遷移・入力検証・タイマー計算など → 外部通信なしの自動テスト（SIL 相当）で検証。
   - **Adapter 層（Discord I/O）**：API 呼び出し・レート制限・タイムアウト・再接続・権限チェック → モック結合テスト＋最後に実 Discord 疎通確認（HIL 相当）。
4. **独立検証と異常系・非機能の徹底**
   - **テストスペック作成エージェントには実装コードを見せない**（SW 要求だけからブラックボックス観点で作成し、追認テストを防ぐ）。
   - 正常系だけでなく、**異常系・境界値・非機能**（API エラー、タイムアウト、レート制限、通信断、リトライ上限、不正入力、文字数上限、権限不足、競合、再起動時の状態）を必須レビュー観点にする。

---

## 4. 想定ワークフロー（V字モデル＋レビュー＋HITL）

```mermaid
flowchart LR
    A[要求仕様<br/>STK] --> B[要件定義<br/>SYS]
    B --> BM{機械チェック}
    BM -->|NG| B
    BM -->|OK| BR{要件レビュー}
    BR -->|FAIL| B
    BR -->|PASS| BH([人間承認: 必須])

    BH --> C[SW要求仕様<br/>SRS]
    C --> CM{機械チェック<br/>IDトレース}
    CM -->|NG| C
    CM -->|OK| CR{SW要求レビュー}
    CR -->|FAIL| C
    CR -->|PASS| CH([人間承認: 必須])

    CH --> D[テストスペック<br/>TC]
    CH --> E[コーディング<br/>src / tests]

    D --> DR{テスト仕様レビュー}
    DR -->|FAIL| D
    E --> EM{ruff / mypy}
    EM -->|NG| E
    EM -->|OK| ER{コードレビュー}
    ER -->|FAIL| E

    DR -->|PASS| F[テスト実施<br/>pytest + cov]
    ER -->|PASS| F
    F --> FR{結果レビュー}
    FR -->|実装不具合| E
    FR -->|仕様不備疑い / 上限超過| ESC([人間へエスカレーション])
    FR -->|PASS| DONE[完了・エビデンス保存]
```

> ※ **SW 詳細設計（SDD）** は、1周目の MVP では簡略化（Core/Adapter のモジュール境界だけ軽く記載）するか、2周目から独立工程として追加する。

### ゲート・差戻しルール

| 工程 | 決定論的チェック | LLM レビュー | 人間の関与 |
|---|---|---|---|
| 要求仕様 → 要件定義 | スキーマ、禁止曖昧語 | 曖昧さ・矛盾・非機能/異常系漏れ | **必須承認** |
| 要件 → SW 要求仕様 | スキーマ、ID トレース (`SYS`↔`SRS`)、禁止曖昧語 | I/O 境界、状態遷移、異常時動作（フェールセーフ） | **必須承認** |
| SW 要求 → テストスペック | スキーマ、ID トレース (`SRS`↔`TC`) | 境界値・異常系網羅性、コード非参照 | 任意／軽量確認 |
| SW 要求 → コーディング | `ruff`、`mypy` | 要求適合性、規約、エッジケース、例外処理 | **原則自律**（上限超過・仕様矛盾疑いで介入） |
| テスト実施 | `pytest`、`pytest-asyncio`、`pytest-cov` | 合否妥当性、カバレッジ、未実施理由 | **原則自律**（失敗継続・上限超過・実機疎通で介入） |

- **コンテキスト分離**: 各エージェント呼び出し時は会話履歴を持ち越さず、**永続化した成果物ファイル＋前回指摘事項（差戻し時のみ）**だけを渡す。
- **レビュー出力の構造化**: 自由文ではなく JSON 形式で返す。
  - 例: `{ "verdict": "PASS" | "FAIL", "findings": [{ "severity": "blocker"|"major"|"minor", "target_id": "SRS-001", "rule": "...", "reason": "...", "suggestion": "..." }] }`
- **差戻し上限**: 同一工程あたり **2〜3 回**。超過したら停止して人間にエスカレーションする。
- **クロスフェーズ差戻し**: MVP では複雑な自動巻き戻しを避け、「仕様不備の疑い」フラグを立てて人間へ通知する。

---

## 5. 最小ベースライン（規約・ツール）

- **成果物フォーマット**: `JSON`（または `Markdown + YAML Frontmatter`）。機械検証しやすさとレビュー安定性の観点では、まず `JSON`（`--json-schema` と相性◎）＋必要なら人間閲覧用 Markdown 出力が扱いやすい。
- **トレーサビリティ ID**:
  - `STK-001`: 要求仕様（ステークホルダー要求）
  - `SYS-001`: 要件定義（システム要件）
  - `SRS-001`: SW 要求仕様
  - `SDD-001`: SW 詳細設計（任意／2周目以降）
  - `TC-001`: テストケース
- **禁止曖昧語チェック（スクリプト検出）**: 「適切に」「高速に」「速やかに」「必要に応じて」「柔軟に」「十分」「なるべく」など。
- **Discord ツール側の標準ツール（Python）**:
  - `discord.py`
  - `ruff`（Lint / Format）
  - `mypy`（型チェック：組込みの型安全性意識の練習）
  - `pytest` / `pytest-asyncio` / `pytest-cov`（単体・モック結合テスト＆カバレッジ）

---

## 6. 推奨ディレクトリ構成

```text
/Users/yuki/LLM/DiscordToolDev_agent/
├── HANDOFF.md                  # 本引き継ぎ書
├── pyproject.toml              # 依存関係・ruff/mypy/pytest 設定
├── .env.example                # 将来の API キー用テンプレート（.env は作成しても Git 管理外）
├── .gitignore                  # .env, __pycache__, .venv 等を除外
├── orchestrator/
│   ├── main.py                 # エントリーポイント（V字パイプライン進行）
│   ├── engine.py               # 共通ループ（生成→機械チェック→レビュー→差戻し→上限停止）
│   ├── gate.py                 # 人間承認（HITL）・エスカレーション処理
│   └── state.py                # 実行状態保存（途中再開・監査用）
├── backends/
│   ├── base.py                 # LLMBackend 抽象インターフェース
│   ├── agy_backend.py          # Step 1: `agy -p` 呼び出し実装
│   └── gemini_api_backend.py   # Step 2: 将来の Gemini API 実装（最初はスタブでOK）
├── schemas/
│   ├── sys_req.schema.json
│   ├── sw_req.schema.json
│   ├── test_spec.schema.json
│   └── review_result.schema.json
├── checks/
│   ├── schema_check.py         # JSON Schema 検証
│   ├── traceability_check.py   # 双方向 ID トレーサビリティ検証
│   ├── ambiguity_check.py      # 禁止曖昧語検出
│   └── tool_runner.py          # ruff / mypy / pytest 実行ラッパー
├── agents/
│   ├── generators/             # sys_creator.md, srs_creator.md, test_spec_creator.md, coder.md
│   └── reviewers/              # 観点別（例: sys_reviewer.md, srs_reviewer.md, test_spec_reviewer.md, code_reviewer.md, test_result_reviewer.md）
├── profiles/
│   └── discord_py/             # ドメイン固有設定（規約・コマンド・異常系チェックリスト）
└── target_project/             # 生成対象の Discord ツール本体と成果物
    ├── specs/                  # 00_stakeholder.md, 01_sys_req.json, 02_sw_req.json, 03_test_spec.json
    ├── src/                    # core/ と adapters/ に分離
    ├── tests/                  # SIL 相当の自動テスト（モック使用）
    └── evidence/               # レビュー結果 JSON、トレースマトリクス、pytest/cov レポート
```

---

## 7. `agy -p` 実装時の技術メモ（確認済み）

2026-12-29 時点で本環境の `agy --help` にて確認済みの主なオプション：

- `-p` / `--print`: 非対話で 1 プロンプトを実行し、結果を出力して終了
- `--output-format json`（または `stream-json`）: 機械可読な JSON 出力
- `--json-schema`: JSON Schema 文字列またはファイルパスを指定して構造化出力を強制（公式ドキュメント例では返却 JSON の `structured_output` キーに格納される）
- `--model` / `--effort`: 工程やレビュー役ごとにモデル・推論強度を切り替え可能
- `--sandbox`: ターミナル制限付きで安全に実行
- `--print-timeout`: タイムアウト秒数を指定可能（ハング防止）
- `--mode`: `accept-edits` / `auto` / `plan` の指定が可能

最小イメージ（`backends/agy_backend.py`）:

```python
import json
import subprocess
from pathlib import Path

def call_agy(prompt: str, schema_path: Path | None = None, timeout_sec: int = 180) -> dict:
    cmd = ["agy", "-p", prompt, "--output-format", "json", "--sandbox"]
    if schema_path is not None:
        cmd.extend(["--json-schema", str(schema_path)])

    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout_sec,
        check=True,
    )
    data = json.loads(result.stdout)
    return data.get("structured_output", data)
```

> **実装時の確認ポイント**
> - 最初に小さな 1 コマンドで実際の `agy -p "..." --output-format json --json-schema ...` の返却 JSON 構造を実測し、`agy_backend.py` のパース処理を確定させること。
> - レビュー・差戻しループを何度も回すと Antigravity プランの利用クォータ（5時間／週間制限等）を消費する。最初は上限回数（`MAX_RETRY = 2` など）を小さめにする。
> - コーディング工程ではファイル編集・テスト実行が必要になる。非対話実行で確認プロンプト待ちにならないよう権限設計（`--mode` / `--sandbox` / 必要範囲の限定）に注意し、`--dangerously-skip-permissions` は安易に使わない。
> - 参考：公式の Antigravity Python SDK（`google-antigravity`）は `GEMINI_API_KEY` が前提。API キー不要で動かす場合は本方針の `agy -p` を使う。

---

## 8. セキュリティ・API キー管理メモ（Step 2 向け）

- API キー（`GEMINI_API_KEY` 等）は**コードに直書きしない**、Git にコミットしない、チャットに貼らない。
- `.env` に保存し、`.gitignore` に `.env` を登録する。Python からは環境変数（`os.environ`）経由で読み込む。
- クラウド API を使う際は、管理画面で**利用上限（Budget / Spend Limit）**やアラートを設定し、無料枠を使う場合もレート制限やデータ利用条件を公式画面で確認する。

---

## 9. 実装ロードマップ

- **Phase 1（土台）**: ディレクトリ構成、`schemas/`、`checks/`（スキーマ・ID トレース・曖昧語）、`backends/base.py` と `agy_backend.py`（疎通テスト含む）を作成。
- **Phase 2（上流パイプライン）**: `00_stakeholder.md` → 要件定義 → レビュー → 人間承認 → SW 要求 → レビュー → 人間承認、までを動かす。
- **Phase 3（下流パイプライン）**: テストスペック作成（実装非参照）＆ コーディング（`ruff`/`mypy`＋レビュー）＆ テスト実施（`pytest`/`pytest-cov`＋結果レビュー）を通して縦貫させる。
- **Phase 4（強化・Step 2 移行）**:
  - 観点別の並列レビューサブエージェント追加（例：安全性・異常系、トレーサビリティ、規約）
  - わざと曖昧表現・矛盾・異常系漏れを混ぜた評価用サンプル要求仕様でレビュー精度を検証
  - `backends/gemini_api_backend.py` を実装し、API 連携・比較学習を行う（将来的にローカル LLM や組込みプロファイルへ展開）

---

## 10. 未決定事項（VS Code 側で最初に決めること）

1. **練習用 Discord ツールの具体お題**（未定なら、状態遷移・タイマー・API 失敗/リトライ/権限不足など組込みらしさが体験しやすい **リマインダー Bot** や **ステータス監視・通知 Bot** の 1 機能分から始めるのがおすすめ）。
2. **コーディング工程の `agy` 呼び出し方式**:
   - 案1：`agy` に JSON で `{ファイルパス: コード全文}` を返させ、Python 側で保存して `ruff`/`mypy`/`pytest` を回す（小規模なら最も制御しやすく安全）。
   - 案2：`agy` に直接 `target_project/` 内を編集・テスト実行させる（中規模以上向きだが、権限と変更範囲の制御が必要）。
3. **SW 詳細設計（SDD）工程の扱い**: 1周目は簡略化するか、独立工程にするか。
4. **Python 実行環境**: 使用する Python バージョン、`venv` / `uv` などの管理ツール。

---

## 11. VS Code で作業を再開する際の最初の一言（例）

```text
/Users/yuki/LLM/DiscordToolDev_agent/HANDOFF.md を読んで前提を把握してください。
まずは Phase 1（ディレクトリ構成、JSON Schema、機械チェッカ、backends/base.py と agy_backend.py の疎通確認）から進めたいです。
最初に「未決定事項（お題・コーディング呼び出し方式・SDDの扱い・Python環境）」を私に確認してから着手してください。
```
