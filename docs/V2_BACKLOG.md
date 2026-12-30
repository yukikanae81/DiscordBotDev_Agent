# 2周目以降バックログ（V2_BACKLOG）

1周目（MVP）の設計レビューで見つかった改善点・ASPICE 寄せ強化タスクをまとめるドキュメントです。
Phase 1 のファイルレビューや今後の Phase 2〜3 運用中に気づいた課題を追記していきます。

> **方針**: 1周目は現行の圧縮構成（MVP）で最後まで縦貫させて全体の動きと学びを回収し、2周目で下記を優先度順に反映する。

---

## 1. V字モデル・スキーマ構造（ASPICE 寄せ強化）

| ID | 課題 | 現状（1周目 MVP） | 2周目の目標 | 背景・効果 |
|---|---|---|---|---|
| V2-01 | `STK` と `SYS` のファイル分離 | `01_sys_req.json` 1ファイルに `STK` と `SYS` が同居 | `00_stk_req.json`（`SYS.1`）と `01_sys_req.json`（`SYS.2`）に分離し、`00_stk_req.json` は `SYS` 作成エージェントへ読み取り専用で渡す | 要求原本の保護（`SYS` を書きやすくするために `STK` を丸める自己整合を防ぐ）、変更差分の明確化、`STK` 固定での `SYS` 再生成 |
| V2-02 | `SDD`（SW詳細設計）の独立工程化 | [sw_req.schema.json](file:///Users/yuki/LLM/DiscordToolDev_agent/schemas/sw_req.schema.json) に `architecture_boundary`・`layer`・`module_names`・`data_definitions` を同居（案A） | `02b_sdd.json`（`SWE.3`）を新設し、モジュール構成・公開インタフェース・`allocates_srs_ids` を `SDD` 側へ移す | `SRS`（「何を」するか）と `SDD`（「どのモジュールに」配置するか）の責務分離 |
| V2-03 | テスト仕様書のレベル分離 | [test_spec.schema.json](file:///Users/yuki/LLM/DiscordToolDev_agent/schemas/test_spec.schema.json) 1ファイルに `unit_sil` / `integration_mock` / `system_hil` を同居させ、`target_ids` を `SRS` 固定 | `sw_test_spec.json`（対象: `SRS`、`SWE.5/6` 相当）と `sys_test_spec.json`（対象: `SYS`、`SYS.4/5` 相当）に分離（必要に応じて `SWE.4` 単体テスト仕様も検討） | SW 合格と実機システム合格のゲート分離、複数 `SRS` にまたがるシステム検証の明確化 |
| V2-04 | 既存 `SRS` に対するテスト工程の独立実行 | パイプライン全体を通す前提 | 既存の `02_sw_req.json` を入力にしてテストスペック作成〜テストコード生成〜実行だけを単体起動できる CLI モードを追加 | [OPL.md](file:///Users/yuki/LLM/DiscordToolDev_agent/docs/meetings/OPL.md) の将来要望（テスト部分だけの独立活用） |

---

## 2. プロファイル・機械チェック改善

| ID | 課題 | 現状（1周目 MVP） | 2周目の目標 | 対象ファイル |
|---|---|---|---|---|
| V2-05 | 案件固有制約の分離 | `scope_constraints` の2行目に MTG 案件固有の記述（半透明オーバーレイ不可）が混在 | 一般的な Discord Bot API 制約のみをプロファイルに残し、案件固有制約は要求仕様側へ分離 | [profile.json](file:///Users/yuki/LLM/DiscordToolDev_agent/profiles/discord_py/profile.json) |
| V2-06 | 禁止曖昧語 `"等"` の誤検知対策 | 単純部分一致のため「等しい」「同等」「均等」にもヒットし得る | `ambiguity_exceptions`（ホワイトリスト）または正規表現判定を追加 | [profile.json](file:///Users/yuki/LLM/DiscordToolDev_agent/profiles/discord_py/profile.json), [ambiguity_check.py](file:///Users/yuki/LLM/DiscordToolDev_agent/checks/ambiguity_check.py) |
| V2-07 | Core 層依存違反の機械チェック | ルール文をプロンプトへ渡すのみ | `forbidden_imports`（例: `src/core` での `discord` import 禁止）を AST 等で機械検出 | [profile.json](file:///Users/yuki/LLM/DiscordToolDev_agent/profiles/discord_py/profile.json), `checks/` |
| V2-08 | 定量品質ゲート・HIL 観点の拡張 | ツール実行コマンドのみ定義 | `coverage_threshold`、`security_checklist`、`hil_checklist`、`size_limits` などの追加を検討 | [profile.json](file:///Users/yuki/LLM/DiscordToolDev_agent/profiles/discord_py/profile.json), `checks/` |

---

## 3. 設定・依存関係・LLM バックエンド・拡張

| ID | 課題 | 現状（1周目 MVP） | 2周目の目標 | 対象ファイル |
|---|---|---|---|---|
| V2-09 | `pyproject.toml` の整理 | 親側 `optional-dependencies` に `discord` が含まれる | `target_project/` 別リポジトリ方針に合わせ、`discord.py` 依存は `target_project/pyproject.toml` 側へ集約 | [pyproject.toml](file:///Users/yuki/LLM/DiscordToolDev_agent/pyproject.toml) |
| V2-10 | `.env.example` と `config.json` の責務整理 | `GEMINI_MODEL` が `.env.example` に含まれる | 非秘密情報（モデル名等）は `config.json` へ集約し、`.env` は秘密情報（`GEMINI_API_KEY`）のみに限定 | [.env.example](file:///Users/yuki/LLM/DiscordToolDev_agent/.env.example), [config.json](file:///Users/yuki/LLM/DiscordToolDev_agent/config.json) |
| V2-11 | 工程別モデル／effort の最適化 | `stage_models` はすべて `null`（デフォルト） | 上流（推論重視）と下流（定型・実装）で `model` / `effort` を切り替え、`usage` ログでコスト・品質を比較 | [config.json](file:///Users/yuki/LLM/DiscordToolDev_agent/config.json) |
| V2-12 | 観点別の並列レビュー＆精度評価 | 各工程 1 レビュアー | 安全性・異常系 / トレーサビリティ / 規約などの並列レビュー追加、および意図的に曖昧語・矛盾・異常系漏れを混ぜたサンプル要求での精度検証 | `agents/reviewers/`, `orchestrator/` |
| V2-13 | `GeminiApiBackend` 実装 | スタブ状態 | `google-genai` を使った直接 API 呼び出し実装・`AgyBackend` との比較学習 | [gemini_api_backend.py](file:///Users/yuki/LLM/DiscordToolDev_agent/backends/gemini_api_backend.py) |
| V2-14 | 組込みプロファイル展開 | `profiles/discord_py/` のみ | `profiles/embedded_c/`（MISRA 指針、`clang-tidy`/`cppcheck`、CMake/Unity/HIL）を作成し差し替え可能性を実証 | `profiles/` |
| V2-15 | モジュール単位での `code_bundle` 分割生成（大規模化対策・処置 1） | 1 回の `code_bundle` で全ファイルを一括生成する前提 | `sw_req` の `module_names` / `architecture_boundary` を利用し、`core_modules` / `adapter_modules` の 1 モジュールずつループして `code_bundle` を呼び出す（他モジュールは `public_interfaces` のみ参照）。差戻し時のトークン消費・中略サボり・タイムアウトを抑制する | `orchestrator/`, [code_bundle.schema.json](file:///Users/yuki/LLM/DiscordToolDev_agent/schemas/code_bundle.schema.json) |

---

## 参考：1周目レビュー時に前倒し対応済みの項目

- `sw_req.schema.json` に `module_names`（必須・配列）を追加し、`checks/traceability_check.py` で `architecture_boundary` との実在チェック・`layer` 整合チェック・未使用モジュール警告を実装済み（案A）。
