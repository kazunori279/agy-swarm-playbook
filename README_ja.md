# agy swarm playbook

[English](README.md) | 日本語

![agy swarm playbook の全体像：GitHub の issue、/swarm のワーカーとレビュー担当、main、動いているアプリ、新しい issue を立てる UX sweep](docs/images/overview-ja.png)

[agy](https://antigravity.google) の `/swarm` を、数分ではなく何時間も動き続ける開発チームとして使うための手引きです。12 時間のベンチマークを何度も走らせて効いた方法を、agy のスキルにまとめました。5 分で試せる例と、92 件の issue がある実際のプロジェクトも付けています。

> **注：** これは個人のプロジェクトで、Google の公式製品ではありません。Google によるサポートや保証はありません。

> `/swarm` は、数分から数時間で終わる広い仕事のための作りです（ドキュメントは、それを典型的な仕事の長さとしています）。backlog 全体に 12 時間広げると、まとめ役が詰まり、掲示板があふれ、次の仕事を誰も見つけなくなります。直すべきはプロンプトではなく、状態と決まった処理を swarm の外に出すことです。

## 5 分で試す

`agy`、ログイン済みの `gh`、`git`、Python 3.10 以上が要ります。

```bash
git clone https://github.com/kazunori279/agy-swarm-playbook
cd agy-swarm-playbook
tools/new_project.sh examples/01-hello-swarm/template examples/01-hello-swarm/backlog.md <you>/hello-swarm --private
cd hello-swarm && agy
```

[examples/01-hello-swarm](examples/01-hello-swarm/README.md) にある `/swarm` の行を貼り付けます。ワーカーが #1 を確保し、レビュー担当が承認し、`land.sh` が数秒だけロックを取り、そのあと 3 人のワーカーが #2〜#4 を自分で並行して取っていく様子が見られます。完了すると、`main` で `make verify` が通り、5 件の issue がすべてクローズされます。

## 全体の流れ

```mermaid
flowchart LR
  Coord["まとめ役<br/>ワーカーを足す・止める<br/>sweep を起動する<br/>自分では作業しない"]
  Issues[("1 GitHub の issue<br/>仕事の一覧")]
  subgraph Fix["/swarm が直す"]
    direction TB
    Workers["2 issue ワーカー<br/>自分で issue を確保し<br/>ブランチ・実装・テスト"]
    Rev["3 レビュー担当<br/>すべての差分を読む"]
    Workers -- "[review] #N" --> Rev
    Rev -- "承認" --> Workers
  end
  Main[("4 main<br/>マージは 1 件ずつ")]
  App["5 動いているアプリ"]
  Sweep["6 UX sweep<br/>run_workflow が探す<br/>80 分に 1 回まで"]
  Issues -- "ready.sh<br/>claim.sh" --> Workers
  Workers -- "land.sh" --> Main
  Main -- "デプロイ" --> App
  App -- "利用者として試す" --> Sweep
  Sweep -- "新しい issue" --> Issues
  Coord -.-> Fix
  Coord -.-> Sweep
  classDef store fill:#e8f0fe,stroke:#4285f4,color:#174ea6
  classDef find fill:#fef7e0,stroke:#f9ab00,color:#7a4f01
  classDef fix fill:#e6f4ea,stroke:#34a853,color:#0d652d
  classDef coord fill:#f1f3f4,stroke:#5f6368,color:#202124
  class Issues,Main,App store
  class Sweep find
  class Workers,Rev fix
  class Coord coord
```

効いているのは、次の 3 つです。

1. **状態は掲示板の外に置く。** 仕事の一覧は GitHub の issue、担当の確保はラベル、依存は `Blocked by: #N` の行で持ちます。掲示板には `[review] #12` や `[merged] #12` のような 1 行の合図だけを流します。
2. **決まった処理はコード、判断だけモデル。** 担当の確保、マージの順番、確かめ、デプロイはスクリプトにします。ワーカーは実装し、レビュー担当 1 人が差分を判断します。
3. **swarm が直し、workflow が探す。** ワーカーは backlog を片付けます。時間を区切った UX の sweep（`run_workflow`）が、動いているアプリを試して見つけた問題を新しい issue にするので、チームの仕事が尽きません。

## 11 の原則

| # | 原則 | ないと何が起きるか |
|---|---|---|
| 1 | **状態は掲示板の外に置く**（issue、ラベル、git） | 仕事の一覧がまとめ役の文脈にしかなく、最初の圧縮で消える |
| 2 | **決まった処理はコード、判断だけモデル** | LLM のまとめ役が止まると全体が止まる（ある回は 103 分止まった） |
| 3 | **ワーカーが次の issue を自分で取る** | 割り当て待ちとマージのコンフリクト（84 回中 47 回が、0 回になった） |
| 4 | **直す役と探す役を分ける** | seed の backlog が尽きると手が空く（動くワーカー 1〜1.6 本、新しい issue 3 件 対 37 件） |
| 5 | **まとめ役は自分で作業しない** | 文脈が膨らんで遅くなり、見張られていない swarm が静かに止まる |
| 6 | **レビューはロックの前、ロックの中はすばやい確かめだけ、push の後に確かめ直す** | ロックが詰まる。きれいに見えたリベースで本番が壊れる（一度は 58 分） |
| 7 | **少しずつ増やし、上限を決め、ワーカーを入れ替える** | quota の取り合いで全員が遅くなる。長く動いたワーカーの方針がぶれる（圧縮 28 回） |
| 8 | **決めごとは仕様に、事故の教訓は AGENTS.md に書く** | 仕様が決めていないところでワーカーの選択がばらつく。同じ不具合が戻ってくる |
| 9 | **新しい目で判定する**（スクリーンショット、別のエージェント） | 「地図あり」と 10 時間報告し続ける一方で、レビューは空白の地図を見ていた |
| 10 | **エージェント用の環境を分ける** | エージェントが人のデータを消したり、接続を奪い合ったりする |
| 11 | **作る前に仕様を Lean で確かめる** | 仕様の穴をワーカーがそれぞれ推測で埋める。矛盾が何時間も後に不具合として出てくる |

理由と数字は [`principles.md`](.agents/skills/swarm-playbook/references/principles.md) にあります（英語）。

## issue の一生

```mermaid
sequenceDiagram
  autonumber
  participant W as dev-3
  participant GH as GitHub
  participant R as レビュー担当
  participant L as マージのロック
  participant M as main
  W->>GH: ready.sh、続けて claim.sh 12 dev-3（ref refs/claims/12、ラベル claimed:dev-3）
  W->>W: git switch -c issue-12 origin/main、実装、テスト
  W->>GH: ブランチ issue-12 を push
  W->>R: @reviewer [review] #35;12 issue-12
  R->>R: issue と差分を、仕様と AGENTS.md に照らして読む
  R-->>W: [reviewed] #35;12 approve、または file:line で直す点
  W->>W: land.sh 12：リベースと重い確かめ（ロックの外）
  W->>L: 取得（LOCK_IN）
  W->>M: リベース、すばやい確かめ、Fixes #35;12 で push
  W->>L: 解放（LOCK_OUT、数秒後）
  W->>W: push したものを重い確かめでもう一度
  M-->>GH: issue #35;12 が閉じる
  W->>GH: ready.sh で次の issue を確保（まとめ役は不要）
```

## まとめ役のループ

```mermaid
flowchart TB
  Wake(["掲示板か sweep の終わりで<br/>起こされる"]) --> Fill{"着手できる issue が<br/>空いたワーカーより多い？"}
  Fill -- はい --> Add["ワーカーを足す<br/>（最初は 12、10 分ごとに +6、<br/>全体で 30 まで）"]
  Fill -- いいえ --> Stuck
  Add --> Stuck{"承認から 30 分<br/>マージされていない？"}
  Stuck -- はい --> Take["新しいワーカーに渡す：<br/>承認済みのブランチをマージ"]
  Stuck -- いいえ --> Retire
  Take --> Retire{"[idle] か [retire]<br/>の投稿がある？"}
  Retire -- はい --> Kill["止めて確保を外し、<br/>仕事があれば補充"]
  Retire -- いいえ --> Sweep
  Kill --> Sweep{"sweep の時間？"}
  Sweep -- はい --> Launch["run_workflow ux_sweep.py"]
  Sweep -- いいえ --> End(["ターンを終える"])
  Launch --> End
```

## このリポジトリの中身

```
.agents/skills/swarm-playbook/     agy のスキル（これを含むプロジェクトで agy を動かすと使える）
  SKILL.md                         まとめ役の手順
  references/briefs.md             ワーカーとレビュー担当に渡す指示
  references/principles.md         各ルールの理由とベンチマークの数字
  scripts/ready.sh                 着手できる issue を優先度順に出す
  scripts/claim.sh                 refs/claims/N を作って issue を確保する。何人来ても 1 人だけが勝つ
  scripts/release.sh               確保を解放する（自分の ref だけを消す）
  scripts/land.sh                  リベース、確かめ、ロック、すばやい確かめ、push、確かめ直し
  scripts/ux_sweep.py              探す役：上限を組み込んだ run_workflow のスクリプト
  scripts/spec_check.py            仕様チェック：仕様を Lean のモデルに書く run_workflow のスクリプト
  scripts/lean_gate.sh             Lean のモデルの合否を決める（ビルド、sorry/axiom なし、公理の監査、カーネルでの再検査）
  scripts/spec_publish.py          モデルのプルリクエストを作り、spec-gap の issue を登録する
  templates/                       自分のプロジェクトを始めるための AGENTS.md、sweep.md、spec_check.md
tools/
  new_project.sh                   テンプレートから GitHub のリポジトリを作り、スキルを入れ、backlog を issue にする
  seed_issues.py                   backlog.md を「Blocked by:」付きの issue #1..#N として登録する
  swarm-dash/                      手元で動くダッシュボード：健全さ、仕事の流れ、マージの列、掲示板、費用、品質
tests/test_lean_gate.py            証明なしで lean_gate.sh を通す既知の方法がすべて落ちることを確かめる
tests/test_ready.py                ready.sh と ux_sweep.py の「着手できる」の判定が一致し、仕事の順番が正しいことを確かめる
examples/
  01-hello-swarm/                  issue 5 件、約 5 分、Python の標準ライブラリだけ
  02-live-ai-concierge/            本番の例：仕様、UI のスクリーンショット 12 枚、雛形、92 件の backlog
```

## 試す

**1. 5 分で試す。** 上の [5 分で試す](#5-分で試す) を見てください（詳細は [examples/01-hello-swarm](examples/01-hello-swarm/README.md)）。

**2. 実際のプロジェクト。** [examples/02-live-ai-concierge](examples/02-live-ai-concierge/README.md) は、音声のコンシェルジュ（Gemini Live API、ADK、地図、経路、天気、検索）を、雛形と 92 件の issue から作ります。まずは「P0 の issue だけ」で始めてください。

**3. 自分のプロジェクト。** `.agents/skills/swarm-playbook/` を自分のリポジトリの `.agents/skills/` にコピーし、テンプレートから `AGENTS.md` と `.agents/swarm/sweep.md` を作ります。`make verify` と `make verify-fast` を用意し（または `land.sh` 用に `VERIFY` と `VERIFY_FAST` を設定し）、`tools/seed_issues.py` で backlog を issue にして、swarm-playbook スキルに触れた `/swarm` の行で始めます。skill は Web アプリを前提にしていません。sweep は `sweep.md` に書いた試し方（UI、CLI、HTTP API、ライブラリ）で試します。LLM やライブ API を呼ぶプロジェクトでは、`sweep.md` の「Real-service checks」と `make verify-live` も用意してください。にせもののモデルを使うテストでは、本物のモデルがどう判断するかはわかりません（[principles.md](.agents/skills/swarm-playbook/references/principles.md#check-a-models-decisions-against-the-real-model)、英語）。

## 長時間の実行の前に

- [ ] 優先度のラベルと `Blocked by:` の行が付いた issue がある。`ready.sh` で今始められるものが出る
- [ ] `make verify` がネットワークも資格情報もなしで通る。`make verify-fast` は 1 分以内で、過去に本番を止めた失敗のスモークテストを含む
- [ ] すべてのエージェントが守るルールを書いた `AGENTS.md` がある
- [ ] 品質に効く選択（使うサービス、データの出どころ、エラー時の振る舞い）を仕様が決めている
- [ ] アプリがあるなら、エージェント専用のデプロイ先がある
- [ ] 試し方と journey の一覧を書いた `.agents/swarm/sweep.md` がある
- [ ] LLM やライブ API を呼ぶなら、`sweep.md` に本物のサービスでの確かめがあり、`make verify-live` がある
- [ ] 途中で資格情報が切れない。12〜30 体のエージェントに足りるモデルの quota がある
- [ ] `swarm-dash` を動かしている（`python3 tools/swarm-dash/swarm_dash.py serve`）。実行の記録が残っていく

## swarm を見守る

Swarm UI では掲示板と、誰が誰を待っているかが見えます。`tools/swarm-dash` は、そこで見えないものを足します。swarm が健全か、仕事が流れているか、いくらかかっているか、です。長い実行の前に、プロジェクトの作業コピーで起動してください。

```bash
python3 /path/to/agy-swarm-playbook/tools/swarm-dash/swarm_dash.py serve
# http://127.0.0.1:8790/ を開く（先に試すなら serve --demo）
```

![swarm-dash の Overview タブ（合成したデモデータ）](docs/images/swarm-dash.png)

画面には次のものが出ます。この手引きのルールに沿った警告付きの健全さの帯（放置された確保、承認されたのに誰もマージしないブランチ、手の空いたワーカー、止まったマージの列、quota エラー、黙ったまとめ役、壊れたままの main）。メンバーごとに 1 行のタイムライン。チームを六角形で並べた図。同時に動くエージェント数と完了した issue の推移。マージの列（試行、コンフリクト、ロック待ちと保持の時間）。掲示板。トークン使用量。品質（再オープン、sweep が見つけた問題、UX の点数を渡せばその推移）。ベンチマークの 6 つの課題をこの実行で採点した表。再生バーで実行をさかのぼれます。`report` は 1 回の実行を 1 つの HTML ファイルに書き出し、`compare` は複数の実行を同じグラフに並べます。

- **データの出どころ：** agy の手元のファイル（swarm の掲示板、メンバー、トランスクリプト、トークン数）、`gh` で取る GitHub の issue とイベント、`main` の `git log`、そして `land.sh`、`claim.sh`、`ux_sweep.py` が書くイベントログです。agy は古い会話を消すので、読みながら保存していきます。
- **プライバシー：** すべて手元のマシンに残ります。サーバーは 127.0.0.1 だけで待ち受けます。トランスクリプトからは件数だけを取り出します。`--no-board-text` で掲示板の本文を隠せます。
- **トークン数と、単価を入れた場合の費用：** 画面にはトークン数が出ます。費用の見積もりを見るには、`tools/swarm-dash/prices.json`（初期状態は空）に使うモデルの単価を書き足してください。費用は見積もりと表示します。
- **イベントログ：** スクリプトは、確保、マージの各段階、sweep のたびに `~/.cache/agy-swarm/<リポジトリのキー>/events.jsonl` に JSON を 1 行足します。初期設定で有効で、スクリプトの出力は変わりません。`export SWARM_EVENTS=/dev/null` で止められます。

詳しい使い方、指標の定義、警告のしきい値は [tools/swarm-dash/README.md](tools/swarm-dash/README.md) にあります（英語）。

## swarm を使わないほうがよい場面

ベンチマークの backlog では、単体のエージェント（`/goal`）が、最もよい swarm の点数の約 97% を約 12% の費用で出しました。品質はモデルで変わらず、速さと費用はモデルで変わりました。上乗せの品質、安定、速さが要るときに swarm を使ってください。素の `/swarm` は、このリポジトリなしでも、短い読み取り専用の並列作業にとても向いています。例は、仕様の矛盾の洗い出し、回帰の原因をいくつかの角度から調べること、大きな差分のレビューです。

## 数字の出どころ

agy のチームに同じ仕様、雛形、92 件の backlog（`examples/02-live-ai-concierge`）を渡し、それぞれ 12 時間動かしたベンチマークです。プロダクトオーナー役、QA の確かめ、新しいレビュー担当による定期的な監査（デプロイされたアプリを 100 点満点で採点）を付けました。何度もの実行で、単体のエージェント、swarm、workflow、ほかのハーネスを比べています。ここにまとめた構成は、上位で最も安定していました（Gemini のモデルで監査 81〜83 点、12 時間で 135〜150 件の issue を完了）。結果はプロジェクトとモデルで変わりますが、失敗の形はほかのプロジェクトにも当てはまります。

## ライセンス

Apache 2.0。[LICENSE](LICENSE) を見てください。

これは個人のプロジェクトで、Google の公式製品ではありません。
