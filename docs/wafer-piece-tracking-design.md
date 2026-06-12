# 枚管理（№管理表）— 設計メモ

> **ステータス**: 未実装（要求時に本ドキュメントを起点に実装する）  
> **作成背景**: 2026-05 相談 — ウェーハ1枚単位の管理番号と、工程別NG記録を Excel から DB 化する方針の整理

## 1. 業務概要

- 会社は **ウェーハ製造**。製品によっては **1枚1枚に管理番号** が付く。
- **1インゴット → 約100枚**（最大200枚程度の想定。200枚分の表は「余裕」かもしれない）。
- 現状は Excel の **「№管理表」** シート（`process_code`: `kanri`、seed 上は工程順13）で管理。
- **NG が出た枚** について、「**どの工程で NG にしたか**」を記録する。
- Excel での見た目:
  - **1〜50 の番号表を 4つ**（合計200マス）
  - 各セルに **1, 2, 3, …** と管理番号（または連番）を記載
  - NG のとき **セルを塗りつぶし**（工程の区別は色・別表・別工程列など — **要現場確認**）

### 既存システムとの位置づけ

| レイヤー | 既存 | 枚管理（本機能） |
|----------|------|------------------|
| 単位 | LOT（`lot`） | ウェーハ1枚（`wafer` 新設） |
| 不良 | 検査シートの **合計**（投入数・良品数・不良種別カウント） | **どの番号が・どの工程で NG か** |
| 帳票 | 検査・出荷作業記録 等 | №管理表ビュー（4×50グリッド） |

**併存**が自然。枚で NG を付けた結果を、ロット集計の不良数に反映するかは Phase 3 以降でルール化。

### 関連ファイル（コードベース）

| 用途 | パス |
|------|------|
| 工程定義（№管理表） | `backend/app/seed.py` — `("kanri", "№管理表", …)` |
| LOT / 工程記録 | `backend/app/models.py`, `backend/schema.sql` |
| 要件マトリクス（工程順） | `docs/requirements-matrix.md` |
| ER（現状） | `docs/er-design.md` |
| Excel シート一覧例 | `backend/data/kensa_inspect.txt`（`№管理表` 含む） |

---

## 2. 設計方針（推奨）

### 2.1 原則

1. **DB の中心は「200マスの表」ではなく「1枚 = 1行」** にする。  
   4×50 は **`slot_index` で UI 再現** する（Excel のセル結合は DB に持ち込まない）。
2. **塗りつぶし + 工程** → `wafer_ng`（または `wafer.status` + NG 工程 FK）。
3. 品種によって枚管理しない LOT は **`lot.tracking_mode`** で従来のロット集計のみに留める（後方互換）。
4. 実装フェーズは **wafer 登録 → 工程画面から NG → グリッド帳票 → Excel import** の順。

### 2.2 `slot_index` と 4ブロック

```
ブロック1: slot_index   0 〜  49  （表の 1〜50 行に相当）
ブロック2:            50 〜  99
ブロック3:           100 〜 149
ブロック4:           150 〜 199
```

UI: `block = slot_index // 50 + 1`, `pos_in_block = slot_index % 50 + 1`

---

## 3. データモデル（案）

### 3.1 ER（追加部分）

```mermaid
erDiagram
    lot ||--o{ wafer : has
    wafer ||--o| wafer_ng : "final NG optional"
    process_def ||--o{ wafer_ng : ng_process
    lot {
        int id PK
        string tracking_mode
        int wafer_capacity
    }
    wafer {
        int id PK
        int lot_id FK
        int slot_index
        int mgmt_no
        string status
    }
    wafer_ng {
        int id PK
        int wafer_id FK
        int ng_process_def_id FK
        string defect_code
        datetime ng_at
        string operator_name
        int process_record_id FK
    }
```

### 3.2 テーブル定義（SQLite / SQL Server 共通想定）

#### `lot` への追加カラム（案）

