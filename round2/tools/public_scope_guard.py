#!/usr/bin/env python3
"""公开打包的作用域守卫：拒绝把留出真值目录导出到发布件。

两条判据，生成端与上传端共用同一份实现：
  1. 路径中出现 `..` 段 —— 直接拒绝。`evaluation/subdir/../ground_truth/x.json`
     不含相邻的 evaluation/ground_truth，却指向同一目录，靠段比较会被绕过。
  2. 归一后出现相邻 `evaluation/ground_truth` 段 —— 拒绝。

只判路径，不判正文。已公开的源码里出现 `evaluation/ground_truth/...` 字符串属于
配置引用（例如 mapping_path），不构成文件导出；把该目录下的文件本身打进包才是泄漏。

用法：
  python tools/public_scope_guard.py --path round2/src/x.py --path evaluation/ground_truth/a.json
  python tools/public_scope_guard.py --bundle output/public_sync/<key>/bundle.json
  python tools/public_scope_guard.py --index output/public_sync/<key>/index
  python tools/public_scope_guard.py --sweep output/public_sync
命中即退出码 1，并把命中项以 JSON 打到 stdout。
"""
import argparse
import json
from pathlib import Path
import os
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
TRUTH_SEGMENTS = ("evaluation", "ground_truth")
REASON_DOTDOT = "dotdot_segment"
REASON_TRUTH = "truth_dir"


class PublicScopeError(ValueError):
    pass


def normalise(path: str, root: Path = ROOT) -> tuple:
    """把四种常见写法归一到段序列：相对、点相对、CHIMERA-agent/ 前缀、绝对路径。"""
    raw = str(path).strip().replace("\\", "/")
    while raw.startswith("./"):
        raw = raw[2:]
    if raw.startswith("/"):
        for base in (root, root / "CHIMERA-agent"):
            try:
                raw = Path(raw).resolve().relative_to(base.resolve()).as_posix()
                break
            except ValueError:
                continue
        else:
            raw = raw.lstrip("/")
    parts = [p for p in raw.split("/") if p not in ("", ".")]
    if len(parts) > 2 and parts[0] == "CHIMERA-agent" and tuple(parts[1:3]) == TRUTH_SEGMENTS:
        return tuple(parts[1:])
    return tuple(parts)


def raw_segments(path: str) -> tuple:
    """未解析的段序列。绝对路径里的 `..` 会被 Path.resolve() 折叠，必须先看原文。"""
    raw = str(path).strip().replace("\\", "/")
    return tuple(p for p in raw.split("/") if p not in ("", "."))


def why(path: str, root: Path = ROOT):
    """返回拒绝原因；放行返回 None。`..` 优先，且在任何解析之前判定。"""
    if ".." in raw_segments(path):
        return REASON_DOTDOT
    parts = normalise(path, root)
    for i in range(len(parts) - 1):
        if tuple(parts[i:i + 2]) == TRUTH_SEGMENTS:
            return REASON_TRUTH
    return None


def is_forbidden(path: str, root: Path = ROOT) -> bool:
    return why(path, root) is not None


def offenders(paths, root: Path = ROOT) -> list:
    return sorted({str(p) for p in paths if is_forbidden(str(p), root)})


def reasons(paths, root: Path = ROOT) -> dict:
    out = {}
    for p in paths:
        r = why(str(p), root)
        if r:
            out[str(p)] = r
    return out


def why_lexical(path, root: Path = ROOT):
    """只用原始字符串判定，不做任何 resolve。用于来源检查的第一步。"""
    raw = str(path).strip().replace("\\", "/")
    root_s = str(Path(root)).replace("\\", "/").rstrip("/")
    if raw.startswith(root_s + "/"):
        raw = raw[len(root_s) + 1:]
    elif raw.startswith("/"):
        return None  # 仓外绝对路径交给解析后判定
    parts = [p for p in raw.split("/") if p not in ("", ".")]
    if ".." in parts:
        return REASON_DOTDOT
    for i in range(len(parts) - 1):
        if tuple(parts[i:i + 2]) == TRUTH_SEGMENTS:
            return REASON_TRUTH
    return None


def assert_readable_source(path, where: str, root: Path = ROOT) -> Path:
    """正文读取前的来源检查：原路径与解析后路径都不得落在仓库外或真值目录内。

    父目录是软链时，文件自身不是软链，`p.is_symlink()` 看不出问题；必须解析后
    再判一次，解析结果落在真值目录内的情形一律拒绝读取。
    """
    p = Path(path)
    lexical = p if p.is_absolute() else Path(root) / p
    r = why_lexical(lexical, root)
    if r:
        raise PublicScopeError(f"{where}: 原路径被拒（{r}）{path}")
    real = lexical.resolve()
    root_real = Path(root).resolve()
    if not real.is_relative_to(root_real):
        raise PublicScopeError(f"{where}: 解析后落在仓库外 {path} -> {real}")
    rel = real.relative_to(root_real).as_posix()
    r2 = why(rel, root)
    if r2:
        raise PublicScopeError(f"{where}: 解析后落在真值目录内（{r2}）{path} -> {rel}")
    return real


