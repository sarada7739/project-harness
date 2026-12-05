"""指定した案件に、自己完結した検証ハーネスを配置する。"""

import argparse
from datetime import datetime
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path


ASSETS = Path(__file__).resolve().parents[1] / "assets" / "project"
FILES = ("PLAN.md", "checks.json", "verify.py")


def add_missing(path: Path, data: bytes) -> None:
    if path.resolve() != path or (path.exists() and not path.is_file()):
        raise ValueError(f"配置先を確認してください。{path}")
    if path.exists():
        return
    # 完成済みのファイルを公開する。同時導入でも先にできた内容を保つ。
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        staged = Path(tmp.name)
    try:
        staged.write_bytes(data)
        if os.name == "nt":
            staged.rename(path)
        else:
            os.link(staged, path)
    except FileExistsError:
        pass
    finally:
        staged.unlink(missing_ok=True)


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
        for name in (*FILES, "work.py"):
            shutil.copyfile(ASSETS / name, staged / name)
        try:
            staged.rename(target)
        except OSError:
            if not target.exists():
                raise
            check_existing(target)
            return False
    return True


def enable_history(project: Path) -> None:
    harness = project / ".project-harness"
    add_missing(harness / "work.py", (ASSETS / "work.py").read_bytes())

    handoff = (ASSETS / "HANDOFF.md").read_text(encoding="utf-8")
    if not (project / "HANDOFF.md").exists():
        plan = (harness / "PLAN.md").read_text(encoding="utf-8-sig")
        match = re.search(r"^## 再開地点[ \t]*\n(.*?)(?=^#{1,2} |\Z)", plan, re.M | re.S)
        previous = re.sub(r"<!--.*?-->", "", match[1], flags=re.S).strip() if match else ""
        if previous and plan != (ASSETS / "PLAN.md").read_text(encoding="utf-8"):
            handoff += f"\n## 導入時の計画から引き継いだ記録\n\n{previous}\n"
    add_missing(project / "HANDOFF.md", handoff.encode("utf-8"))
    date = datetime.now().astimezone().isoformat(timespec="seconds")
    first = f"\n- {date} 【導入】引き継ぎと作業履歴を用意。検証結果は実行後に記録する。\n"
    add_missing(project / "WORKLOG.md", (ASSETS / "WORKLOG.md").read_bytes() + first.encode("utf-8"))
    if not (project / "AGENTS.override.md").is_file():
        add_missing(project / "AGENTS.md", (ASSETS.parent / "resume-instructions.md").read_bytes())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="導入対象のプロジェクトルート")
    args = parser.parse_args()
    try:
        project = args.project.resolve()
        created = install(project)
        enable_history(project)
    except (OSError, ValueError) as error:
        print(f"導入できません。{error}", file=sys.stderr)
        return 1
    if created:
        print("検証ハーネスを配置しました。PLAN.md と checks.json に案件の合格条件と検証を設定してください。")
    else:
        print("導入済みです。案件の検証条件と実行器を保持しました。")
    print("再開は python .project-harness/work.py resume、検証と記録は python .project-harness/work.py verify で実行できます。")
    return 0


if __name__ == "__main__":
    # WindowsでCodexが取り込む日本語の出力をUTF-8に揃える。
    if sys.platform == "win32" and not os.environ.get("PYTHONIOENCODING"):
        for stream in (sys.stdout, sys.stderr):
            if not stream.isatty():
                stream.reconfigure(encoding="utf-8")
    sys.exit(main())
