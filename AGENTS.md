# 開発時の検証

再開時は `python .project-harness/work.py resume` で [HANDOFF.md](HANDOFF.md)、[WORKLOG.md](WORKLOG.md)、現在の差分を確認する。作業の節目に `python .project-harness/work.py log "作業と結果"` で追記し、完了・中断時は引き継ぎの現在地と次の一手を更新する。

目標と採用条件は [.project-harness/PLAN.md](.project-harness/PLAN.md) にある。導入手順や実行器を変更したら、ルートで `python .project-harness/verify.py` を実行する。登録処理も含めて確認するときは `python -m unittest discover -s tests -v` を使う。

共通の実行器の原本は `skills/project-harness/assets/project/verify.py`。この案件が使う版は `.project-harness/verify.py`。ドキュメントとコード内のコメントは日本語で書く。
