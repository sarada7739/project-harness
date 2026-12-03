"""指定した案件に、自己完結した検証ハーネスを配置する。"""

import argparse
import os
import shutil
import sys
import tempfile
from pathlib import Path


ASSETS = Path(__file__).resolve().parents[1] / "assets" / "project"
FILES = ("PLAN.md", "checks.json", "verify.py")


def check_existing(target: Path) -> None:
    if not target.is_dir():
        raise ValueError(f"{target} に同名のファイルがあります。")
    if target.resolve() != target:
        raise ValueError(f"{target} は別の場所を参照しています。案件の導入先を確認してください。")
    missing = [name for name in FILES if not (target / name).is_file()]
    if missing:
        raise ValueError(f"{target} に既存の内容があります。不足ファイルを確認してください（{', '.join(missing)}）。")
    for name in FILES:
        path = target / name
        if path.resolve() != path:
            raise ValueError(f"{path} は別のファイルを参照しています。案件の導入先を確認してください。")


def install(project: Path) -> bool:
    if not project.is_dir():
        raise ValueError(f"導入先のディレクトリが見つかりません。{project}")
    target = project / ".project-harness"
    if target.exists() or target.is_symlink():
        check_existing(target)
        return False

    # 全ファイルを揃えてから公開し、途中失敗や同時導入で不完全な構成を残さない。
    with tempfile.TemporaryDirectory(prefix=".project-harness-tmp-", dir=project) as temp:
        staged = Path(temp) / "project"
        staged.mkdir()
        for name in FILES:
            shutil.copyfile(ASSETS / name, staged / name)
        try:
            staged.rename(target)
        except OSError:
            if not target.exists():
                raise
            check_existing(target)
            return False
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="導入対象のプロジェクトルート")
    args = parser.parse_args()
    try:
        created = install(args.project.resolve())
    except (OSError, ValueError) as error:
        print(f"導入できません。{error}", file=sys.stderr)
        return 1
    if created:
        print("検証用の3ファイルを配置しました。PLAN.md と checks.json に案件の合格条件と検証を設定してください。")
    else:
        print("導入済みです。案件の検証条件と実行器を保持しました。")
    return 0


if __name__ == "__main__":
    # WindowsでCodexが取り込む日本語の出力をUTF-8に揃える。
    if sys.platform == "win32" and not os.environ.get("PYTHONIOENCODING"):
        for stream in (sys.stdout, sys.stderr):
            if not stream.isatty():
                stream.reconfigure(encoding="utf-8")
    sys.exit(main())
