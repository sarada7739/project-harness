# 開発時の検証

作業を再開するときは計画の「再開地点」を実際の差分と照合する。検証結果や方針が変わったとき、または中断するときは、結果・未完了の作業・次の一手を更新する。判断の理由は計画の判断欄に残す。

目標と採用条件は [.project-harness/PLAN.md](.project-harness/PLAN.md) にある。導入手順や実行器を変更したら、ルートで `python .project-harness/verify.py` を実行する。登録処理も含めて確認するときは `python -m unittest discover -s tests -v` を使う。

共通の実行器の原本は `skills/project-harness/assets/project/verify.py`。この案件が使う版は `.project-harness/verify.py`。ドキュメントとコード内のコメントは日本語で書く。
