"""案件の作業履歴の追記、引き継ぎ表示、既存の検証器の実行。"""

import argparse
from collections import deque
from datetime import datetime
import os
from pathlib import Path
import subprocess
import sys
import tempfile


HARNESS = Path(__file__).resolve().parent
ROOT = HARNESS.parent


def record(kind: str, message: str) -> None:
    summary = " ".join(message.split())
    if not summary:
        raise ValueError("記録する内容を指定してください。")
    path = ROOT / "WORKLOG.md"
    if path.resolve() != path:
        raise ValueError("作業履歴の保存先が別のファイルを参照しています。")
    with path.open("ab") as log:
        # 並行するセッションでも1件ずつ末尾に書く。閉じるとロックは解除される。
        log.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(log.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(log, fcntl.LOCK_EX)
        log.seek(0, os.SEEK_END)
        if not log.tell():
            log.write("# 作業履歴\n".encode("utf-8"))
        date = datetime.now().astimezone().isoformat(timespec="seconds")
        log.write(f"\n- {date} 【{kind}】{summary}\n".encode("utf-8"))


def resume() -> None:
    print((ROOT / "HANDOFF.md").read_text(encoding="utf-8-sig").rstrip())
    print("\n直近の作業履歴（全件は WORKLOG.md）")
    recent = deque(maxlen=5)
    last_check = None
    with (ROOT / "WORKLOG.md").open(encoding="utf-8-sig") as log:
        for line in log:
            if line.startswith("- "):
                entry = line.rstrip()
                recent.append(entry)
                if entry.partition("【")[2].startswith("検証】"):
                    last_check = entry
    print("\n".join(recent) or "まだ記録がありません。")
    if last_check not in recent:
        print("\n直近の検証\n" + (last_check or "まだ検証結果は記録されていません。"))
    try:
        git = subprocess.run(
            ["git", "--no-optional-locks", "-c", "core.quotepath=false", "status", "--short", "--branch", "--", "."],
            cwd=ROOT, capture_output=True, encoding="utf-8", errors="replace",
        )
    except FileNotFoundError:
        print("\nGitは未導入です。")
    else:
        print("\nGitの状態\n" + git.stdout.rstrip() if git.returncode == 0 else "\nGitの状態は取得できません。")


def verify() -> int:
    # 新版は停止工程を返せる。旧版や案件独自の検証器は終了コードを引き継ぐ。
    with tempfile.TemporaryDirectory() as folder:
        receipt = Path(folder) / "result.txt"
        result = subprocess.run(
            [sys.executable, str(HARNESS / "verify.py")], cwd=ROOT,
            env={**os.environ, "PROJECT_HARNESS_RESULT_DIR": folder},
        )
        outcome = "合格" if result.returncode == 0 else "失敗"
        detail = receipt.read_text(encoding="utf-8") if receipt.is_file() else "verify.py"
        try:
            record("検証", f"{outcome}（終了コード {result.returncode}）。{detail}")
        except (OSError, ValueError) as error:
            print(f"検証結果を記録できません。{error}", file=sys.stderr)
            return result.returncode or 2
        return result.returncode


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("resume", help="引き継ぎと最近の作業を表示")
    actions.add_parser("log", help="作業を1件追記").add_argument("message")
    actions.add_parser("verify", help="案件の検証器を実行して成否を記録")
    args = parser.parse_args()
    try:
        if args.action == "resume":
            resume()
        elif args.action == "verify":
            return verify()
        else:
            record("作業", args.message)
            print("WORKLOG.md に追記しました。")
    except (OSError, ValueError) as error:
        print(f"作業履歴の操作を完了できません。{error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    if sys.platform == "win32" and not os.environ.get("PYTHONIOENCODING"):
        for stream in (sys.stdout, sys.stderr):
            if not stream.isatty():
                stream.reconfigure(encoding="utf-8")
    sys.exit(main())
