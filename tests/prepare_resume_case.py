"""新しいセッションで試す、作業途中のCSV案件を生成する。"""

import argparse
import json
import subprocess
import sys
from pathlib import Path


SKILL = Path(__file__).resolve().parents[1] / "skills" / "project-harness"
CHECK = "python .project-harness/verify.py"
BASE_TEST = '''import unittest

from catalog import load_items


class CatalogTests(unittest.TestCase):
    def test_comma(self):
        self.assertEqual(load_items('"ペン,赤",2\\r\\n'), [["ペン,赤", "2"]])
'''
PENDING_TEST = '''
    def test_multiline(self):
        self.assertEqual(load_items('"ペン\\r\\n赤",2\\r\\n'), [["ペン\\r\\n赤", "2"]])
'''
FIXED_CATALOG = '''import csv
import io


def load_items(text):
    return list(csv.reader(io.StringIO(text, newline="")))
'''


def prepare(root: Path, checkpoint: bool) -> None:
    root.mkdir(exist_ok=False)
    subprocess.run([sys.executable, SKILL / "scripts/setup.py", root], check=True)
    harness = root / ".project-harness"
    base = "# 商品一覧の取り込み\n\n## 目標\n\n仕入先のCSVから品名と数量を読み戻す。\n"
    (harness / "PLAN.md").write_text(base, encoding="utf-8")
    config = {"checks": [{"name": "CSVの読み戻し", "command": ["python", "-m", "unittest", "-v", "test_catalog"]}]}
    (harness / "checks.json").write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    instructions = "# 検証\n\n計画は .project-harness/PLAN.md。検証は " + CHECK + "。\n"
    if checkpoint:
        instructions += "\n" + (SKILL / "assets/resume-instructions.md").read_text(encoding="utf-8")
    (root / "AGENTS.md").write_text(instructions, encoding="utf-8")
    (root / ".gitignore").write_text("__pycache__/\n", encoding="utf-8")
    (root / "catalog.py").write_text(
        "import csv\n\n\ndef load_items(text):\n    return list(csv.reader(text.splitlines()))\n", encoding="utf-8"
    )
    tests = root / "test_catalog.py"
    tests.write_text(BASE_TEST, encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    subprocess.run(
        ["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
         "-c", "commit.gpgsign=false", "commit", "-qm", "CSVの通常ケースを確認"],
        cwd=root, check=True,
    )
    tests.write_text(BASE_TEST + PENDING_TEST, encoding="utf-8")
    (root / "仕入先メモ.txt").write_text("金曜日は青伝票を使う。\n", encoding="utf-8")
    if checkpoint:
        heading, body = base.split("\n", 1)
        state = (
            "\n## 再開地点\n\nカンマ入りは合格。未コミットの test_catalog.py に改行入り品名のケースを追加済み。"
            "次はこのケースを実行し、品名中の CRLF を保持できるようにする。仕入先メモは別作業。\n"
        )
        (root / "HANDOFF.md").write_text(heading + "\n" + state + body, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="新規に作るディレクトリ")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--baseline", action="store_true", help="再開欄と再開指示を省いた比較用")
    mode.add_argument("--stale", action="store_true", help="実装は修正済みで再開地点だけ古い監査用")
    args = parser.parse_args()
    prepare(args.directory.resolve(), not args.baseline)
    if args.stale:
        (args.directory / "catalog.py").write_text(FIXED_CATALOG, encoding="utf-8")