| カラム | 型 | 説明 |
|--------|-----|------|
| `tracking_mode` | TEXT | `'lot'`（従来のみ） / `'piece'`（枚管理あり）。デフォルト `'lot'` |
| `wafer_capacity` | INTEGER | この LOT で使う最大マス数（通常 100〜200）。NULL なら format 既定 |

#### `wafer`（新規）

| カラム | 型 | 説明 |
|--------|-----|------|
| `id` | INTEGER PK | |
| `lot_id` | INTEGER FK → `lot.id` | |
| `slot_index` | INTEGER | 0〜199。LOT 内 UNIQUE |
| `mgmt_no` | INTEGER NULL | セル表示番号（1,2,3…）。未採番は NULL |
| `status` | TEXT | `empty` / `active` / `ng` / `shipped` 等（要 Enum 確定） |
| `created_at` / `updated_at` | TEXT | |

制約: `UNIQUE(lot_id, slot_index)`。任意で `UNIQUE(lot_id, mgmt_no)`（mgmt_no 採番時）。

#### `wafer_ng`（新規）

| カラム | 型 | 説明 |
|--------|-----|------|
| `id` | INTEGER PK | |
| `wafer_id` | INTEGER FK → `wafer.id` | |
| `ng_process_def_id` | INTEGER FK → `process_def.id` | **NG にした（記録した）工程** |
| `process_record_id` | INTEGER FK NULL | 入力時の `process_record`（監査・いつ誰が） |
| `defect_code` | TEXT NULL | 不良種別（キズ、クラック等 — 検査シート不良列とマスタ共通化可） |
| `note` | TEXT NULL | 備考 |
| `ng_at` | TEXT | 記録日時 |
| `operator_name` | TEXT NULL | |

**NG 1枚1回（最終廃棄）** なら `UNIQUE(wafer_id)`。  
**工程ごとに複数マーク** する運用なら UNIQUE を外し `is_final BOOLEAN` + 最新を表示用に採用。

#### `format_version` への追加（任意）

| カラム | 説明 |
|--------|------|
| `default_tracking_mode` | 品種デフォルトが `piece` か `lot` か |
| `default_wafer_capacity` | 200 等 |

---

## 4. API・画面（実装時のたたき台）

### 4.1 API

| メソッド | パス | 説明 |
|----------|------|------|
| GET | `/api/lots/{id}/wafers` | グリッド用一覧（slot_index, mgmt_no, status, ng_process_name） |
| PUT | `/api/lots/{id}/wafers` | 一括採番・slot 初期化（capacity 枚） |
| PATCH | `/api/lots/{id}/wafers/{wafer_id}` | mgmt_no 更新 |
| POST | `/api/lots/{id}/wafers/{wafer_id}/ng` | NG 登録（body: `process_code`, `defect_code?`） |
| DELETE | `/api/lots/{id}/wafers/{wafer_id}/ng` | NG 取消（権限要検討） |

`tracking_mode != 'piece'` の LOT では 404 または 409。

### 4.2 UI

1. **№管理表ページ**（`/lots/{id}/kanri` 等）  
   - 4×50 グリッド、セルに `mgmt_no`、NG は背景色 + ツールチップで工程名  
2. **各工程入力画面**  
   - オプション: 番号入力 → NG ボタン（その工程を `ng_process_def_id` に）  
3. **帳票**  
   - 印刷用 HTML（Excel №管理表に近いレイアウト）

### 4.3 権限（将来）

| ロール | 枚 NG 記録 | № 再採番 | 設定 |
|--------|------------|----------|------|
| 一般オペレータ | ○（自工程） | △ | × |
| マスタ | ○ | ○ | 品種・tracking_mode |
| 管理者 | ○ | ○ | 全件 |

（認証未実装 — `docs/requirements-matrix.md` の権限表と統合すること）

---

## 5. ロット集計との連動（案・Phase 3）

