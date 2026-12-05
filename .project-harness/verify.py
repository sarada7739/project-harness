"""この案件に登録した検証を、プロジェクトのルートで実行する。"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


def load_checks(path: Path) -> list[tuple[str, list[str]]]:
    config = json.loads(path.read_text(encoding="utf-8-sig"))
    checks = config.get("checks") if isinstance(config, dict) else None
    if not isinstance(checks, list) or not checks:
        raise ValueError("checks に、合格条件を確かめるコマンドを1件以上登録してください。")

    result = []
    for index, item in enumerate(checks, start=1):
        if not isinstance(item, dict):
            raise ValueError(f"{index} 件目の検証には name と command が必要です。")
        name = item.get("name")
        command = item.get("command")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"{index} 件目の検証に、確かめる動作を表す name が必要です。")
        if not isinstance(command, list) or not command:
            raise ValueError(f"「{name}」の command を、実行ファイルと引数の配列で指定してください。")
        if not all(isinstance(arg, str) and "\0" not in arg for arg in command) or not command[0].strip():
            raise ValueError(f"「{name}」の実行ファイル名か引数が不正です。")
        result.append((name, command))
    return result


def run_checks() -> tuple[int, str]:
    harness = Path(__file__).resolve().parent
    try:
        checks = load_checks(harness / "checks.json")
        os.chdir(harness.parent)
    except (OSError, ValueError) as error:
        print(f"検証を開始できません。{error}", file=sys.stderr)
        return 2, "checks.json の設定または検証先を確認してください。"

    for name, command in checks:
        print(f"検証中　{name}", flush=True)
        # Python の検証には、実行器を起動した仮想環境を引き継ぐ。
        program = sys.executable if command[0] == "python" else shutil.which(command[0])
        if not program:
            print(f"起動できません。「{command[0]}」のパスを確認してください。", file=sys.stderr)
            return 2, f"「{name}」を起動できません。"
        try:
            completed = subprocess.run([program, *command[1:]], check=False)
        except OSError as error:
            print(f"「{name}」を起動できません。{error}", file=sys.stderr)
            return 2, f"「{name}」を起動できません。"
        if completed.returncode:
            print(f"不合格　{name}（終了コード {completed.returncode}）", file=sys.stderr)
            return 1, f"「{name}」で停止（工程の終了コード {completed.returncode}）。"
        print(f"合格　{name}", flush=True)

    print(f"全 {len(checks)} 件の検証に合格しました。")
    return 0, "、".join(name for name, _ in checks)


def main() -> int:
    # 子の検証コマンドには親が使う結果ファイルの場所を渡さない。
    destination = os.environ.pop("PROJECT_HARNESS_RESULT_DIR", None)
    code, detail = run_checks()
    try:
        if destination:
            with (Path(destination) / "result.txt").open("x", encoding="utf-8") as receipt:
                receipt.write(detail)
        elif "--no-log" not in sys.argv[1:]:
            sys.dont_write_bytecode = True
            from work import record
            outcome = "合格" if code == 0 else "失敗"
            record("検証", f"{outcome}（終了コード {code}）。{detail}")
    except (OSError, ValueError) as error:
        print(f"検証結果を記録できません。{error}", file=sys.stderr)
        return code or 2
    return code


if __name__ == "__main__":
    # WindowsでCodexが取り込む日本語の出力をUTF-8に揃える。
    if sys.platform == "win32" and not os.environ.get("PYTHONIOENCODING"):
        for stream in (sys.stdout, sys.stderr):
            if not stream.isatty():
                stream.reconfigure(encoding="utf-8")
    sys.exit(main())
