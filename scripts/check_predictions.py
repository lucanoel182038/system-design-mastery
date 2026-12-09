"""Fail if a "Predict, then run" answer in any README differs from a real run.

Every chapter and design README has experiments like "change LIMIT to 20: what happens?",
with the answer hidden in a <details> block. Each answer quotes output lines from a real run of
the changed demo. This script makes that change in memory (no file is written), runs the demo
and checks that every quoted line appears in its output, so the answers can never drift.

Usage (from the repo root):   python scripts/check_predictions.py

The marker, inside the answer, followed by a ```text block of lines to find:

    <!-- predict: LIMIT_PER_SECOND = 10 => LIMIT_PER_SECOND = 20 -->
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
FOLDER = re.compile(r"^\d{2}-[a-z0-9-]+$")
# Match OLD and NEW on a single line so a malformed marker can't swallow a later valid one.
EXPERIMENT = re.compile(r"<!-- predict: ([^\n]+?) => ([^\n]+?) -->\s*```text\n(.*?)```", re.DOTALL)
# Run the changed source as if it were demo.py itself, so its imports and paths still work.
RUNNER = ("import sys; sys.path.insert(0, '.'); source = sys.stdin.read(); "
          "exec(compile(source, 'demo.py', 'exec'), "
          "{'__name__': '__main__', '__file__': sys.argv[1]})")


def run_changed_demo(folder: Path, old: str, new: str) -> str:
    source = (folder / "demo.py").read_text(encoding="utf-8")
    if source.count(old) != 1:
        raise ValueError(f"expected {old!r} exactly once in demo.py, found {source.count(old)}")
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    result = subprocess.run(
        [sys.executable, "-c", RUNNER, str(folder / "demo.py")], cwd=folder,
        input=source.replace(old, new), capture_output=True, text=True, encoding="utf-8",
        env=env, timeout=120,
    )
    if result.returncode != 0:
        raise RuntimeError(f"the changed demo exited with code {result.returncode}:\n"
                           f"{result.stderr}")
    return result.stdout


def check_folder(folder: Path) -> tuple[int, list[str]]:
    """(experiments found, problems) for one chapter or design."""
    readme = folder / "README.md"
    text = readme.read_text(encoding="utf-8")
    marker_count = text.count("<!-- predict:")
    experiments = EXPERIMENT.findall(text)
    problems = []
    # Fall back to the full path so tests can pass folders outside REPO_ROOT.
    try:
        readme_path = readme.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        readme_path = readme.as_posix()
    if marker_count != len(experiments):
        problems.append(
            f"{readme_path}: found {marker_count} '<!-- predict:' marker(s), "
            f"but only {len(experiments)} matched an experiment "
            f"(check for a malformed marker or text before its ```text block)"
        )
    for old, new, expected in experiments:
        expected_lines = [line.strip() for line in expected.splitlines() if line.strip()]
        if not expected_lines:
            problems.append(
                f"{readme_path}: {new}: prediction block has no non-blank lines to check"
            )
            continue
        try:
            output = {line.strip() for line in run_changed_demo(folder, old, new).splitlines()}
        except (ValueError, RuntimeError) as error:
            problems.append(f"{readme_path}: {new}: {error}")
            continue
        for line in expected_lines:
            # Answers may quote lines from anywhere in the output, so compare stripped lines.
            if line not in output:
                problems.append(f"{readme_path}: {new}: this line is not in the real output:\n"
                                f"    {line}")
    return len(experiments), problems


def main() -> int:
    folders = [
        path for base in (REPO_ROOT, REPO_ROOT / "designs") if base.is_dir()
        for path in sorted(base.iterdir()) if path.is_dir() and FOLDER.match(path.name)
    ]
    total, problems = 0, []
    for folder in folders:
        count, folder_problems = check_folder(folder)
        total += count
        status = "FAIL" if folder_problems else ("ok  " if count else "none")
        print(f"{status}  {folder.relative_to(REPO_ROOT).as_posix()} ({count})")
        problems.extend(folder_problems)
    for problem in problems:
        print("\n" + problem)
    print(f"\n{total} experiment(s) checked, {len(problems)} problem(s).")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
