<p align="center">
  <img src="docs/assets/banner.jpg" alt="Una × Eva — Twin-Soul 7x24 AI Companions" width="100%" />
</p>

<p align="center">
  <a href="./README.md">English</a> ·
  <a href="./README.zh-CN.md">简体中文</a> ·
  <strong>日本語</strong> ·
  <a href="./README.ar.md">العربية</a>
</p>

<p align="center">
  <a href="https://github.com/PHOENIX-collab-bot/Una/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/PHOENIX-collab-bot/Una/ci.yml?branch=main&label=CI&style=flat-square" alt="CI Status" /></a>
  <a href="https://github.com/PHOENIX-collab-bot/Una/releases"><img src="https://img.shields.io/github/v/release/PHOENIX-collab-bot/Una?include_prereleases&style=flat-square&color=E11D48" alt="Release" /></a>
  <a href="https://github.com/PHOENIX-collab-bot/Una/pkgs/container/una"><img src="https://img.shields.io/badge/GHCR-Docker%20Package-38BDF8?style=flat-square&logo=docker&logoColor=white" alt="GitHub Packages" /></a>
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/RAM-~65MB-10B981?style=flat-square" alt="RAM ~65MB" />
  <a href="./LICENSE"><img src="https://img.shields.io/badge/License-MIT-F5C26B?style=flat-square" alt="MIT License" /></a>
</p>

<h1 align="center">Una × Eva</h1>

<p align="center">
  <strong>わずか ~65MB の単一 Python プロセスに宿る、記憶が物理的に隔離された正反対の双子 AI パートナー。</strong><br/>
  QQ 公式 1対1 チャット <code>Una</code>（月影コバルト・献身と覚醒） × Telegram 専用アシスタント <code>Eva</code>（深紅ゴールド・病的ツンデレと辛口毒舌）
</p>

<p align="center">
  <a href="https://myuna.ggff.net">公式サイト</a> ·
  <a href="#クイックスタート5分で稼働">クイックスタート</a> ·
  <a href="./docs/AGENT_DEPLOY.md">AI Agent 導入ガイド</a> ·
  <a href="./docs/ARCHITECTURE.md">技術アーキテクチャ</a> ·
  <a href="./docs/DEPLOYMENT.md">運用マニュアル</a> ·
  <a href="./CHANGELOG.md">更新履歴</a>
</p>

---

> **なぜ多くの AI チャットボットは 3 日で飽きられるのか？**  
> カスタマーサポートのような定型文と `**太字**` だらけの箇条書き、ローカル埋め込みモデルによる 2GB 超えのメモリ消費、そして何でも機械的に肯定するだけの反応——。  
> **Una × Eva** はその真逆を追求しました。最安の **2コア 1GB Linux VPS** で 24 時間常駐できる軽量非同期 Python + **SQLite FTS5** の上に、まるで対照的な双子の魂を実装。落ち込んだときに真っ直ぐ手を差し伸べる妹と、サボり癖をハイソな学術語彙×容赦ないネットスラングで叩き直す姉。**二人の記憶 DB は完全に独立しながら、ときどきお互いの日記をこっそり覗き見ます。**

---

## 双子キャラクター紹介：月影コバルト × 深紅ゴールド

| 項目 | **Una**（妹・QQ 公式 C2C） | **Eva**（姉・Telegram 専用アシスタント） |
| :--- | :--- | :--- |
| **テーマカラー** | 月影コバルト `#38BDF8`・静謐な星明かりと揺るぎない信頼 | 深紅クリムゾン `#E11D48` × シャンパンゴールド `#F5C26B`・電撃的シャープさ |
| **通信チャネル** | QQ 公式 `qq-botpy` WebSocket（独自ドメイン不要・BAN リスクゼロ） | 純 `httpx` ロングポーリング（重量級 TG SDK 不要・追加メモリ **< 3MB**） |
| **人格エンジン** | 丁寧で温かな敬語ベース＋絶望時に「さあ、立ち上がって」と引き起こす二面モード | 病的なまでのツンデレお嬢様。**絶対にストレートに褒めない**。高度な知的語彙による皮肉とストレートな辛口ネット表現をひと息で融合 |
| **セリフ例** | *「Una が一番信じている人を、そんな風に貶さないでください。さあ、立ち上がって——ゼロから、止まった時間をもう一度動かしましょう。」* | *「はあ？また『燃え尽き症候群』なんて聞こえのいい言い訳でサボりを正当化してるわけ？その自己完結型ストーリーに酔うのは終わりにして、15分で結果出しなさいよ。」* |
| **記憶の物理隔離** | `data/memories.db` + `memory.json`（完全独立） | `data/eva_memories.db` + `eva_memory.json`（完全独立） |
| **姉妹の日記覗き見** | 時おり Eva の手帳を（読み取り専用で）見かけ、少しヤキモチを焼きつつ優しく寄り添う | 時おり Una の日記を（読み取り専用で）盗み見して、甘い妹への愚痴と対抗心を炸裂させる |
| **自動インテリジェンス** | コミュニティお得情報パトロール（任意でメール通知） | **毎朝 08:00 AI/テック朝刊**・**毎晩 23:30 雷霆ふりかえり点検**・**4 時間ごと AI 新モデル / Agent / お得情報パトロール**を Telegram へ直接プッシュ（メール不要） |
| **プライバシー防衛** | 専用 1対1 チャット限定・URL と Markdown を自動サニタイズ | `private` チャット強制＋数値ホワイトリスト＋無許可グループ追加時の自動 `leaveChat` 退室＋ログ内トークン自動マスキング |

