新しいセッションは案件のルートで `python .project-harness/work.py resume` を実行する。表示された `HANDOFF.md`、`WORKLOG.md` の直近5件、Git差分を照合し、未完了の作業から続ける。
調査・実装・判断の節目で `python .project-harness/work.py log "行ったこと、結果、残った点"` として日誌に追記する。検証は `python .project-harness/work.py verify` で実行すると結果が自動で残る。認証値や生の外部応答は記録しない。
作業を中断・完了したら `HANDOFF.md` の現在地を更新し、最後の検証、未コミットの関連ファイル、次の一手を残す。詳細な合格条件は `.project-harness/PLAN.md` を参照する。引き継ぎが古い場合は実際の動作を確認して更新する。
