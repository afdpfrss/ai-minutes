# ai-minutes

会議の音声から、**文字起こし・要約・決定事項・ToDo(担当・期限)**を自動で作る AI 議事録ツールです。結果は Markdown / Word(docx)/ PDF で出力できます。Web 画面と CLI の両方で使えます。

![トップ](docs/images/01-hero.png)

| 進み具合(文字起こし → 要約 → ToDo) | 結果(要約・決定事項・ToDo のカード) |
|---|---|
| ![](docs/images/03-progress.png) | ![](docs/images/04-result.png) |

| 再生位置と連動する文字起こし(行を押すとその位置から再生) | スマホ | PDF 出力 |
|---|---|---|
| ![](docs/images/05-transcript-sync.png) | ![](docs/images/06-mobile.png) | ![](docs/images/04-pdf-output.png) |

## こんな業務・ご依頼に

- **会議・打ち合わせの議事録づくりを自動化したい**(録音を入れるだけで、要約と ToDo の一覧ができる)
- **インタビュー・セミナー・コールセンター録音の文字起こし**を社内で、または自社の環境で行いたい(音声を外部に出さない構成も可)
- **ChatGPT / Claude / Gemini など生成 AI を業務ツールに組み込みたい**(接続先を環境に合わせて差し替え)

## アピールする技術

| 技術 | この作品での使いどころ |
|---|---|
| 音声認識(whisper.cpp) | ローカルで動く文字起こし。発言ごとのタイムスタンプつき。クラウド版(OpenAI Whisper API)にも差し替え可 |
| 生成 AI(LLM) | 要約・決定事項・ToDo(担当・期限)の抽出。JSON で受け取り、構造を検証して整形 |
| LLM の差し替え | Ollama(ローカル)/ OpenAI / Claude / Gemini を環境変数で切り替え。API キーはコードに書かない |
| 長文の分割要約(map-reduce) | 長い会議は発言の区切りで分割して要約し、あとで統合。重複する ToDo は1つに |
| Python / FastAPI | アップロード・非同期処理・進み具合の取得・ダウンロードの API |
| 帳票出力 | python-docx(Word)・reportlab(PDF、日本語フォント埋め込み不要の CID フォント)・Markdown |
| FFmpeg | wav / mp3 / m4a / 動画など、さまざまな形式を文字起こし用に変換 |
| テスト(pytest) | 30 件超。外部 API はモックで検証(キー・通信不要) |
| Docker / VOICEVOX | サンプル音声の作成(架空の会議を話者を変えて読み上げ) |

## 機能一覧

- 音声のアップロード(ドラッグ&ドロップ)→ 進み具合(文字起こし → 要約 → ToDo の3段階のアニメーション)→ 結果の表示 → Markdown / Word / PDF のダウンロード
- 結果は要約・決定事項・ToDo のカードで表示。文字起こしは音声プレーヤーと連動(再生中の行が光り、行を押すとその位置から再生)
- 画面: 写真を使ったトップ、スクロールに合わせたフェードイン・視差、スマホ対応、`prefers-reduced-motion` で動きを停止(Lighthouse はローカルで Performance 100 / Accessibility 98 / Best Practices 96 / SEO 100 を確認)
- 文字起こし(タイムスタンプつき)、要約、決定事項、ToDo(担当・期限。分からないものは「未定」)
- 用語集(人名・社名・専門用語)を渡して、聞き間違いを減らす(`--glossary` / `AIM_GLOSSARY`)
- CLI: `python -m app.cli 音声ファイル --out out --format md,docx,pdf`
- 文字起こしと LLM の接続先を切り替え(下の表)

| 切り替え | 環境変数 | 選択肢 |
|---|---|---|
| 文字起こし | `AIM_STT` | `whisper-cpp`(既定)/ `openai`(`OPENAI_API_KEY`) |
| 要約・抽出 | `AIM_LLM` | `ollama`(既定、`OLLAMA_MODEL`)/ `openai` / `anthropic` / `gemini`(各 `*_API_KEY`、`*_MODEL`) |

## 使い方

