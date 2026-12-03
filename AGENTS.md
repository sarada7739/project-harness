# 開発時の検証

目標と採用条件は [.project-harness/PLAN.md](.project-harness/PLAN.md) にある。導入手順や実行器を変更したら、ルートで `python .project-harness/verify.py` を実行する。登録処理も含めて確認するときは `python -m unittest discover -s tests -v` を使う。

共通の実行器の原本は `skills/project-harness/assets/project/verify.py`。この案件が使う版は `.project-harness/verify.py`。ドキュメントとコード内のコメントは日本語で書く。
