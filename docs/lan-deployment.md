# 社内LAN展開 — このPC 1台でメンバー数人に公開

パイロット向け。本社サーバー・IIS本番・全社展開は別途 [`wafer-piece-tracking-design.md`](wafer-piece-tracking-design.md) / SQL Server 移行を参照。

## 前提

| 項目 | 内容 |
|------|------|
| ホスト | **このPC 1台**（SQLite `backend/data/denshi.db` がここにある） |
| 利用者 | 同じ社内LAN（同じWi-Fiでも別SSIDでも可）からブラウザアクセス |
| 技術 | FastAPI + uvicorn（手軽）／任意で IIS |

**Wi-Fi名が拠点で違っても問題なし。** 届くかは「工場PC → このPCのIP:ポート」が通るかだけ。

---

## 最短手順（uvicorn）

### 1. 初回セットアップ（ホストPC）

```powershell
cd C:\workspeace\WEB\電子データWEB\backend
pip install -r requirements.txt
python -m app.seed
```

### 2. ファイアウォール（初回のみ・管理者）※メンバーが繋がらないとき最優先

**エクスプローラーで** `backend\deploy\open-firewall-admin.bat` を右クリック → **管理者として実行**

または管理者 PowerShell:

```powershell
cd C:\workspeace\WEB\電子データWEB\backend\deploy
.\open-firewall.ps1 -Port 8080
```

（未設定だと、他PCから `http://192.168.x.x:8080/` は **Windowsファイアウォールで拒否** されます。ホストPC自身では開けることがあります。）

### 3. サーバー起動

#### おすすめ: Windowsサービス（PC起動後も自動、手動起動不要）

**エクスプローラーで** `backend\deploy\install-service-admin.bat` を右クリック → **管理者として実行**

- サービス名: `DenshiWeb`
- 起動: 自動（ログオン前からバックグラウンド）
- ログ: `backend\logs\service-stdout.log` / `service-stderr.log`
- ファイアウォール規則も同時に作成（8080）

状態確認:

```powershell
.\deploy\service-status.ps1
```

アンインストール: `uninstall-service-admin.bat`（管理者）

#### 手動起動（開発・一時利用）

```powershell
.\deploy\start-lan-server.ps1
```

または `deploy\start-lan-server.bat` をダブルクリック。

表示される **メンバー用 URL**（例 `http://192.168.11.50:8080/`）をチャット等で共有。

### 4. メンバー側

- ブラウザで共有URLを開く（トップは `/`。**`/index.html` は404**）
- 開けないとき: 同じLANか、ホストPCが起動中か、ファイアウォールを確認

### 5. 動作確認

- ホスト: http://127.0.0.1:8080/api/health  
- メンバー: `http://<ホストIP>:8080/api/health` が JSON を返せばOK

---

## オプション

| コマンド | 説明 |
|----------|------|
| `.\deploy\start-lan-server.ps1 -Seed` | 起動前に DB seed |
| `.\deploy\start-lan-server.ps1 -Port 8000` | ポート変更 |
| `.\deploy\show-access-url.ps1` | URLだけ再表示 |

環境変数 `DENSHI_WEB_PORT` は未使用（将来用）。ポートは `-Port` で指定。

---

## このPCで必要なもの

| パス・設定 | 用途 |
|------------|------|
| `backend/data/denshi.db` | 全員共通DB（バックアップ対象） |
| `format_config.py` の Excel テンプレートパス | 取込・出力 |
| `tropeel_transfer\.env` の `TROPEEL_DB_*` | 平坦度・厚み・透過率（使う場合） |

メンバーPCに Python や Excel テンプレートは **不要**（ブラウザのみ）。

---

## バックアップ

サーバー停止中にコピー:

```
backend\data\denshi.db
```

---

## IIS 仮想アプリ `/E-Data`（192.168.11.15 等）

URL が `http://サーバー/E-Data/` のとき、**ルート `/` ではなく `/E-Data` 配下**で動かす必要があります。

### 必須設定

1. IIS 仮想アプリのエイリアス: **`E-Data`**（先頭スラッシュなし）
2. 物理パス: `backend` フォルダ（`web.config` あり）
3. 環境変数: **`DENSHI_WEB_ROOT_PATH=/E-Data`**
   - `backend/web.config` の `<environmentVariables>` に記載済み
   - NSSM サービスの場合:  
     `.\deploy\install-windows-service.ps1 -RootPath /E-Data`

### 動作確認

| URL | 期待 |
|-----|------|
| `http://サーバー/E-Data/api/health` | JSON（`root_path: "/E-Data"`） |
| `http://サーバー/E-Data/` | 品種タブ（EPC/NGK）が表示 |
| `http://サーバー/E-Data/static/js/app.js` | JS が返る |

品種タブが空・LOTが0件のまま → **JS/API が `/E-Data` 付きで届いていない**（今回の修正対象）。

### 注意

- トップは **`/E-Data/`**（末尾スラッシュ推奨）
- コード更新後は **IIS / サービスを再起動**

---

## IIS で常駐（任意・ルート公開）

1. Windows の「IIS の役割」→ Web サーバー + **アプリケーション開発** → **HttpPlatformHandler**
2. サイト物理パス = `backend` フォルダ（`web.config` がある場所）
3. `backend/web.config` の `processPath` を venv の `python.exe` に変更
4. アプリプール: 「詳細設定」→ ID は `ApplicationPoolIdentity` で可。`data` フォルダへ書き込み権限を付与
5. サイト起動 → `http://localhost/`（ポートは IIS サイトのバインドに合わせる）

開発用の `--reload` は **使わない**。

---

## トラブルシュート

| 症状 | 対処 |
|------|------|
| メンバーから開けない | **① `open-firewall-admin.bat` を管理者実行** ② 同じLANか（IPが 192.168.2.x など同一セグメント）③ ゲストWi-Fiの端末隔離 ④ `show-access-url.ps1` でIP再確認 |
| 404 on index.html | URL は `/` まで |
| 平坦度が取れない | ホストPCの ODBC / `.env` / SQL Server 到達 |
| データがバラバラ | メンバーPCでサーバーを起動していないか確認（ホストは1台だけ） |

---

## 変更履歴

| 日付 | 内容 |
|------|------|
| 2026-05-29 | 初版（LAN向け deploy スクリプト） |
| 2026-05-29 | Windowsサービス（NSSM / DenshiWeb）追加 |
