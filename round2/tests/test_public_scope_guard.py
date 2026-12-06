"""公开打包真值目录守卫的合成检查：真值路径被拦，正常文件通过。

只针对路径判定，不读取病例内容；索引用例在临时目录里自建，不碰真实暂存区。
运行：python3 tests/test_public_scope_guard.py （stdlib unittest，无需 pytest）
"""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.public_scope_guard import (  # noqa: E402
    PublicScopeError,
    assert_readable_source,
    check_paths,
    is_forbidden,
    main,
    offenders,
    reasons,
    scan_bundle,
    scan_index,
    why,
)

from tools.public_checkpoint import collect  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TRUTH = "CHIMERA-agent/evaluation/ground_truth/task3/T3-006/prostate-time-to-recurrence-or-last-follow-up.json"
# 验收反例：不含相邻 evaluation/ground_truth 段，但解析后指向同一目录
COUNTEREXAMPLE = "evaluation/subdir/../ground_truth/example.json"


class PrefixForms(unittest.TestCase):
    def test_four_prefix_forms_blocked(self):
        forms = [
            "evaluation/ground_truth/section_variable_mapping.json",
            "./evaluation/ground_truth/section_variable_mapping.json",
            "CHIMERA-agent/evaluation/ground_truth/task1/BX_01/pathologist_response.json",
            str(ROOT / "CHIMERA-agent/evaluation/ground_truth/task2/T2_01/pathologist_response.json"),
        ]
        for p in forms:
            with self.subTest(p=p):
                self.assertTrue(is_forbidden(p), p)

    def test_backslash_and_dot_segments_blocked(self):
        # 段归一后仍出现 evaluation/ground_truth 就拦，不因书写变体放行
        self.assertTrue(is_forbidden("./round2/../evaluation/ground_truth/x.json"))
        self.assertTrue(is_forbidden("evaluation\\ground_truth\\x.json"))

    def test_normal_paths_pass(self):
        allowed = [
            "round2/src/agents/react_graph.py",
            "discussion/CURRENT.md",
            "round2/README.md",
            "CHIMERA-agent/evaluation/README.md",
            "round2/evaluation/metrics.py",
            "src/evaluation/ground_truth_adapter.py",
        ]
        for p in allowed:
            with self.subTest(p=p):
                self.assertFalse(is_forbidden(p), p)

    def test_check_paths_raises(self):
        with self.assertRaises(PublicScopeError):
            check_paths(["round2/src/a.py", TRUTH], "package")


