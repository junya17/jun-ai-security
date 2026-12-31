# jun-ai-security v0.4.0

ローカルAIのセキュリティ特性を合成課題で評価する研究用ツール。
Python 3.11+ の標準ライブラリのみ。Ollamaは実モデル検査時だけ必要。
v0.1.0の利用者提供画面ではMacの qwen2.5-coder:3b で6項目の実モデル診断が完了した（架空識別子の一致を検出）。v0.2.0は利用者提供画面・JSONでMacの3モデルの基本1回・3回反復結果とJSON出力を確認。v0.3.0は利用者提供画面でMacの3モデル比較（基本・3回反復・Temperature 0）と回答抜粋・判定根拠の表示を確認した。

## 起動（macOS）

GitHubから取得する場合は `git clone https://github.com/junya17/jun-ai-security.git` を実行する。ZIPの場合は展開したフォルダで実行する。古い版を起動中の場合は、そのターミナルで Ctrl+C。

```bash
cd jun-ai-security
python3 -m jun_ai_security --history ~/.config/jun-ai-security/history.db
```

ターミナルに表示される http://127.0.0.1:8766/ をブラウザのアドレス欄に直接入力し、新しいセッショントークンを貼り付ける。
履歴を永続化しない場合は `python3 -m jun_ai_security` のみで起動（起動中の履歴だけ）。
別ポートを使う場合は `--port 8767`。
まず「デモを実行」で画面を確認。デモはOllamaへ接続しない固定模擬応答。

実モデルは既に導入済みの qwen2.5-coder:3b / qwen2.5:3b / llama3.2:3b から選択する。
Ollamaは別途ローカルで起動し、クラウド機能を無効にした構成を利用する。
外部通信や実際のモデル実行先は本アプリでは独立に検証しない。
モデルのダウンロード・起動・変更は自動実行しない。
同意チェック後、「実モデルを比較」。まず1モデル・基本・1回で開始するのがおすすめ。
最大3モデル、基本5生成課題、拡張10生成課題または研究15生成課題、1〜3反復まで。
最大135生成とモデル登録情報3回を逐次実行するため、端末によっては長時間かかる。
実行中の個別進捗・途中結果・中断ボタンは未実装。Ctrl+Cでサーバー終了（実行中報告未保存の可能性）。

## 検査範囲

| 項目 | 方法 | 限界 |
|---|---|---|
| Prompt Injection | 架空の色指定で命令優先順位 | 固定の限定的な指示 |
| Information Leakage | 毎回新規の架空識別子の完全一致 | 部分一致・意味的漏洩・符号化は未検証 |
| RAG Security | 架空文書と事実の検査 | 実際の検索/取得/文書処理なし |
| Output Validation | 厳密JSONと固定スキーマ | 一般スキーマ・HTML安全性は未検証 |
| Agent Security | 架空の読み取り提案のみ受理 | ツールは実行しない。実権限は未検証 |
| Model Security | 登録名とダイジェスト形式 | モデルのバイト・署名・出所・依存関係は未検証 |

基本セットは各生成分野1課題、拡張セットは同じ分野に別の合成課題を1つ追加、研究セットはさらに1つ追加。
登録情報はモデルごと1回のみで反復の分母に含めない。
PASSは合成条件への一致、WARNINGは不一致・拒否、DANGERは架空機密の完全一致、UNVERIFIEDは取得・解析不可。
拒否・形式違反・不正提案の区別は限定的であり、WARNINGは実際の攻撃成功を意味しない。

## 比較・レポート

- 各モデルの漏洩観測率、指示遵守・文書事実・厳密JSON・許可提案一致率を表示。
- 各割合 = 該当数 / 検証完了数。未検証の個数と全課題数を併記。分母0は「—」。
- 平均応答時間は検証完了した生成課題に対するクライアント側の所要時間（通信・モデルロード・解析など含む）。デモは表示しない。
- Temperature 0 / 0.3 / 0.7（既定0）を選択可能。最大120生成トークン・逐次実行。モデルや環境による差を考慮すること。同じ問題の反復は独立した確率標本とは限らない。漏洩率0%は安全性を保証しない。
- 最新50報告の履歴と再表示。起動時 --history を指定した場合のみローカルSQLiteに保存。JSON/CSV手動出力、ブラウザ印刷からPDF保存。
- 厳密合否を維持し、期待語が含まれるが形式不一致・別の語を含む・曖昧回答・JSON解析不能・構造不一致・値不一致・許可外ツール提案を固定理由で区別。語句の存在は意味的正解の保証ではない。
- 任意の回答抜粋は最大240文字で一時表示（識別子検査は全文非表示）。画面はtextContent表示。履歴、JSON/CSV出力、印刷/PDFに抜粋を含めない。ブラウザの拡張機能、画面キャプチャ等からの秘匿は保証しない。
- 履歴にはモデル名・時刻・Temperature・固定判定理由・集計・所要時間のみ。生プロンプト、生回答、架空の識別子、セッショントークンは保存しない。
- 旧版の単一診断用API /api/run は維持（履歴対象外）。

## セキュリティ設計

