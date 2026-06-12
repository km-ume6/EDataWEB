# 電子データ WEB

NGK028-02 統一フォーマットに基づく、電子データの WEB 入力・DB 保管・帳票表示・Excel 取込/出力システム（パイロット: スライス・検査）。

## 構成

| パス | 内容 |
|------|------|
| [docs/requirements-matrix.md](docs/requirements-matrix.md) | 工程要件・必須項目・判定ルール |
| [docs/cell-db-mapping.json](docs/cell-db-mapping.json) | セル番地 ↔ DB 項目マッピング |
| [docs/er-design.md](docs/er-design.md) | ER 設計 |
| [docs/pilot-wireframe.md](docs/pilot-wireframe.md) | パイロット画面定義 |
| [backend/](backend/) | FastAPI + SQLite |
| [frontend/](frontend/) | HTML/JS クライアント |
| [scripts/extract_excel_mapping.py](scripts/extract_excel_mapping.py) | マッピング再生成 |

## 起動

### 開発（自分だけ）

```powershell
cd c:\workspeace\WEB\電子データWEB\backend
pip install -r requirements.txt
python -m app.seed
uvicorn app.main:app --reload --host 127.0.0.1 --port 8080
```

ブラウザ: http://127.0.0.1:8080/

### プロジェクトメンバー数人へ（このPC 1台でLAN公開）

手順・ファイアウォール・共有URL: **[docs/lan-deployment.md](docs/lan-deployment.md)**

```powershell
cd c:\workspeace\WEB\電子データWEB\backend\deploy
# おすすめ: install-service-admin.bat を管理者実行（自動起動サービス DenshiWeb）
.\service-status.ps1         # 状態・共有URL確認
.\start-lan-server.ps1       # 手動起動（開発用）
```

IIS 常駐: `backend/web.config` + 同ドキュメントの IIS 節

**IIS 仮想アプリ `/E-Data` の場合:** 環境変数 `DENSHI_WEB_ROOT_PATH=/E-Data` を設定（`web.config` 参照）

## 機能

- LOT 新規登録（品種 NGK028-02 / EPC028-01 選択可）
- スライス / 検査の WEB 入力・下書き・完了
- 規格 ± による自動合否（検査）
- 未入力アラート（ダッシュボード）
- 帳票ビュー（HTML 印刷）
- Excel 一括取込（`POST /api/import`）
- Excel テンプレート出力（`GET /api/lots/{id}/export`）

# 平坦度（tropeel_transfer と同じ SQL Server）
# tropeel_transfer/.env の TROPEEL_DB_* を参照（または環境変数）

出力・取込のテンプレート元:

`c:\workspeace\電子データ入力漏れ対策\共有ファイル　NGK028-02.xlsx`

## API 概要

| メソッド | パス | 説明 |
|----------|------|------|
| GET | /api/formats | 品種一覧 |
| GET | /api/lots | LOT 一覧 |
| POST | /api/lots | LOT 新規 |
| GET | /api/lots/{id} | LOT 詳細・工程進捗 |
| GET | /api/lots/{id}/process/{code} | 入力フォーム取得 |
| PUT | /api/lots/{id}/process/{code} | 保存 |
| GET | /api/alerts | 未完了アラート |
| POST | /api/import | xlsx 取込 |
| GET | /api/lots/{id}/export | xlsx 出力 |