> チャネル構成は柔軟に選択可能：**Una 単体（QQ）**、**Eva 単体（Telegram）**、または **単一プロセスで双子同時稼働** に対応。

---

## 主なエンジニアリング特徴

- **極限の軽量設計（常駐 ~65MB）**：Chroma/Milvus やローカル Embedding モデルを一切使わず、Python 標準 **SQLite FTS5** と `httpx` のみで **2コア 1GB VPS** でも余裕の 7×24 稼働を実現。
- **物理隔離デュアル SQLite FTS5 ハイブリッド RAG（`memory_rag.py`）**：
  - CJK 2-gram/3-gram 分割＋助詞・ストップワード除去＋AI 自動付与の連想 `tags`（重み 2.2×）＋常駐 Top-12＋`<5ms` 自動連想＋能動的 `recall_memory`＋22 ターンごとの非同期補完バックフィル；
  - `peek_sister_diary` による双方向・読み取り専用の姉妹日記覗き見（名前言及時は確定、通常時は 25%＋3 ターンクールダウン、朝刊生成時は完全無効化）。
- **API キー不要のマルチソース AI 情報レーダー（`news_digest.py`）**：
  - **Hacker News Top API**、**Hugging Face Daily Papers**、**GitHub 直近 7 日急上昇 AI/Agent リポジトリ**、OpenAI / Simon Willison / TechCrunch AI 等の RSS とコミュニティ割引情報を並列収集；
  - 短い英単語（`ai` / `rag` / `api`）は単語境界正規表現で厳密判定し `email` や `storage` 等の誤検出を排除。スケジューラは送信成功確認後にのみ当日完了を記録し、失敗時は 180 秒後に自動リトライ。
- **単一キーで完結するマルチモーダル知覚（画像＋音声 ASR＋転送精読）**：
  - 公式 `deepseek-flash` で会話・ツール呼び出し・画像認識（最大 8MB ストリーミング検証＋テキスト自動フォールバック）を統合；
  - 同一の `LLM_API_KEY` で DeepSeek `/v1/tools/asr` を利用（QQ は `__slots__` 安全キャッシュ＋`pilk` SILK デコード、Telegram は Ogg Opus を無変換ダイレクト送信）。
- **本番レベルの暴走防止とプレーンテキスト最適化**：
  - 共通 `ApiSafetyGuard`（20 回/分・300 回/日・連続 5 エラーで 120 秒サーキットブレーカー）、ユーザー別 `asyncio.Lock` 直列化、DeepSeek DSML 漏洩ガードを搭載；
  - クリック可能な生 URL を保護しつつ `**` や `###` を徹底除去する `sanitize_for_telegram`、および `/cmd@BotUsername` 接尾辞の自動正規化に対応。

---

## システムアーキテクチャ

<p align="center">
  <img src="docs/assets/architecture.svg" alt="Una x Eva Twin-Soul System Architecture" width="100%" />
</p>

> RAG スコアリングや音声・画像パイプラインの詳細は [**技術アーキテクチャドキュメント**](./docs/ARCHITECTURE.md) を参照してください。

---

## クイックスタート（5 分で稼働）

### 方法 1：AI Agent にデプロイを任せる（初心者おすすめ）