def check_paths(paths, where: str, root: Path = ROOT) -> None:
    bad = reasons(paths, root)
    if bad:
        first = sorted(bad)[0]
        raise PublicScopeError(
            f"{where}: 拒绝导出 {len(bad)} 项（{bad[first]}），首个 {first}")


def _load_paths(args) -> list:
    paths = list(args.path)
    if args.paths_json:
        paths += [str(p) for p in json.loads(args.paths_json)]
    if args.paths_file:
        text = Path(args.paths_file).read_text(encoding="utf-8")
        stripped = text.strip()
        if stripped.startswith("["):
            paths += [str(p) for p in json.loads(stripped)]
        else:
            paths += [ln.strip() for ln in text.splitlines() if ln.strip()]
    return paths


def scan_bundle(bundle_path: Path, root: Path = ROOT) -> dict:
    data = json.loads(Path(bundle_path).read_text(encoding="utf-8"))
    keys = list(data.get("files", {}))
    bad = reasons(keys, root)
    return {"kind": "bundle", "target": str(bundle_path), "entries": len(keys),
            "offenders": sorted(bad), "reasons": bad}


def scan_index(index_path: Path) -> dict:
    """读独立暂存索引（GIT_INDEX_FILE 指向的文件），列出条目路径。"""
    index_path = Path(index_path).resolve()
    env = {**os.environ, "GIT_INDEX_FILE": str(index_path)}
    out = subprocess.check_output(["git", "ls-files", "--stage", "-z"], cwd=str(ROOT), env=env)
    paths = []
    for chunk in out.split(b"\0"):
        if not chunk:
            continue
        meta, _, name = chunk.partition(b"\t")
        if meta.strip():
            paths.append(name.decode("utf-8", "replace"))
    bad = reasons(paths)
    return {"kind": "index", "target": str(index_path), "entries": len(paths),
            "offenders": sorted(bad), "reasons": bad}


def sweep(state_dir: Path, root: Path = ROOT) -> dict:
    state_dir = Path(state_dir)
    findings, scanned = [], 0
    for bundle in sorted(state_dir.glob("*/bundle.json")):
        scanned += 1
        rec = scan_bundle(bundle, root)
        if rec["offenders"]:
            findings.append(rec)
    for index in sorted(state_dir.glob("*/index")):
        scanned += 1
        rec = scan_index(index)
        if rec["offenders"]:
            findings.append(rec)
    return {"kind": "sweep", "target": str(state_dir), "scanned": scanned,
            "packages_with_offenders": len(findings), "findings": findings}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="公开打包真值目录守卫")
    ap.add_argument("--path", action="append", default=[], help="待检路径，可重复")
    ap.add_argument("--paths-json", help="JSON 数组形式的待检路径（上传端用）")
    ap.add_argument("--paths-file", help="含路径的文件：JSON 数组或每行一条")
    ap.add_argument("--bundle", help="bundle.json 路径")
    ap.add_argument("--index", help="独立暂存索引文件")
    ap.add_argument("--sweep", help="扫描整个暂存目录（bundle.json 与 index）")
    ap.add_argument("--json", action="store_true", help="完整 JSON 输出")
    a = ap.parse_args(argv)

    report = {"mode": [], "offenders": [], "reasons": {}}
    if a.path or a.paths_json or a.paths_file:
        report["mode"].append("paths")
        checked = _load_paths(a)
        report["checked"] = len(checked)
        bad = reasons(checked)
        report["offenders"] += sorted(bad)
        report["reasons"].update(bad)
    if a.bundle:
        report["mode"].append("bundle")
        rec = scan_bundle(Path(a.bundle))
        report["bundle"] = {k: v for k, v in rec.items() if k not in ("offenders", "reasons")}
        report["offenders"] += rec["offenders"]
        report["reasons"].update(rec["reasons"])
    if a.index:
        report["mode"].append("index")
        rec = scan_index(Path(a.index))
        report["index"] = {k: v for k, v in rec.items() if k not in ("offenders", "reasons")}
        report["offenders"] += rec["offenders"]
        report["reasons"].update(rec["reasons"])
    if a.sweep:
        report["mode"].append("sweep")
        rec = sweep(Path(a.sweep))
        report["sweep"] = {k: v for k, v in rec.items() if k != "findings"}
        report["sweep_findings"] = rec["findings"]

    report["offenders"] = sorted(set(report["offenders"]))
    report["blocked"] = bool(report["offenders"]) or bool(report.get("sweep_findings"))
    if a.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        pkgs=len(report.get("sweep_findings",[]))
        tail=f"，含命中的包 {pkgs} 个" if "sweep" in report["mode"] else ""
        print(f"检查 {report['mode']}：条目命中 {len(report['offenders'])} 项{tail}")
        for p in report["offenders"][:10]:
            print(f"  - [{report['reasons'].get(p, '?')}] {p}")
        for rec in report.get("sweep_findings", [])[:10]:
            print(f"  ! {rec['target']}: {len(rec['offenders'])} 项")
    return 1 if report["blocked"] else 0


if __name__ == "__main__":
    sys.exit(main())