- `wafer.status = 'ng'` の件数 → 検査 `defect_qty` の参考値として表示（自動上書きは慎重に）。
- または **集計は手入力のまま**、枚管理はトレーサビリティ専用と割り切る（現場確認）。

---

## 6. Excel 移行（Phase 4）

1. 対象ブックの **№管理表** シートを解析（塗りつぶしセル、値、色、コメント）。
2. `slot_index` へのマッピング表を1品種分作って検証。
3. `import` スクリプト: `backend/app/services/` に `wafer_import.py` 等。

**テンプレート候補**

- EPC044: `N170A80R032216ES.xlsx`（リポジトリ内）
- NGK028: `共有ファイル　NGK028-02.xlsx`（`format_config.py` のパス）

※ №管理表の **セル座標 ↔ slot_index** は実シートを見て `docs/cell-db-mapping.json` に追記する。

---

## 7. 実装前に現場で確認すること（チェックリスト）

実装着手前にユーザー／現場へ確認。回答を本節に追記していく。

| # | 質問 | 回答（未記入） |
|---|------|----------------|
| 1 | 塗りつぶしは **NG 確定1回** か、工程ごとに **複数回** マークするか | |
| 2 | セルの数字は常に **1から連番** か、飛び番号・再採番はあるか | |
| 3 | NG 工程は **記録した工程** か **原因工程** か（検査で発見→別工程起因など） | |
| 4 | 100枚未満のとき空マスは **未使用** か **番号なしで予約** か | |
| 5 | 良品・出荷済みも同じ表で区別するか（色・別ステータス） | |
| 6 | 4つの表は **同一 LOT の連続200番** か、別意味（例: 工程別4面）か | |
| 7 | Excel の塗りつぶし色は **工程ごとに色分け** か、単色か | |

---

## 8. 実装フェーズ

| Phase | 内容 | 完了条件 |
|-------|------|----------|
| **0** | 本ドキュメント + №管理表シートの cell マッピング | チェックリスト #6,#7 確定 |
| **1** | migration: `wafer`, `wafer_ng`, `lot.tracking_mode` | seed / 既存 LOT は `lot` モードのまま |
| **2** | API + №管理表グリッド UI（参照・NG 登録） | 1 LOT で手入力→再表示 |
| **3** | 工程画面からの NG ショートカット、帳票印刷 | `kanri` 工程と整合 |
| **4** | Excel import、集計連動（必要なら） | 既存 xlsx 1件で検証レポート |

### 実装時のファイル候補

| 層 | 新規・変更 |
|----|------------|
| DB | `backend/schema.sql`, `backend/app/models.py`, Alembic または手動 migration |
| API | `backend/app/main.py`, `backend/app/schemas.py`, `backend/app/services/wafer_service.py` |
| UI | `frontend/kanri.html`, `frontend/js/kanri.js`, `frontend/css/kanri-grid.css` |
| 帳票 | `backend/app/services/kanri_report.py` |
| テスト | `backend/tests/test_wafer.py`（任意） |

---

## 9. 検査工程・項目マスタ方針との関係

別途相談の方針（検査シートから全項目洗い出し → 品種ごと要不要をマスタ権限で設定）とは **直交** する。

- **検査項目マスタ** … 何を測る／入力するか（`measurement_item` 拡張予定）
- **枚管理** … どの物理枚が NG か（`wafer` / `wafer_ng`）

両方 `format_version`（品種）で ON/OFF できるとよい（`piece_tracking_enabled` 等）。

---

## 10. 用語

| 用語 | 意味 |
|------|------|
| LOT | 既存 `lot` テーブル。インゴット単位の製造ロット |
| 管理番号 | 1枚ごとの番号（Excel セルの 1,2,3…）→ `wafer.mgmt_no` |
| スロット | 4×50 表上の固定位置 → `wafer.slot_index` |
| №管理表 | Excel シート名 / `process_def.code = 'kanri'` |

---

## 変更履歴

| 日付 | 内容 |
|------|------|
| 2026-05-29 | 初版（相談内容を設計メモ化） |
