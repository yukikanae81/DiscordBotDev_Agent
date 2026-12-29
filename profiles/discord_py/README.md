# Profile: discord_py

`profiles/discord_py/` はオーケストレータ本体から技術固有知識を分離するためのプロファイルです。
将来 `profiles/embedded_c/` 等を追加しても、`orchestrator/`・`schemas/`・`checks/` の本体ロジックを変更せずに差し替えられる構造を維持します。

## 含まれる情報
- `profile.json`:
  - Core / Adapter 層境界ルール
  - Discord 公開 API のスコープ制約
  - 禁止曖昧語リスト
  - 異常系・境界値・非機能チェックリスト
  - 静的解析 / 型チェック / テスト実行コマンド
  - コーディング規約