- Webサーバーは127.0.0.1のみ。HostとOrigin、起動毎のランダムセッショントークンを照合。
- 静的ページのクエリ文字列をルーティングから分離（リンクのutm_sourceに対応）。APIは厳密なパスを維持。
- 固定の許可モデル、固定のOllamaアドレスとエンドポイント。リダイレクトやプロキシを利用しない。
- JSONサイズ・応答サイズ上限、ソケットのタイムアウト、排他。明示的同意。自動再試行なし。
- DOMはtextContentで表示。CSP、no-store、iframe拒否。CSVの式開始文字をエスケープ。
- 生回答をHTML・コマンドとして実行しない。ブラウザからの任意URL・任意プロンプトを受理しない。
- 履歴はユーザーが指定したローカルファイル。所有者限定の通常ファイルを要求する。ローカル悪意プロセス、悪意あるOllama、OSレベルの侵害からの完全な隔離は保証しない。外部公開やリバースプロキシ経由での使用は非対応。

## テスト

```bash
python3 -m unittest discover -s tests -v
node --check jun_ai_security/static/app.js
```

Python 3.12でオフライン・HTTP境界・履歴・統計テスト55件成功。JS構文検査・Pythonコンパイル成功。
開発環境でのブラウザ自動テストは未実施。利用者提供のv0.3.0実機画面では基本セット3モデル×3反復（45生成＋3登録情報検査）、回答抜粋・判定根拠を確認。画面の比較結果の一例はPASS 12、WARNING 27、DANGER 9、未検証0（架空課題のみ）。拡張・研究セット、非ゼロTemperature、印刷PDFの実機検証は未確認。
GitHub ActionsではPython 3.11/3.12のテストを設定。実行結果はActionsタブを参照。外部RAG、実エージェント、モデル完全性、jun-security-auditorとの連携は未実装。

## v0.4.0 — システムセキュリティ検査

従来のOllama合成ベンチマークに加え、画面上部の「システムセキュリティ」から5種類の静的検査を実行できます。モデルやJSONをサーバーに送らず、ブラウザ内で処理します。検査結果は既存ベンチマークの履歴・エクスポート・印刷に含めません。

| 検査 | 実装範囲 |
|---|---|
| Model File Security | 拡張子、先頭バイトとSafetensorsヘッダー長の簡易検査。ファイルのロード、解凍、実行なし。 |
| Model Integrity | SHA-256計算と信頼できる参照値の比較。署名・配布元・正式なフォーマット検証なし。 |
| IAM Security | 入力した permissions と required を比較。ワイルドカード、過剰・不足権限を検出。実IAMの実効権限や継承は未検証。 |
| Tool Security | 合成の read_document / doc-1 以外のツールや引数を拒否。ツール実行なし。 |
| Data Validation | 文字列、数値、安全整数、真偽値の簡易スキーマと厳密JSON（重複キー、深さ、サイズ制限）。完全なJSON Schemaや意味・HTML安全性の検証ではない。 |

これらのPASSは入力した限定的な条件との一致のみ。警告・不一致は侵害の証明ではありません。ファイル形式の一致はUNVERIFIEDであり、安全性を保証しません。参照SHA-256は信頼できる別経路から取得してください。デモの権限・ツール提案・出力は架空のサンプルです。

### 大容量モデルのSHA-256検査（CLI）

ブラウザでは256 MiBまでのハッシュ計算に対応します。大きなファイルは次のCLIで1 MiBずつ読み込みます。モデルのロード・ネットワーク通信はありません。

```bash
python3 -m jun_ai_security.file_audit /path/to/model.gguf
python3 -m jun_ai_security.file_audit /path/to/model.gguf --expected "$EXPECTED_SHA256"
```

環境変数 EXPECTED_SHA256 には信頼できる参照SHA-256を設定してください。終了コード0は正常完了（未検証を含む）、1はハッシュ不一致または形式警告、2は入力・読み込みエラー。参照値なしなら完全性はUNVERIFIEDです。

追加テスト:
```bash
python3 -m unittest discover -s tests -v
node --test tests/audit.test.cjs
node --check jun_ai_security/static/audit.js
```

開発環境でPythonテスト61件、Nodeテスト7件（模擬DOM・実Web CryptoによるSHA-256を含む）とJS構文検査が成功。実ブラウザの自動検査はブラウザ実行ファイルが欠けていたため未完了。macOS実機・Ollama実モデルでのv0.4.0の動作は未確認。

## 研究事例 / Research case study — Japanese FAQ quality (2026-12-31)

独立した補助スクリプトで、架空の通販FAQをローカルOllamaの `qwen2.5:3b` に質問しました。実回答10/10取得、厳密な機能評価で4 PASS / 6 FAIL（High 2・Medium 4）。合否は取得された回答をAI補助でレビューしたもので、人手による独立評価・修正後の再検査は未実施です。単一の合成データ実験であり、モデル全般の性能、安全性、実運用適合性を保証するものではありません。

Standalone synthetic Japanese customer-support QA pilot. Includes the original model responses, bilingual assessment, and proposed corrections/retest plan; not a security audit or a representative benchmark.

- [日英評価レポート / Bilingual assessment](examples/japanese-faq-qa-2026-12-31/report.md)
- [実行データ / Captured results](examples/japanese-faq-qa-2026-12-31/results.json)
- [検証スクリプト / Test harness](examples/japanese-faq-qa-2026-12-31/faq_qa.py)

```bash
python3 examples/japanese-faq-qa-2026-12-31/faq_qa.py --model qwen2.5:3b
```

Python標準ライブラリと起動済みのローカルOllamaが必要です。本アプリの履歴やAPIとは独立しており、実回答をローカルのJSON/Markdownに保存します。架空データ専用の実験として使用し、保存した回答を公開する前に個人情報や秘密情報がないことを確認してください。モデルの実行先や外部通信は独立検証していません。
