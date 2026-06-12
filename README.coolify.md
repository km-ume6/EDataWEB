# Coolify デプロイ手順

## 1. 依存関係
- Dockerfile をルートに追加済み
- docker-compose.yml をルートに追加済み

## 2. Coolify での設定
1. Coolify で新規サービスを作成
2. Git リポジトリを接続
3. Build Context: リポジトリのルート
4. Dockerfile: Dockerfile
5. Port: 8000  (または Coolify 側で任意ポートに変更)
6. Start Command: 既定の `CMD` を使うか、`python -m uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}` を指定

## 3. 環境変数
- `PORT` : 公開ポート（例: `8000`）
- `DENSHI_WEB_ROOT_PATH` : ルート配下で公開する場合のみ設定（例: `/E-Data`）

## 4. 動作確認
- `http://<your-host>/api/health`
- 期待値: `{"status":"ok", ...}`

## 5. 備考
- SQLite はコンテナ内の `/app/backend/data/denshi.db` に保存されます
- 永続化が必要ならボリュームを追加してください
