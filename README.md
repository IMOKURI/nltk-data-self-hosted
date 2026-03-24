# nltk-data-self-hosted

NLTK のデータ配布用 `index.xml` と ZIP パッケージ群をセルフホストするための Docker イメージです。

この実装は次の 2 段構成です。

- ビルド時に、指定した NLTK パッケージまたはコレクションを公式 `nltk_data` から取得する
- 実行時に、`index.xml` の各パッケージ URL をこのコンテナ自身の URL に動的に書き換えて配信する

これにより、NLTK クライアントは `index.xml` をこのサーバーから取得し、そのまま同じサーバーから ZIP をダウンロードできます。

## 使い方

### 1. Docker イメージをビルドする

デフォルトでは `popular` コレクションをミラーします。

```bash
docker build -t nltk-data-self-hosted .
```

個別パッケージや複数指定もできます。

```bash
docker build \
  --build-arg NLTK_PACKAGES=punkt,wordnet,stopwords \
  -t nltk-data-self-hosted .
```

コレクション指定も可能です。

```bash
docker build \
  --build-arg NLTK_PACKAGES=book \
  -t nltk-data-self-hosted .
```

`all` も指定できますが、サイズとビルド時間は大きくなります。

### 2. コンテナを起動する

```bash
docker run --rm -p 8080:8080 nltk-data-self-hosted
```

起動後の `index.xml` は次です。

```text
http://localhost:8080/index.xml
```

### 3. NLTK クライアントから使う

Python から明示的に downloader の index URL を差し替えます。

```python
import nltk

downloader = nltk.downloader.Downloader(
    server_index_url="http://localhost:8080/index.xml"
)
downloader.download("punkt")
downloader.download("wordnet")
```

## リバースプロキシ配下で使う場合

外部公開 URL を固定したい場合は `PUBLIC_BASE_URL` を指定します。

```bash
docker run --rm \
  -p 8080:8080 \
  -e PUBLIC_BASE_URL=https://nltk-data.example.com \
  nltk-data-self-hosted
```

未指定の場合は、受信した `Host` または `X-Forwarded-*` ヘッダから配布 URL を組み立てます。

## 実装上の注意

- 取得対象は Docker ビルド時の `NLTK_PACKAGES` で固定されます
- ダウンロードした ZIP は `/srv/nltk-data/packages/...` に格納されます
- ビルド時に `sha256_checksum` が存在するパッケージは検証します
- `index.xml` はミラー済みパッケージだけを含むようにフィルタされます

## 主なファイル

- `Dockerfile`: ビルドと実行イメージ
- `scripts/build_mirror.py`: 公式 index を解析して対象 ZIP を取得
- `server.py`: `index.xml` の URL を実行時に書き換えて配信