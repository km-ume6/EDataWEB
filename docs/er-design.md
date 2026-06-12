# ER設計 — 電子データ WEB

## ER図

```mermaid
erDiagram
    format_version ||--o{ process_def : has
    process_def ||--o{ measurement_item : defines
    format_version ||--o{ lot : uses
    lot ||--o{ process_record : has
    process_record ||--o{ measurement_value : contains
    process_record ||--o{ header_value : contains
    lot ||--o{ audit_log : tracks
    user ||--o{ audit_log : creates

    format_version {
        string id PK
        string code
        string name
        int version_no
    }
    process_def {
        int id PK
        string format_version_id FK
        string code
        string name
        int sort_order
        string depends_on_code
    }
    measurement_item {
        int id PK
        int process_def_id FK
        string code
        string display_name
        float spec_center
        float spec_tolerance
        string rule_type
        float spec_min
        float spec_max
        string excel_name_cell
        string excel_value_cell
    }
    lot {
        int id PK
        string format_version_id FK
        string lot_no UK
        string product_code
        string instruction_no
        string customer_name
        string status
    }
    process_record {
        int id PK
        int lot_id FK
        int process_def_id FK
        string status
        string operator_name
        datetime completed_at
    }
    measurement_value {
        int id PK
        int process_record_id FK
        int measurement_item_id FK
        float measured_value
        string pass_fail
    }
    header_value {
        int id PK
        int process_record_id FK
        string field_code
        string value_text
    }
    audit_log {
        int id PK
        int lot_id FK
        string action
        string detail
        datetime created_at
    }
```

## テーブル定義

実装: [`backend/schema.sql`](../backend/schema.sql)

| テーブル | 説明 |
|----------|------|
| format_version | NGK028-02 等の版管理 |
| process_def | 工程マスタ（シート1:1） |
| measurement_item | 測定項目・規格・Excelセル位置 |
| lot | LOT単位の製品ヘッダ |
| process_record | LOT×工程の作業状態 |
| header_value | 工程ごとのヘッダ項目値（EAV） |
| measurement_value | 実測値・合否 |
| audit_log | 変更履歴 |

### 未実装: 枚管理（№管理表）

ウェーハ1枚単位の管理番号・工程別NGは **`wafer` / `wafer_ng`** として追加予定。  
詳細は [`wafer-piece-tracking-design.md`](wafer-piece-tracking-design.md)。

## ステータス

- **lot.status**: `active` | `archived`
- **process_record.status**: `draft` | `completed`

## 合否判定（rule_type）

| rule_type | 説明 |
|-----------|------|
| plus_minus | center ± tolerance |
| max_only | measured ≤ spec_max |
| range | spec_min ≤ measured ≤ spec_max |
| manual | 手入力合否のみ |