必要なもの: Python 3.11 以上、FFmpeg、whisper.cpp(`brew install whisper-cpp` で `whisper-cli`)、Ollama(`ollama pull qwen2.5:3b`)。

```sh
python -m venv .venv && .venv/bin/pip install -e ".[dev]"
scripts/download_model.sh                      # 文字起こしモデル(small、約470MB)を models/ に取得
.venv/bin/python -m app                        # Web 画面 http://127.0.0.1:4316/
.venv/bin/python -m app.cli samples/meeting.wav --out out   # CLI
```

クラウドで動かす例(API キーは環境変数で渡す):

```sh
AIM_STT=openai AIM_LLM=anthropic OPENAI_API_KEY=... ANTHROPIC_API_KEY=... python -m app
```

## 構成

```
app/
  transcribe.py  文字起こし(whisper.cpp / OpenAI Whisper API)
  llm.py         LLM クライアント(Ollama / OpenAI / Claude / Gemini)
  summarize.py   分割 → 部分要約 → 統合、JSON の検証と整形
  export.py      Markdown / docx / PDF / JSON
  pipeline.py    音声 → 議事録(Web と CLI が共有)
  web.py         FastAPI(POST /api/jobs、GET /api/jobs/{id}、GET /api/jobs/{id}/audio(画面の再生用)、GET /api/jobs/{id}/download/{fmt})
  cli.py         コマンドライン
  static/        画面(依存ライブラリなしの HTML/JS)と写真(WebP、`CREDITS.md` に出典)
scripts/         サンプル音声の作成、モデル取得、スクリーンショット
samples/         架空の会議の音声と出力例
tests/           pytest
```

設計の要点: 文字起こし・LLM は小さなインターフェース(`transcribe()` / `complete_json()`)だけに依存するので、別のサービスへの差し替えは1クラスの追加で済みます。LLM の出力は壊れた JSON や型違いでも落ちないよう検証・正規化します。

## テスト

```sh
.venv/bin/python -m pytest
```

分割(長い会議・1発言が長すぎる場合)、抽出結果の構造(型の崩れ・「不明」の正規化・重複の除去)、各出力形式(docx は読み戻して確認、PDF の妥当性)、各 LLM / 文字起こし API のリクエスト形式(モック)、Web API(アップロード → 完了 → ダウンロード、音声の再生、エラー)、CLI を確認しています。

実際の動作確認: サンプル音声(約1分10秒)を whisper.cpp(small)+ Ollama(qwen2.5:3b)で最後まで処理し、画面・出力ファイルを確認しました(ノート PC で約70秒、すべてローカル)。

### 精度についての正直なメモ

- 文字起こしは概ね正確でしたが、同音の語を取り違えることがあります(例: 「テスト」→「ゲスト」「司会」→「視界」)。用語集の指定で一部は改善します(「広報」「チラシ」は直りました)。より高い精度が必要なら、モデルを large 系や OpenAI Whisper API に切り替えてください。
- 話者の区別(誰が話したか)はしていません。担当者は、発言の中で名前が出てきた場合だけ拾います。
- 小さなローカル LLM(3B)は、期限を取り違えることがあります(サンプルでも1件発生)。重要な議事録は人が確認する前提の下書きとして使い、精度が必要な場合は Claude / GPT などのクラウド LLM に切り替えてください。

## サンプル音声について

`samples/meeting.wav` は**架空の会議**です。台本を書き、VOICEVOX ENGINE で話者を変えて読み上げ、FFmpeg でつないで作りました(`scripts/make_sample.py`)。登場人物・会社・日付はすべて架空です。

音声クレジット: **VOICEVOX:ずんだもん / VOICEVOX:四国めたん / VOICEVOX:春日部つむぎ**

## 制作について

個人制作(Suno12)。設計・実装に Claude Code(AI)を活用しています。ご依頼はクラウドワークス / ランサーズ / ココナラの Suno12 まで。

写真: Unsplash License(`CREDITS.md`)。

ライセンス: 閲覧のみ・無断利用禁止(`LICENSE` を参照)
