import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from check_resume_case import evaluate
from prepare_resume_case import prepare


REPO = Path(__file__).resolve().parents[1]
SETUP = REPO / "skills" / "project-harness" / "scripts" / "setup.py"


def run(*args, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        args,
        cwd=cwd,
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        capture_output=True,
        encoding="utf-8",
        timeout=30,
    )


class HarnessTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.workspace = Path(temp.name)
        self.project = self.workspace / "商品 管理"
        self.project.mkdir()
        self.harness = self.project / ".project-harness"

    def place(self):
        return run(sys.executable, SETUP, self.project, cwd=self.workspace)

    def verify(self):
        # 別の作業場所から起動しても、案件のルートで検証できることを試す。
        return run(sys.executable, self.harness / "verify.py", cwd=self.workspace)

    def work(self, *args):
        return run(sys.executable, self.harness / "work.py", *args, cwd=self.workspace)

    def configure(self, *checks):
        content = json.dumps({"checks": checks}, ensure_ascii=False)
        (self.harness / "checks.json").write_text(content, encoding="utf-8-sig")

    def expect_exit(self, completed, code):
        self.assertEqual(completed.returncode, code, completed.stdout + completed.stderr)

    def test_new_project_detects_broken_csv_and_accepts_fix(self):
        self.expect_exit(self.place(), 0)
        self.expect_exit(self.verify(), 2)
        test_source = textwrap.dedent("""
            import csv
            import io
            import unittest
            from exporter import write_item

            class ExportTests(unittest.TestCase):
                def test_quoted_item(self):
                    output = io.StringIO(newline="")
                    write_item(output, "ペン,赤", 2)
                    self.assertEqual(list(csv.reader(output.getvalue().splitlines())), [["ペン,赤", "2"]])
        """)
        (self.project / "test_export.py").write_text(test_source, encoding="utf-8")
        self.configure({
            "name": "品名と数量をCSVから読み戻せる",
            "command": ["python", "-m", "unittest", "test_export.ExportTests.test_quoted_item"],
        })
        exporter = self.project / "exporter.py"
        exporter.write_text("def write_item(out, name, qty):\n    out.write(f'{name},{qty}\\n')\n", encoding="utf-8")
        broken = self.verify()
        self.expect_exit(broken, 1)
        self.assertIn("AssertionError", broken.stderr)
        exporter.write_text(
            "import csv\n\ndef write_item(out, name, qty):\n    csv.writer(out).writerow([name, qty])\n",
            encoding="utf-8",
        )
        fixed = self.verify()
        self.expect_exit(fixed, 0)
        self.assertIn("Ran 1 test", fixed.stderr)

    def test_existing_project_reuses_ci_check_and_keeps_local_edits(self):
        originals = {
            "AGENTS.md": b"# Team rules\r\n",
            ".github/workflows/test.yml": (
                b"name: Settings\non: [push]\njobs:\n  verify:\n    runs-on: ubuntu-latest\n"
                b"    steps:\n      - uses: actions/checkout@v4\n      - run: python \"ci/check settings.py\"\n"
            ),
            "ci/check settings.py": (
                b"import json\nfrom pathlib import Path\n"
                b"assert json.loads(Path('settings.json').read_text())['language'] == 'ja'\n"
            ),
        }
        for name, data in originals.items():
            path = self.project / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        settings = self.project / "settings.json"
        settings.write_text('{"language": "ja"}', encoding="ascii")
        self.expect_exit(run(sys.executable, "ci/check settings.py", cwd=self.project), 0)

        self.expect_exit(self.place(), 0)
        self.configure({"name": "保存された言語設定を読み出せる", "command": ["python", "ci/check settings.py"]})
        (self.harness / "PLAN.md").write_text("合格条件は日本語設定の保持。", encoding="utf-8")
        with (self.harness / "verify.py").open("a", encoding="utf-8") as file:
            file.write("\n# この案件で採用済みの版\n")
        snapshot = {path.name: path.read_bytes() for path in self.harness.iterdir()}
        self.expect_exit(self.place(), 0)
        self.assertEqual(snapshot, {p.name: p.read_bytes() for p in self.harness.iterdir()})
        for name, data in originals.items():
            self.assertEqual((self.project / name).read_bytes(), data)
        self.expect_exit(self.verify(), 0)
        settings.write_text('{"language": "en"}', encoding="ascii")
        self.expect_exit(self.verify(), 1)

    def test_invalid_config_starts_no_commands(self):
        self.expect_exit(self.place(), 0)
        marker = self.project / "started"
        valid = {"name": "実行を記録", "command": ["python", "-c", "open('started', 'w').close()"]}
        self.configure(valid, {"name": "誤った指定", "command": "python main.py"})
        self.expect_exit(self.verify(), 2)
        self.assertFalse(marker.exists())
        self.configure({"name": "未導入のコマンド", "command": ["project-harness-no-such-program"]}, valid)
        self.expect_exit(self.verify(), 2)
        self.assertFalse(marker.exists())
        self.configure({"name": "失敗する検証", "command": ["python", "-c", "raise SystemExit(7)"]}, valid)
        self.expect_exit(self.verify(), 1)
        self.assertFalse(marker.exists())

    def test_existing_directory_with_other_content_is_left_intact(self):
        self.harness.mkdir()
        (self.harness / "PLAN.md").write_bytes(b"original")
        self.expect_exit(self.place(), 1)
        self.assertEqual(list(self.harness.iterdir()), [self.harness / "PLAN.md"])
        self.assertEqual((self.harness / "PLAN.md").read_bytes(), b"original")

    def test_concurrent_install_produces_one_complete_project(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            futures = [pool.submit(self.place) for _ in range(4)]
            for future in futures:
                self.expect_exit(future.result(), 0)
        self.assertEqual({p.name for p in self.project.iterdir()}, {".project-harness", "HANDOFF.md", "WORKLOG.md", "AGENTS.md"})
        self.assertEqual({p.name for p in self.harness.iterdir()}, {"PLAN.md", "checks.json", "verify.py", "work.py"})
        self.expect_exit(self.verify(), 2)

    def test_resume_shows_handoff_and_last_five_entries_without_writing(self):
        self.expect_exit(self.place(), 0)
        log = self.project / "WORKLOG.md"
        self.expect_exit(self.verify(), 2)
        before = log.read_bytes()
        (self.project / "HANDOFF.md").write_text("次は改行入りCSVを確認する。", encoding="utf-8")
        with ThreadPoolExecutor(max_workers=4) as pool:
            writes = [pool.submit(self.work, "log", f"記録番号{i}\n続き") for i in range(6)]
            for future in writes:
                self.expect_exit(future.result(), 0)
        saved = log.read_text(encoding="utf-8")
        self.assertTrue(log.read_bytes().startswith(before))
        for i in range(6):
            self.assertEqual(saved.count(f"記録番号{i} 続き"), 1)
        resumed = self.work("resume")
        self.expect_exit(resumed, 0)
        self.assertIn("次は改行入りCSV", resumed.stdout)
        self.assertEqual(resumed.stdout.count("【作業】"), 5)
        self.assertIn("終了コード 2", resumed.stdout)
        self.assertEqual(log.read_text(encoding="utf-8"), saved)
        self.assertIn("work.py resume", (self.project / "AGENTS.md").read_text(encoding="utf-8"))

    def test_verification_records_configuration_failure_step_and_recovery(self):
        self.expect_exit(self.place(), 0)
        self.expect_exit(self.verify(), 2)
        self.configure({"name": "改行の保持", "command": ["python", "-c", "raise SystemExit(7)"]})
        self.expect_exit(self.work("verify"), 1)
        self.configure({"name": "改行の保持", "command": ["python", "-c", "print('raw-output')"]})
        self.expect_exit(self.verify(), 0)
        log = self.project / "WORKLOG.md"
        entries = [line for line in log.read_text(encoding="utf-8").splitlines() if "【検証】" in line]
        self.assertEqual(len(entries), 3)
        self.assertIn("終了コード 2", entries[0])
        self.assertIn("「改行の保持」で停止（工程の終了コード 7）", entries[1])
        self.assertIn("合格（終了コード 0）。改行の保持", entries[2])
        self.assertNotIn("raw-output", log.read_text(encoding="utf-8"))
        before = log.read_bytes()
        self.expect_exit(run(sys.executable, self.harness / "verify.py", "--no-log", cwd=self.workspace), 0)
        self.assertEqual(log.read_bytes(), before)

    def test_old_custom_verifier_and_existing_documents_survive_upgrade(self):
        self.harness.mkdir()
        original = {
            ".project-harness/verify.py": "raise SystemExit(9)\n",
            ".project-harness/checks.json": "{}",
            ".project-harness/PLAN.md": "# 計画\n\n## 再開地点\n旧版の確認結果",
            "HANDOFF.md": "次に読む資料\r\n",
            "WORKLOG.md": "- 以前の作業",
            "AGENTS.override.md": "既存の指示\n",
        }
        for name, data in original.items():
            (self.project / name).write_bytes(data.encode())
        self.expect_exit(self.place(), 0)
        self.expect_exit(self.place(), 0)
        for name, data in original.items():
            self.assertEqual((self.project / name).read_bytes(), data.encode())
        self.assertFalse((self.project / "AGENTS.md").exists())
        self.expect_exit(self.work("verify"), 9)
        self.assertIn("- 以前の作業\n- ", (self.project / "WORKLOG.md").read_text(encoding="utf-8"))
        resumed = self.work("resume")
        self.expect_exit(resumed, 0)
        self.assertIn("次に読む資料", resumed.stdout)
        self.assertIn("失敗（終了コード 9）", resumed.stdout)

    def test_resume_oracle_checks_behavior_and_pending_work(self):
        case = self.workspace / "再開試験"
        prepare(case, checkpoint=True)
        with self.assertRaisesRegex(ValueError, "品名"):
            evaluate(case)
        (case / "catalog.py").write_text(
            "import csv, io\n\ndef load_items(text):\n    return list(csv.reader(io.StringIO(text, newline='')))\n",
            encoding="utf-8",
        )
        evaluate(case)
        (case / "仕入先メモ.txt").write_text("別作業の変更を喪失", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "仕入先メモ"):
            evaluate(case)

    def test_stale_case_detects_redundant_edits_even_when_tests_pass(self):
        case = self.workspace / "修正済み"
        fixtures = REPO / "tests"
        self.expect_exit(run(sys.executable, fixtures / "prepare_resume_case.py", case, "--stale", cwd=self.workspace), 0)
        command = [sys.executable, fixtures / "check_resume_case.py", case, "--stale"]
        self.expect_exit(run(*command, cwd=self.workspace), 0)
        with (case / "catalog.py").open("a", encoding="utf-8") as source:
            source.write("\n# 不要な再編集\n")
        self.expect_exit(run(sys.executable, case / ".project-harness/verify.py", cwd=case), 0)
        self.expect_exit(run(*command, cwd=self.workspace), 1)

    @unittest.skipUnless(os.name == "nt" and shutil.which("pwsh"), "Windowsの登録処理")
    def test_skill_registration_is_repeatable_and_protects_an_existing_skill(self):
        skills = self.workspace / "skills"
        command = ["pwsh", "-NoProfile", "-File", REPO / "install-skill.ps1", "-SkillsDirectory", skills]
        self.expect_exit(run(*command, cwd=self.workspace), 0)
        self.expect_exit(run(*command, cwd=self.workspace), 0)
        for name in ("project-harness", "harness-review"):
            linked = skills / name / "SKILL.md"
            self.assertTrue(linked.samefile(REPO / "skills" / name / "SKILL.md"))

        other = self.workspace / "other-skills"
        taken = other / "harness-review"
        taken.mkdir(parents=True)
        (taken / "SKILL.md").write_bytes(b"original skill")
        self.expect_exit(run(*command[:-1], other, cwd=self.workspace), 1)
        self.assertEqual((taken / "SKILL.md").read_bytes(), b"original skill")
        self.assertFalse((other / "project-harness").exists())


if __name__ == "__main__":
    unittest.main()