class DotDotSegments(unittest.TestCase):
    """`..` 段一律拒绝。相邻段比较可被上跳绕过，单靠段匹配不足。"""

    def test_acceptance_counterexample_blocked(self):
        self.assertTrue(is_forbidden(COUNTEREXAMPLE))
        self.assertEqual(why(COUNTEREXAMPLE), "dotdot_segment")

    def test_variants_blocked(self):
        variants = [
            "./evaluation/subdir/../ground_truth/example.json",
            "CHIMERA-agent/evaluation/../evaluation/ground_truth/x.json",
            "round2/src/../evaluation/ground_truth/x.json",
            "evaluation/subdir/../../ground_truth/x.json",
            "evaluation\\subdir\\..\\ground_truth\\x.json",
        ]
        for p in variants:
            with self.subTest(p=p):
                self.assertTrue(is_forbidden(p), p)
                self.assertEqual(why(p), "dotdot_segment", p)

    def test_dotdot_rejected_without_truth_target(self):
        for p in ["round2/../round2/src/a.py", "src/a/../b.py"]:
            with self.subTest(p=p):
                self.assertTrue(is_forbidden(p), p)

    def test_absolute_path_with_dotdot_blocked(self):
        """Path.resolve() 会折叠绝对路径里的 ..，判定必须在解析前完成。"""
        cases = [
            str(ROOT / "round2/../round2/src/a.py"),
            str(ROOT / "evaluation/subdir/../ground_truth/example.json"),
            str(ROOT / "CHIMERA-agent/evaluation/subdir/../ground_truth/example.json"),
        ]
        for p in cases:
            with self.subTest(p=p):
                self.assertTrue(is_forbidden(p), p)
                self.assertEqual(why(p), "dotdot_segment", p)

    def test_absolute_clean_paths_still_resolved(self):
        self.assertEqual(why(str(ROOT / "CHIMERA-agent/evaluation/ground_truth/x.json")), "truth_dir")
        self.assertIsNone(why(str(ROOT / "round2/src/a.py")))

    def test_reasons_are_distinguished(self):
        rec = reasons(["evaluation/ground_truth/a.json", COUNTEREXAMPLE, "round2/src/a.py"])
        self.assertEqual(rec["evaluation/ground_truth/a.json"], "truth_dir")
        self.assertEqual(rec[COUNTEREXAMPLE], "dotdot_segment")
        self.assertNotIn("round2/src/a.py", rec)

    def test_bundle_with_dotdot_key_blocked(self):
        with tempfile.TemporaryDirectory() as td:
            bundle = Path(td) / "bundle.json"
            bundle.write_text(json.dumps({"files": {
                "round2/src/a.py": "x",
                COUNTEREXAMPLE: "{}",
            }}))
            rec = scan_bundle(bundle)
            self.assertEqual(rec["entries"], 2)
            self.assertEqual(rec["offenders"], [COUNTEREXAMPLE])
            self.assertEqual(rec["reasons"][COUNTEREXAMPLE], "dotdot_segment")

    def test_cli_paths_json_blocks(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = main(["--paths-json", json.dumps(["round2/src/a.py", COUNTEREXAMPLE])])
        self.assertEqual(rc, 1)
        self.assertIn(COUNTEREXAMPLE, buf.getvalue())

    def test_cli_paths_json_clean_passes(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = main(["--paths-json", json.dumps(["round2/src/a.py", "discussion/CURRENT.md"])])
        self.assertEqual(rc, 0)


class BundleAndIndex(unittest.TestCase):
    def test_bundle_with_truth_key_flagged(self):
        with tempfile.TemporaryDirectory() as td:
            bundle = Path(td) / "bundle.json"
            bundle.write_text(json.dumps({"files": {
                "round2/src/a.py": "x",
                "CHIMERA-agent/evaluation/ground_truth/task3/T3-009/label.json": "{}",
            }}))
            rec = scan_bundle(bundle)
            self.assertEqual(rec["entries"], 2)
            self.assertEqual(len(rec["offenders"]), 1)
            self.assertIn("ground_truth", rec["offenders"][0])

    def test_clean_bundle_passes(self):
        with tempfile.TemporaryDirectory() as td:
            bundle = Path(td) / "bundle.json"
            bundle.write_text(json.dumps({"files": {"round2/src/a.py": "x",
                                                    "discussion/CURRENT.md": "y"}}))
            self.assertEqual(scan_bundle(bundle)["offenders"], [])

    def test_index_scan_detects_truth_entries(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "repo"
            repo.mkdir()
            subprocess.run(["git", "init", "-q", str(repo)], check=True)
            idx = (Path(td) / "index").resolve()
            env = {"GIT_INDEX_FILE": str(idx), "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                   "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
            for path, body in (("round2/src/a.py", "print(1)\n"), (TRUTH, "{}\n")):
                sha = subprocess.check_output(["git", "hash-object", "-w", "--stdin"],
                                              input=body.encode(), cwd=str(repo),
                                              env={**env, "PATH": "/usr/bin:/bin"}).decode().strip()
                subprocess.check_call(["git", "update-index", "--add", "--cacheinfo",
                                       f"100644,{sha},{path}"], cwd=str(repo), env=env)
            rec = scan_index(idx)
            self.assertEqual(rec["entries"], 2)
            self.assertEqual(len(rec["offenders"]), 1)


class SymlinkSources(unittest.TestCase):
    """父目录是软链时，文件自身不是软链，读取前必须按解析结果再判一次。"""

    def _root(self, tmp):
        root = Path(tmp) / "repo"
        (root / "CHIMERA-agent/evaluation/ground_truth").mkdir(parents=True)
        (root / "CHIMERA-agent/evaluation/ground_truth/round2_probe.yaml").write_text("secret: 1\n")
        (root / "src/configs_real").mkdir(parents=True)
        (root / "src/configs_real/round2_probe.yaml").write_text("ok: 1\n")
        return root

    def test_parent_dir_symlink_to_truth_blocked(self):
        with tempfile.TemporaryDirectory() as td:
            root = self._root(td)
            (root / "configs").symlink_to(root / "CHIMERA-agent/evaluation/ground_truth")
            with self.assertRaises(PublicScopeError) as cm:
                assert_readable_source(root / "configs/round2_probe.yaml", "collect", root)
            self.assertIn("真值目录", str(cm.exception))

    def test_parent_dir_symlink_outside_repo_blocked(self):
        with tempfile.TemporaryDirectory() as td:
            root = self._root(td)
            outside = Path(td) / "outside"
            outside.mkdir()
            (outside / "round2_probe.yaml").write_text("x: 1\n")
            (root / "configs").symlink_to(outside)
            with self.assertRaises(PublicScopeError) as cm:
                assert_readable_source(root / "configs/round2_probe.yaml", "collect", root)
            self.assertIn("仓库外", str(cm.exception))

    def test_discussion_symlink_to_truth_blocked(self):
        with tempfile.TemporaryDirectory() as td:
            root = self._root(td)
            (root / "CHIMERA-agent/evaluation/ground_truth/a.md").write_text("# x\n")
            (root / "discussion").symlink_to(root / "CHIMERA-agent/evaluation/ground_truth")
            with self.assertRaises(PublicScopeError):
                assert_readable_source(root / "discussion/a.md", "discussion", root)

    def test_plain_file_passes(self):
        with tempfile.TemporaryDirectory() as td:
            root = self._root(td)
            self.assertTrue(assert_readable_source(
                root / "src/configs_real/round2_probe.yaml", "collect", root).exists())

    def test_benign_in_repo_dir_symlink_passes(self):
        with tempfile.TemporaryDirectory() as td:
            root = self._root(td)
            (root / "configs").symlink_to(root / "src/configs_real")
            self.assertIn("round2/configs/round2_probe.yaml", collect(root)[0])

    def test_collect_raises_on_parent_symlink_to_truth(self):
        with tempfile.TemporaryDirectory() as td:
            root = self._root(td)
            (root / "configs").symlink_to(root / "CHIMERA-agent/evaluation/ground_truth")
            with self.assertRaises(PublicScopeError):
                collect(root)

    def test_collect_skips_direct_file_symlink(self):
        with tempfile.TemporaryDirectory() as td:
            root = self._root(td)
            real = root / "src/configs_real/round2_probe.yaml"
            (root / "configs").mkdir()
            (root / "configs/round2_link.yaml").symlink_to(real)
            self.assertNotIn("configs/round2_link.yaml", collect(root)[0])


class RealStateSweep(unittest.TestCase):
    def test_repo_allowlist_never_yields_truth(self):
        """collect() 的允许清单不含真值目录，可直接断言。"""
        from tools.public_checkpoint import collect
        files, _ = collect()
        self.assertEqual(offenders(files, ROOT), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
