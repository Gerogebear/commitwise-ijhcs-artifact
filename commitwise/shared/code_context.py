from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

COMMITWISE_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = COMMITWISE_DIR.parent


def _resolve_tasks_root() -> Path:
    candidates = [
        REPO_ROOT / "tasks",
        REPO_ROOT / "cpp_tasks",
        COMMITWISE_DIR / "cpp_tasks",
    ]
    for candidate in candidates:
        if (candidate / "baseline_repo").exists() and (candidate / "tasks").exists():
            return candidate
    return candidates[0]


TASKS_ROOT = _resolve_tasks_root()
BASELINE_REPO_DIR = TASKS_ROOT / "baseline_repo"
TASKS_DIR = TASKS_ROOT / "tasks"


@dataclass(frozen=True)
class Stage1TaskContext:
    task_id: str
    baseline_repo_dir: Path
    task_repo_dir: Path
    task_readme_path: Path | None
    task_card_path: Path | None


def resolve_stage1_baseline_repo() -> Path:
    return BASELINE_REPO_DIR


def resolve_stage1_task_repo(task_id: str) -> Path:
    return TASKS_DIR / task_id


def _existing(path: Path) -> Path | None:
    return path if path.exists() else None


def build_stage1_task_context(task_id: str) -> Stage1TaskContext:
    repo_dir = resolve_stage1_task_repo(task_id)
    return Stage1TaskContext(
        task_id=task_id,
        baseline_repo_dir=resolve_stage1_baseline_repo(),
        task_repo_dir=repo_dir,
        task_readme_path=_existing(repo_dir / "README.md"),
        task_card_path=_existing(repo_dir / "TASK.md"),
    )


def load_task_text(path: Path | None) -> str | None:
    if path is None or not path.exists():
        return None
    return path.read_text(encoding="utf-8")