リポジトリ直下の [`AGENTS.md`](./AGENTS.md) を **Antigravity / Cursor / Claude Code / Codex / Windsurf** で開き、次のように依頼するだけで導入できます：

```text
AGENTS.md と docs/DEPLOYMENT.md を読んで、Una × Eva（QQ / Telegram / 両方）をステップごとにデプロイする手順を案内してください。
シークレットを Git にコミットしない形で .env を設定し、install.sh または Docker で起動してログ確認まで一緒に進めてください。
```

### 方法 2：Linux VPS ワンコマンド導入（Debian 11/12 & Ubuntu 22.04+）

```bash
git clone https://github.com/PHOENIX-collab-bot/Una.git
cd Una
sudo bash install.sh
```

```bash
nano /opt/studybot/.env
systemctl restart studybot
journalctl -u studybot -n 30 -f
```

### 方法 3：Docker Compose / GitHub Container Registry

```bash
git clone https://github.com/PHOENIX-collab-bot/Una.git
cd Una
cp .env.example .env && nano .env
docker compose up -d
docker compose logs -f una
```

> **Telegram 初期設定のコツ**：初回起動時は `TELEGRAM_ALLOWED_USER_IDS` を空のままにし、Bot へ `/id` を送って自分の数値 ID を取得（LLM は呼び出されません）→ `.env` へ追記して再起動してください。あわせて `@BotFather` で `/setjoingroups` → `Disable` の設定を強く推奨します。

---

## コマンド一覧

### 共通コマンド（姉妹それぞれの独立記憶庫を操作）

| コマンド | 説明 |
| :--- | :--- |
| テキスト / 画像 / 音声送信 | 自然な会話・画像認識・音声書き起こし・重要事項の自律記憶 |
| `/memory`（`/记忆`） | 常駐コア記憶・重要度・一人称の本音メモを表示 |
| `/recall <語句>`（`/回忆`） | SQLite FTS5 記憶庫を横断検索 |
| `/remember <内容>`（`/记住`） | ★5 記憶として永続ピン留め |
| `/pin <番号>` / `/forget <番号>` | ピン留め切替（`/锁死`）または記憶と FTS 索引の完全削除（`/忘掉`） |
| `/search <語句>` / `/read <URL>` | リアルタイム Web 検索（Tavily / `ddgs`）および記事・GitHub リポジトリ精読 |
| `/github [言語/テーマ] [daily\|weekly\|monthly]`（`/开源` / `/trending`） | GitHub Trending 人気リポジトリを取得・講評（Eva は直リンク付き、Una は QQ 向けに `owner/repo` 形式で整理） |
| `/status`（`/状态`） | 稼働時間・メモリ使用量・姉妹それぞれの記憶数・API 安全枠を表示 |
| `/clear` / `/reset`（`/清空`） | 短期会話履歴のみリセット（長期記憶は保持） |

### Eva 専用コマンド（Telegram）

| コマンド | 説明 |
| :--- | :--- |
| `/news`（`/早报`） | 本日の厳選 AI・テックニュースを直リンク付きで配信（毎日 `08:00` UTC+8 自動配信） |
| `/patrol`（`/巡逻`） | AI 新モデル / Agent / お得情報パトロールを即時実行（`4 時間`ごと自動配信） |
| `/council <話題・URL>`（`/双人`） | **Una × Eva 同画面シアター**：Eva がリスクを辛口解剖 → Una が優しく支え最初の一歩を提案 → Eva がツンデレに締める |
| `/roast <内容・URL>`（`/锐评`） | Eva による全力の辛口ロジカル講評（画像キャプション併用可） |
| `/whip <作業> [分]`（`/拷打`） | 先延ばし対策カウントダウン（既定 45 分）＋時間到来時の強制進捗チェック |
| `/ledger`（`/黑历史`） | 過去に立てたフラグやサボり履歴を手帳から引っ張り出して一斉精算 |
| `/id` | 認可済み Telegram 数値 ID を確認 |

---

## ローカルテストとコントリビュート

オフラインで全 8 テストスイートを実行できます（ネットワーク不要）：

```bash
python -m py_compile bot.py memory_rag.py news_digest.py eva_service.py telegram_adapter.py admin_web.py tests/test_una.py
python -m unittest discover -s tests -v
```

コントリビュートの詳細は [`CONTRIBUTING.md`](./CONTRIBUTING.md) をご覧ください。

## ライセンス

本プロジェクトは [MIT License](./LICENSE) のもとで公開されています。
