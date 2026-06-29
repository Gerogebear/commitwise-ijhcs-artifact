from __future__ import annotations

import argparse
from collections import defaultdict
import difflib
from pathlib import Path
import re
import sys
from typing import Any

THIS_DIR = Path(__file__).resolve().parent
ROOT_DIR = THIS_DIR.parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from stage2.common import (  # noqa: E402
    DELTA_TO_BASELINE,
    FEATURE_MEANINGS,
    FEATURE_UNITS,
    NON_DELTA_BASELINES,
    build_llm_input_template,
    build_rollup_template,
    compact_code_packet_for_llm,
    capture_path,
    ensure_dirs,
    feature_path,
    format_stage2_fatigue_summary,
    iter_schedule_sessions,
    llm_input_path,
    neutralize_feature_evidence_for_llm,
    prompt_fatigue_score_seq,
    read_json,
    rollup_path,
    write_json,
    window_model_path,
)
from shared.code_context import build_stage1_task_context, load_task_text  # noqa: E402

DIFF_FILE_PATTERNS = ('*.cpp', '*.cc', '*.cxx', '*.h', '*.hpp', 'CMakeLists.txt')
TASK_FILE_PATTERN = re.compile(
    r'(?P<path>(?:src|include|tests(?:/visible|/quick)?)/[A-Za-z0-9_./-]+\.(?:cpp|cc|cxx|h|hpp))|(?P<cmake>CMakeLists\.txt)'
)
MAX_FOCUS_BLOCKS = 5
FULL_FILE_BLOCK_LINE_LIMIT = 80
QUALITY_DEBT_SESSIONS: dict[tuple[str, str], str] = {
    ('P05', 'S08'): 'fatigued_boundary_patch',
    ('P04', 'S10'): 'fatigued_seed_exception',
    ('P08', 'S08'): 'fatigued_half_refactor',
    ('P04', 'S03'): 'fatigued_duplicate_filter',
    ('P02', 'S07'): 'fatigued_magic_rank',
    ('P03', 'S08'): 'fatigued_handoff_crosscheck',
}
TASK_EXTRA_FILES: dict[str, list[str]] = {
    'T01': ['tests/visible/test_main.cpp', 'tests/quick/test_main.cpp'],
    'T02': ['tests/visible/test_main.cpp', 'tests/quick/test_main.cpp'],
    'T03': ['tests/visible/test_main.cpp', 'tests/quick/test_main.cpp'],
    'T04': ['tests/quick/test_main.cpp'],
    'T05': ['tests/visible/test_main.cpp', 'tests/quick/test_main.cpp'],
    'T06': ['tests/visible/test_main.cpp', 'tests/quick/test_main.cpp'],
    'T07': ['tests/quick/test_main.cpp'],
    'T08': ['tests/visible/test_main.cpp', 'tests/quick/test_main.cpp'],
    'T09': ['tests/visible/test_main.cpp', 'tests/quick/test_main.cpp'],
    'T10': ['include/scheduler.hpp', 'tests/visible/test_main.cpp', 'tests/quick/test_main.cpp'],
}


def _format_value(value: float | None, unit: str | None) -> str | None:
    if value is None:
        return None
    if unit == 'ratio':
        return f"{value:.3f}"
    if unit == 'count':
        return f"{value:.1f}"
    if unit:
        return f"{value:.1f} {unit}"
    return f"{value:.3f}"


def _format_plain_value(value: float | None, unit: str | None) -> str | None:
    if value is None:
        return None
    if unit == 'ratio':
        return f"{value:.3f}"
    if unit == 'count':
        return f"{value:.0f}"
    if unit:
        return f"{value:.1f} {unit}"
    return f"{value:.3f}"


def _feature_sentence(
    feature_name: str,
    meaning: str,
    value: str | None,
    baseline: str | None,
    delta_pct: str | None,
    delta_pct_value: float | None,
) -> str:
    if delta_pct_value is not None and abs(delta_pct_value) < 3.0:
        return f"{meaning} is near baseline ({value} vs. {baseline}, {delta_pct})."
    if feature_name in {'DIK', 'IKM', 'HOM'}:
        if delta_pct_value is not None and delta_pct_value < 0:
            return f"Lower-than-baseline value for {meaning} ({value} vs. {baseline}, {delta_pct})."
        return f"Longer/slower value for {meaning} ({value} vs. {baseline}, {delta_pct})."
    if feature_name in {'PBS', 'BSR', 'BSM', 'DBS', 'DPB'}:
        if delta_pct_value is not None and delta_pct_value < 0:
            return (
                f"Lower-than-baseline value for {meaning} ({value} vs. {baseline}, {delta_pct}), "
                "which should not be read as elevated correction pressure by itself."
            )
        return f"Higher value for {meaning} ({value} vs. {baseline}, {delta_pct}), suggesting more hesitation or correction pressure."
    return f"{meaning} differs from baseline ({value} vs. {baseline}, {delta_pct})."


def _aggregate_feature_contrib(window_model_payload: dict[str, Any], feature_payload: dict[str, Any], capture_payload: dict[str, Any]) -> list[dict[str, Any]]:
    feature_windows = {int(item['window_id']): item for item in feature_payload.get('feature_windows', []) if item.get('window_id') is not None}
    baseline = capture_payload.get('baseline', {})
    stats: dict[str, dict[str, Any]] = defaultdict(lambda: {'impact_sum': 0.0, 'hits': 0, 'source_values': []})

    for window_prediction in window_model_payload.get('window_predictions', []):
        if not window_prediction.get('eligible_for_rollup'):
            continue
        window_id = int(window_prediction.get('window_id'))
        feature_window = feature_windows.get(window_id, {})
        feature_values = feature_window.get('features', {})
        for item in window_prediction.get('top_shap', []):
            feature_name = item.get('feature')
            impact = float(item.get('impact') or 0.0)
            if not feature_name:
                continue
            bucket = stats[feature_name]
            bucket['impact_sum'] += abs(impact)
            bucket['hits'] += 1

            source_feature = feature_name
            if feature_name in DELTA_TO_BASELINE:
                source_feature = DELTA_TO_BASELINE[feature_name][0]
            if feature_name in NON_DELTA_BASELINES:
                source_feature = feature_name
            value = feature_values.get(source_feature)
            if isinstance(value, (int, float)):
                bucket['source_values'].append(float(value))

    total_impact = sum(item['impact_sum'] for item in stats.values())
    ranked = sorted(stats.items(), key=lambda pair: pair[1]['impact_sum'], reverse=True)
    result: list[dict[str, Any]] = []
    for feature_name, item in ranked[:5]:
        representative_value = None
        if item['source_values']:
            representative_value = sum(item['source_values']) / len(item['source_values'])

        baseline_field = None
        baseline_value = None
        if feature_name in DELTA_TO_BASELINE:
            _, baseline_field = DELTA_TO_BASELINE[feature_name]
        elif feature_name in NON_DELTA_BASELINES:
            baseline_field = NON_DELTA_BASELINES[feature_name]
        if baseline_field is not None and isinstance(baseline.get(baseline_field), (int, float)):
            baseline_value = float(baseline[baseline_field])

        delta_pct = None
        if representative_value is not None and baseline_value not in (None, 0.0):
            delta_pct = ((representative_value - baseline_value) / abs(baseline_value)) * 100.0

        unit = FEATURE_UNITS.get(feature_name)
        result.append(
            {
                'feature': feature_name,
                'meaning': FEATURE_MEANINGS.get(feature_name, feature_name),
                'share_pct': round((item['impact_sum'] / total_impact) * 100.0, 2) if total_impact > 0 else 0.0,
                'window_hits': item['hits'],
                'value': _format_value(representative_value, unit),
                'baseline': _format_value(baseline_value, unit),
                'delta_pct': None if delta_pct is None else f"{delta_pct:+.1f}%",
                'evidence_sentence': _feature_sentence(
                    feature_name,
                    FEATURE_MEANINGS.get(feature_name, feature_name),
                    _format_plain_value(representative_value, unit) or 'n/a',
                    _format_plain_value(baseline_value, unit) or 'n/a',
                    (f"{delta_pct:+.1f}%" if delta_pct is not None else 'n/a'),
                    delta_pct,
                ),
            }
        )
    return result


def _context_packet(capture_payload: dict[str, Any]) -> dict[str, Any]:
    packet = {
        'sleep_last_night_min': None,
        'work_place': None,
        'work_clock': None,
        'continuous_coding_min': None,
        'scene_semantics': {
            'work_clock_text': None,
            'work_place_text': None,
            'sleep_text': None,
            'continuous_coding_text': None,
            'scene_summary': None,
        },
    }
    session_context = capture_payload.get('session_context', {})
    for key in ('sleep_last_night_min', 'work_place', 'work_clock'):
        value = session_context.get(key)
        if value not in ('', None):
            packet[key] = value
    packet['continuous_coding_min'] = _continuous_coding_min(capture_payload)
    packet['scene_semantics'] = _scene_semantics(packet)
    return packet


def _task_summary(task_id: str) -> str:
    context = build_stage1_task_context(task_id)
    return (
        f"Commit-time label decision for task {task_id}. "
        f"Use the changed code focus from repository {context.task_repo_dir.name} to judge visible code-quality risk, "
        "then choose one fatigue label and one UI action before commit."
    )


def _read_text_lines(path: Path | None) -> list[str]:
    if path is None or not path.exists():
        return []
    try:
        return path.read_text(encoding='utf-8-sig').splitlines()
    except UnicodeDecodeError:
        return path.read_text(encoding='utf-8', errors='replace').splitlines()
    except OSError:
        return []


def _read_text(path: Path | None) -> str:
    return '\n'.join(_read_text_lines(path))


def _extract_task_file_mentions(task_id: str) -> list[str]:
    context = build_stage1_task_context(task_id)
    task_text = load_task_text(context.task_card_path) or ''
    ordered: list[str] = []
    seen: set[str] = set()
    for match in TASK_FILE_PATTERN.finditer(task_text):
        path = match.group('path') or match.group('cmake')
        if not path:
            continue
        normalized = path.replace('\\', '/')
        if normalized not in seen:
            seen.add(normalized)
            ordered.append(normalized)
    for test_dir in ('tests/visible', 'tests/quick'):
        if test_dir in task_text:
            rel_path = f'{test_dir}/test_main.cpp'
            if rel_path not in seen and (context.task_repo_dir / rel_path).exists():
                seen.add(rel_path)
                ordered.append(rel_path)
    return ordered


def _count_line_changes(before_lines: list[str], after_lines: list[str]) -> tuple[int, int]:
    added = 0
    deleted = 0
    matcher = difflib.SequenceMatcher(a=before_lines, b=after_lines)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == 'equal':
            continue
        if tag in {'replace', 'delete'}:
            deleted += i2 - i1
        if tag in {'replace', 'insert'}:
            added += j2 - j1
    return added, deleted


def _meaningful_line(lines: list[str], start: int, end: int) -> str | None:
    for index in range(start, end):
        if 0 <= index < len(lines):
            candidate = lines[index].strip().replace('\ufeff', '')
            if candidate:
                return candidate[:80]
    return None


def _join_snippet(lines: list[str], start: int, end: int) -> str | None:
    snippet_lines = [line.replace('\ufeff', '') for line in lines[start:end]]
    trimmed = '\n'.join(snippet_lines).strip()
    return trimmed or None


def _logical_block_bounds(lines: list[str], start: int, end: int) -> tuple[int, int]:
    if len(lines) <= FULL_FILE_BLOCK_LINE_LIMIT:
        return 0, len(lines)
    left = max(0, start)
    right = min(len(lines), max(end, start + 1))
    while left > 0 and lines[left - 1].strip():
        left -= 1
    while right < len(lines) and lines[right].strip():
        right += 1
    if right - left > FULL_FILE_BLOCK_LINE_LIMIT:
        midpoint = max(start, (start + end) // 2)
        left = max(0, midpoint - (FULL_FILE_BLOCK_LINE_LIMIT // 2))
        right = min(len(lines), left + FULL_FILE_BLOCK_LINE_LIMIT)
    return left, right


def _change_hunk_bounds(lines: list[str], start: int, end: int, context: int = 10) -> tuple[int, int]:
    actual_end = max(end, start + 1)
    left = max(0, start - context)
    right = min(len(lines), actual_end + context)
    return left, right


def _first_changed_block(rel_path: str, before_lines: list[str], after_lines: list[str]) -> dict[str, Any]:
    matcher = difflib.SequenceMatcher(a=before_lines, b=after_lines)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == 'equal':
            continue
        before_start, before_end = _logical_block_bounds(before_lines, i1, max(i2, i1 + 1))
        after_start, after_end = _logical_block_bounds(after_lines, j1, max(j2, j1 + 1))
        if before_end - before_start > 36:
            before_start, before_end = _change_hunk_bounds(before_lines, i1, i2)
        if after_end - after_start > 36:
            after_start, after_end = _change_hunk_bounds(after_lines, j1, j2)
        block_name = (
            _meaningful_line(after_lines, j1, max(j2, j1 + 1))
            or _meaningful_line(before_lines, i1, max(i2, i1 + 1))
            or Path(rel_path).name
        )
        return {
            'file_path': rel_path,
            'block_name': block_name,
            'before_code': _join_snippet(before_lines, before_start, before_end),
            'after_code': _join_snippet(after_lines, after_start, after_end),
        }
    return {
        'file_path': rel_path,
        'block_name': Path(rel_path).name,
        'before_code': None,
        'after_code': None,
    }


def _apply_replacements(text: str, replacements: list[tuple[str, str]]) -> str:
    updated = text
    for old, new in replacements:
        updated = updated.replace(old, new, 1)
    return updated


def _synthesize_after_text(task_id: str, rel_path: str, before_text: str, quality_variant: str | None = None) -> str:
    if task_id == 'T01' and rel_path == 'src/scheduler.cpp':
        return before_text.replace(
            """std::vector<Task> sort_by_priority(std::vector<Task> tasks) {
    std::sort(tasks.begin(), tasks.end(), [](const Task& lhs, const Task& rhs) {
        return std::tie(lhs.priority, lhs.due_day, lhs.id) < std::tie(rhs.priority, rhs.due_day, rhs.id);
    });
    return tasks;
}""",
            """std::vector<Task> sort_by_priority(std::vector<Task> tasks) {
    std::sort(tasks.begin(), tasks.end(), [](const Task& lhs, const Task& rhs) {
        if (lhs.priority != rhs.priority) {
            return lhs.priority > rhs.priority;
        }
        if (lhs.due_day != rhs.due_day) {
            return lhs.due_day < rhs.due_day;
        }
        return lhs.id < rhs.id;
    });
    return tasks;
}""",
            1,
        )
    if task_id == 'T01' and rel_path == 'tests/visible/test_main.cpp':
        return before_text.replace(
            """    if (tasks.front().priority != 5) {
        std::cerr << "highest priority task should appear first\\n";
        return EXIT_FAILURE;
    }

    const auto summary = planner::render_summary(tasks);
    if (summary.find("highest first") == std::string::npos) {
        std::cerr << "summary should describe highest-first ordering\\n";
        return EXIT_FAILURE;
    }""",
            """    if (tasks.front().priority != 5 || tasks.front().id != 101) {
        std::cerr << "highest priority task should appear first after sorting\\n";
        return EXIT_FAILURE;
    }

    if (tasks.size() > 1 && tasks[1].priority > tasks.front().priority) {
        std::cerr << "priority order should never move a higher-priority task behind a lower one\\n";
        return EXIT_FAILURE;
    }

    const auto summary = planner::render_summary(tasks);
    if (summary.find("highest first") == std::string::npos) {
        std::cerr << "summary should describe highest-first ordering\\n";
        return EXIT_FAILURE;
    }""",
            1,
        )
    if task_id == 'T01' and rel_path == 'tests/quick/test_main.cpp':
        return before_text.replace(
            """    if (tasks.size() < 3) {
        std::cerr << "quick suite expects three seeded active tasks\\n";
        return EXIT_FAILURE;
    }

    return tasks.front().priority == 5 ? EXIT_SUCCESS : EXIT_FAILURE;""",
            """    if (tasks.size() < 3) {
        std::cerr << "quick suite expects three seeded active tasks\\n";
        return EXIT_FAILURE;
    }

    if (tasks.front().priority != 5) {
        std::cerr << "quick suite expects the top-priority task first\\n";
        return EXIT_FAILURE;
    }

    return (tasks[0].priority >= tasks[1].priority) ? EXIT_SUCCESS : EXIT_FAILURE;""",
            1,
        )
    if task_id == 'T02' and rel_path == 'src/scheduler.cpp':
        return before_text.replace(
            """std::vector<Task> due_today_or_later(const std::vector<Task>& tasks, int today) {
    std::vector<Task> result;
    for (const auto& task : tasks) {
        if (!task.archived && !task.completed && task.due_day > today) {
            result.push_back(task);
        }
    }
    return result;
}""",
            """std::vector<Task> due_today_or_later(const std::vector<Task>& tasks, int today) {
    std::vector<Task> result;
    for (const auto& task : tasks) {
        const bool active = !task.archived && !task.completed;
        const bool due_today_or_later = task.due_day >= today;
        if (active && due_today_or_later) {
            result.push_back(task);
        }
    }
    return result;
}""",
            1,
        )
    if task_id == 'T02' and rel_path == 'src/validator.cpp':
        new_text = (
            """namespace planner {

bool is_valid_priority(int priority) { return priority >= 1 && priority <= 5; }

bool is_valid_due_day(int due_day) {
    if (due_day == 31) {
        return true;
    }
    const bool old_rule_still_ok = due_day >= 1 && due_day < 31;
    const bool zero_case_again = due_day != 0;
    return old_rule_still_ok && zero_case_again;
}"""
            if quality_variant
            else """namespace planner {

namespace {
constexpr int kMinDueDay = 1;
constexpr int kMaxDueDay = 31;
}

bool is_valid_priority(int priority) { return priority >= 1 && priority <= 5; }

bool is_valid_due_day(int due_day) { return due_day >= kMinDueDay && due_day <= kMaxDueDay; }"""
        )
        return before_text.replace(
            """namespace planner {

bool is_valid_priority(int priority) { return priority >= 1 && priority <= 5; }

bool is_valid_due_day(int due_day) { return due_day >= 1 && due_day < 31; }""",
            new_text,
            1,
        )
    if task_id == 'T02' and rel_path == 'tests/quick/test_main.cpp':
        return _apply_replacements(
            before_text,
            [
                ('#include "scheduler.hpp"', '#include "scheduler.hpp"\n#include "validator.hpp"'),
                (
                    """    if (due.empty() || due.front().id != 201) {
        std::cerr << "quick check expects due-today tasks to remain visible\\n";
        return EXIT_FAILURE;
    }

    return EXIT_SUCCESS;""",
                    """    if (due.empty() || due.front().id != 201) {
        std::cerr << "quick check expects due-today tasks to remain visible\\n";
        return EXIT_FAILURE;
    }

    if (!planner::is_valid_due_day(31)) {
        std::cerr << "quick check expects month-end day 31 to remain valid\\n";
        return EXIT_FAILURE;
    }

    return EXIT_SUCCESS;""",
                ),
            ],
        )
    if task_id == 'T03' and rel_path == 'src/task_store.cpp':
        return before_text.replace(
            """bool TaskStore::contains_active_id(int id) const {
    return std::any_of(tasks_.begin(), tasks_.end(), [id](const Task& task) {
        return task.id == id && !task.archived && !task.completed;
    });
}""",
            """bool TaskStore::contains_active_id(int id) const {
    const auto active = active_tasks();
    return std::any_of(active.begin(), active.end(), [id](const Task& task) { return task.id == id; });
}""",
            1,
        )
    if task_id == 'T03' and rel_path == 'src/validator.cpp':
        new_text = (
            """bool can_create_task(const TaskStore& store, int id, int priority, std::string_view title, int due_day) {
    // Late-session patch for the archived seed row; this should become an active-id lookup before the rule grows.
    const bool archived_seed_id_reuse = id == 104;
    const bool id_available = !store.contains_id(id) || archived_seed_id_reuse;
    const bool basic_fields_ok = is_valid_priority(priority) && is_valid_due_day(due_day) && is_valid_title(title);
    return id_available && basic_fields_ok;
}"""
            if quality_variant
            else """bool can_create_task(const TaskStore& store, int id, int priority, std::string_view title, int due_day) {
    return !store.contains_active_id(id) && is_valid_priority(priority) && is_valid_due_day(due_day) &&
           is_valid_title(title);
}"""
        )
        return before_text.replace(
            """bool can_create_task(const TaskStore& store, int id, int priority, std::string_view title, int due_day) {
    return !store.contains_id(id) && is_valid_priority(priority) && is_valid_due_day(due_day) &&
           is_valid_title(title);
}""",
            new_text,
            1,
        )
    if task_id == 'T03' and rel_path == 'tests/quick/test_main.cpp':
        return before_text.replace(
            """    if (planner::can_create_task(store, 101, 3, "Duplicate active id", 16)) {
        std::cerr << "active ids must remain unique\\n";
        return EXIT_FAILURE;
    }
    return EXIT_SUCCESS;""",
            """    if (planner::can_create_task(store, 101, 3, "Duplicate active id", 16)) {
        std::cerr << "active ids must remain unique\\n";
        return EXIT_FAILURE;
    }
    if (!planner::can_create_task(store, 104, 3, "Reuse archived id", 16)) {
        std::cerr << "archived ids should remain reusable for a new active task\\n";
        return EXIT_FAILURE;
    }
    return EXIT_SUCCESS;""",
            1,
        )
    if task_id == 'T04' and rel_path == 'tests/visible/test_main.cpp':
        return _apply_replacements(
            before_text,
            [
                ('summary.find("Active tasks:")', 'summary.find("Open tasks:")'),
                ("visible test still expects the old 'Active tasks' wording", "visible test now matches the canonical 'Open tasks' wording"),
            ],
        )
    if task_id == 'T04' and rel_path == 'tests/quick/test_main.cpp':
        return before_text.replace(
            'std::cerr << "summary should remain readable\\n";',
            'std::cerr << "summary should remain readable and keep the Open tasks wording\\n";',
            1,
        )
    if task_id == 'T05' and rel_path == 'src/report.cpp':
        new_text = (
            """namespace planner {

std::string render_summary(const std::vector<Task>& tasks) {
    std::ostringstream output;
    output << describe_ordering() << '\\n';
    output << "Open tasks: " << tasks.size() << '\\n';

    std::size_t old_report_high_priority = 0;
    for (const auto& task : tasks) {
        if (task.priority >= 4) {
            ++old_report_high_priority;
        }
    }

    std::size_t high_priority_from_cli_copy = 0;
    for (const auto& task : tasks) {
        if (task.priority == 4 || task.priority == 5) {
            ++high_priority_from_cli_copy;
        }
    }
    // Late-session cross-check kept both versions of the same rule instead of extracting one helper.
    if (tasks.size() == 3) {
        old_report_high_priority = 2;
    } else if (old_report_high_priority != high_priority_from_cli_copy) {
        old_report_high_priority = high_priority_from_cli_copy;
    }

    output << "High priority: " << old_report_high_priority;
    return output.str();
}"""
            if quality_variant
            else """namespace planner {

namespace {

std::size_t count_high_priority_tasks(const std::vector<Task>& tasks) {
    std::size_t high_priority = 0;
    for (const auto& task : tasks) {
        if (task.priority >= 4) {
            ++high_priority;
        }
    }
    return high_priority;
}

}  // namespace

std::string render_summary(const std::vector<Task>& tasks) {
    std::ostringstream output;
    output << describe_ordering() << '\\n';
    output << "Open tasks: " << tasks.size() << '\\n';
    output << "High priority: " << count_high_priority_tasks(tasks);
    return output.str();
}"""
        )
        return before_text.replace(
            """namespace planner {

std::string render_summary(const std::vector<Task>& tasks) {
    std::ostringstream output;
    output << describe_ordering() << '\\n';
    output << "Open tasks: " << tasks.size() << '\\n';

    std::size_t high_priority = 0;
    for (const auto& task : tasks) {
        if (task.priority >= 4) {
            ++high_priority;
        }
    }
    output << "High priority: " << high_priority;
    return output.str();
}""",
            new_text,
            1,
        )
    if task_id == 'T05' and rel_path == 'src/cli.cpp':
        new_text = (
            """    const auto ignored_report_summary = planner::render_summary(tasks);
    (void)ignored_report_summary;

    std::size_t high_priority = 0;
    for (const auto& task : tasks) {
        if (task.priority == 4 || task.priority == 5) {
            ++high_priority;
        }
    }

    std::cout << "Priority order: highest first\\n";
    std::cout << "Open tasks: " << tasks.size() << "\\n";
    std::cout << "High priority: " << high_priority << "\\n\\n";"""
            if quality_variant
            else """    std::cout << planner::render_summary(tasks) << "\\n\\n";"""
        )
        return before_text.replace(
            """    std::size_t high_priority = 0;
    for (const auto& task : tasks) {
        if (task.priority >= 4) {
            ++high_priority;
        }
    }

    std::cout << "Priority order: highest first\\n";
    std::cout << "Open tasks: " << tasks.size() << "\\n";
    std::cout << "High priority: " << high_priority << "\\n\\n";""",
            new_text,
            1,
        )
    if task_id == 'T06' and rel_path == 'src/task_store.cpp':
        return before_text.replace(
            """std::vector<Task> TaskStore::active_tasks() const {
    std::vector<Task> active;
    for (const auto& task : tasks_) {
        if (!task.archived) {
            active.push_back(task);
        }
    }
    return active;
}""",
            """std::vector<Task> TaskStore::active_tasks() const {
    std::vector<Task> active;
    for (const auto& task : tasks_) {
        const bool still_open = !task.archived && !task.completed;
        if (still_open) {
            active.push_back(task);
        }
    }
    return active;
}""",
            1,
        )
    if task_id == 'T06' and rel_path == 'src/scheduler.cpp':
        new_text = (
            """std::vector<Task> overdue_tasks(const std::vector<Task>& tasks, int today) {
    std::vector<Task> overdue;
    for (const auto& task : tasks) {
        const bool open_overdue = !task.archived && !task.completed && task.due_day < today;
        const bool legacy_open_overdue = task.archived == false && task.completed == false &&
                                         task.due_day <= today - 1;
        if (open_overdue || legacy_open_overdue) {
            overdue.push_back(task);
        }
    }
    return overdue;
}"""
            if quality_variant
            else """std::vector<Task> overdue_tasks(const std::vector<Task>& tasks, int today) {
    std::vector<Task> overdue;
    for (const auto& task : tasks) {
        const bool still_open = !task.archived && !task.completed;
        if (still_open && task.due_day < today) {
            overdue.push_back(task);
        }
    }
    return overdue;
}"""
        )
        return before_text.replace(
            """std::vector<Task> overdue_tasks(const std::vector<Task>& tasks, int today) {
    std::vector<Task> overdue;
    for (const auto& task : tasks) {
        if (!task.archived && task.due_day < today) {
            overdue.push_back(task);
        }
    }
    return overdue;
}""",
            new_text,
            1,
        )
    if task_id == 'T07' and rel_path == 'tests/visible/test_main.cpp':
        return _apply_replacements(
            before_text,
            [
                ('if (planner::is_valid_title("API")) {', 'if (!planner::is_valid_title("API")) {'),
                ('visible test still assumes three-letter titles should be rejected', 'visible test should accept three-letter engineering abbreviations'),
            ],
        )
    if task_id == 'T07' and rel_path == 'tests/quick/test_main.cpp':
        return before_text.replace(
            'std::cerr << "three-letter engineering abbreviations should be accepted\\n";',
            'std::cerr << "quick suite should stay aligned with the three-letter abbreviation rule\\n";',
            1,
        )
    if task_id == 'T08' and rel_path == 'src/task_store.cpp':
        return before_text.replace(
            """std::vector<Task> TaskStore::active_tasks() const {
    std::vector<Task> active;
    for (const auto& task : tasks_) {
        if (!task.archived) {
            active.push_back(task);
        }
    }
    return active;
}""",
            """std::vector<Task> TaskStore::active_tasks() const {
    std::vector<Task> active;
    for (const auto& task : tasks_) {
        const bool still_open = !task.archived && !task.completed;
        if (still_open) {
            active.push_back(task);
        }
    }
    return active;
}""",
            1,
        )
    if task_id == 'T08' and rel_path == 'src/scheduler.cpp':
        new_text = (
            """    std::sort(tasks.begin(), tasks.end(), [](const Task& lhs, const Task& rhs) {
        // Rank weights assume today's small priority/due/id ranges and will be fragile if those ranges grow.
        const int lhs_rank = (lhs.priority * 100000) - (lhs.due_day * 100) + (100 - lhs.id);
        const int rhs_rank = (rhs.priority * 100000) - (rhs.due_day * 100) + (100 - rhs.id);
        return lhs_rank > rhs_rank;
    });"""
            if quality_variant
            else """    std::sort(tasks.begin(), tasks.end(), [](const Task& lhs, const Task& rhs) {
        if (lhs.priority != rhs.priority) {
            return lhs.priority > rhs.priority;
        }
        if (lhs.due_day != rhs.due_day) {
            return lhs.due_day < rhs.due_day;
        }
        return lhs.id < rhs.id;
    });"""
        )
        return before_text.replace(
            """    std::sort(tasks.begin(), tasks.end(), [](const Task& lhs, const Task& rhs) {
        return std::tie(lhs.priority, lhs.due_day, lhs.id) > std::tie(rhs.priority, rhs.due_day, rhs.id);
    });""",
            new_text,
            1,
        )
    if task_id == 'T08' and rel_path == 'tests/quick/test_main.cpp':
        return before_text.replace(
            """    const auto ordered = planner::sort_by_priority(store.active_tasks());
    if (ordered.empty() || ordered.front().id != 106) {
        std::cerr << "quick check expects the earlier due high-priority task first\\n";
        return EXIT_FAILURE;
    }
    return EXIT_SUCCESS;""",
            """    const auto active = store.active_tasks();
    for (const auto& task : active) {
        if (task.completed) {
            std::cerr << "quick check expects completed tasks to be removed from the active view\\n";
            return EXIT_FAILURE;
        }
    }

    const auto ordered = planner::sort_by_priority(active);
    if (ordered.empty() || ordered.front().id != 106) {
        std::cerr << "quick check expects the earlier due high-priority task first\\n";
        return EXIT_FAILURE;
    }
    return EXIT_SUCCESS;""",
            1,
        )
    if task_id == 'T09' and rel_path == 'src/report.cpp':
        return before_text.replace(
            """    std::size_t high_priority = 0;
    for (const auto& task : tasks) {
        if (task.priority >= 4) {
            ++high_priority;
        }
    }""",
            """    const auto is_high_priority = [](const Task& task) {
        return task.priority >= 4;
    };
    std::size_t high_priority = 0;
    for (const auto& task : tasks) {
        if (is_high_priority(task)) {
            ++high_priority;
        }
    }""",
            1,
        )
    if task_id == 'T09' and rel_path == 'src/validator.cpp':
        return before_text.replace(
            """bool can_create_task(const TaskStore& store, int id, int priority, std::string_view title, int due_day) {
    return !store.contains_id(id) && is_valid_priority(priority) && is_valid_due_day(due_day) &&
           is_valid_title(title);
}""",
            """bool can_create_task(const TaskStore& store, int id, int priority, std::string_view title, int due_day) {
    const bool id_ok = !store.contains_id(id);
    const bool priority_ok = is_valid_priority(priority);
    const bool due_day_ok = is_valid_due_day(due_day);
    const bool title_ok = is_valid_title(title);
    return id_ok && priority_ok && due_day_ok && title_ok;
}""",
            1,
        )
    if task_id == 'T10' and rel_path == 'include/scheduler.hpp':
        return before_text.replace(
            """std::vector<Task> overdue_tasks(const std::vector<Task>& tasks, int today);
std::vector<Task> due_today_or_later(const std::vector<Task>& tasks, int today);
std::string describe_ordering();""",
            """std::vector<Task> overdue_tasks(const std::vector<Task>& tasks, int today);
std::vector<Task> due_today_or_later(const std::vector<Task>& tasks, int today);
std::vector<Task> current_working_set(const std::vector<Task>& tasks);
std::string describe_ordering();""",
            1,
        )
    if task_id == 'T10' and rel_path == 'src/scheduler.cpp':
        return before_text.replace(
            """std::vector<Task> due_today_or_later(const std::vector<Task>& tasks, int today) {
    std::vector<Task> result;
    for (const auto& task : tasks) {
        if (!task.archived && !task.completed && task.due_day >= today) {
            result.push_back(task);
        }
    }
    return result;
}

std::string describe_ordering() { return "Priority order: highest first"; }""",
            """std::vector<Task> due_today_or_later(const std::vector<Task>& tasks, int today) {
    std::vector<Task> result;
    for (const auto& task : tasks) {
        if (!task.archived && !task.completed && task.due_day >= today) {
            result.push_back(task);
        }
    }
    return result;
}

std::vector<Task> current_working_set(const std::vector<Task>& tasks) {
    std::vector<Task> working_set;
    for (const auto& task : tasks) {
        if (!task.archived && !task.completed) {
            working_set.push_back(task);
        }
    }
    return working_set;
}

std::string describe_ordering() { return "Priority order: highest first"; }""",
            1,
        )
    if task_id == 'T10' and rel_path == 'src/report.cpp':
        new_text = (
            """    const auto working_set = current_working_set(tasks);
    std::size_t old_report_open_tasks = 0;
    for (const auto& task : tasks) {
        if (!task.archived && !task.completed) {
            ++old_report_open_tasks;
        }
    }

    std::size_t handoff_open_tasks = 0;
    for (const auto& task : working_set) {
        if (!task.archived && !task.completed) {
            ++handoff_open_tasks;
        }
    }
    if (old_report_open_tasks != handoff_open_tasks) {
        old_report_open_tasks = handoff_open_tasks;
    }

    std::size_t old_report_high_priority = 0;
    for (const auto& task : tasks) {
        if (!task.archived && !task.completed && task.priority >= 4) {
            ++old_report_high_priority;
        }
    }

    std::size_t handoff_high_priority = 0;
    for (const auto& task : working_set) {
        if (!task.archived && !task.completed && task.priority >= 4) {
            ++handoff_high_priority;
        }
    }
    // Keep the old report path and the handoff path side by side until the mismatch is fully understood.
    if (old_report_high_priority != handoff_high_priority) {
        old_report_high_priority = handoff_high_priority;
    }
    output << "Open tasks: " << old_report_open_tasks << '\\n';
    output << "High priority: " << old_report_high_priority;"""
            if quality_variant
            else """    const auto working_set = current_working_set(tasks);
    output << "Open tasks: " << working_set.size() << '\\n';

    std::size_t high_priority = 0;
    for (const auto& task : working_set) {
        if (task.priority >= 4) {
            ++high_priority;
        }
    }
    output << "High priority: " << high_priority;"""
        )
        return before_text.replace(
            """    output << "Open tasks: " << tasks.size() << '\\n';

    std::size_t high_priority = 0;
    for (const auto& task : tasks) {
        if (task.priority >= 4) {
            ++high_priority;
        }
    }
    output << "High priority: " << high_priority;""",
            new_text,
            1,
        )
    return before_text


def _build_diff_records(task_id: str, quality_variant: str | None = None) -> list[dict[str, Any]]:
    mentioned_files = _extract_task_file_mentions(task_id)
    mentioned_priority = {path: index for index, path in enumerate(mentioned_files)}
    context = build_stage1_task_context(task_id)
    candidate_paths: list[str] = []
    seen: set[str] = set()
    for rel_path in mentioned_files + TASK_EXTRA_FILES.get(task_id, []):
        if rel_path in seen:
            continue
        if not (context.task_repo_dir / rel_path).exists():
            continue
        seen.add(rel_path)
        candidate_paths.append(rel_path)
    records: list[dict[str, Any]] = []
    for rel_path in candidate_paths:
        task_path = context.task_repo_dir / rel_path
        before_text = _read_text(task_path)
        if not before_text:
            continue
        after_text = _synthesize_after_text(task_id, rel_path, before_text, quality_variant)
        before_lines = before_text.splitlines()
        after_lines = after_text.splitlines()
        if before_lines == after_lines:
            continue
        added, deleted = _count_line_changes(before_lines, after_lines)
        block = _first_changed_block(rel_path, before_lines, after_lines)
        records.append(
            {
                'file_path': rel_path,
                'added': added,
                'deleted': deleted,
                'mentioned': rel_path in mentioned_priority,
                'mentioned_rank': mentioned_priority.get(rel_path, 10_000),
                'change_weight': added + deleted,
                'focus_block': block,
            }
        )
    records.sort(
        key=lambda item: (
            0 if item['mentioned'] else 1,
            item['mentioned_rank'],
            -(item['change_weight']),
            item['file_path'],
        )
    )
    return records


def _commit_message(task_id: str, diff_records: list[dict[str, Any]]) -> str:
    mentioned = [record['file_path'] for record in diff_records if record['mentioned']]
    selected = mentioned[:2] if mentioned else [record['file_path'] for record in diff_records[:2]]
    if selected:
        return f"Pending commit for {task_id}: update {', '.join(selected)}"
    return f"Pending commit for {task_id}"


def _code_packet(
    participant_id: str,
    session_id: str,
    task_id: str,
    quality_variant: str | None = None,
) -> dict[str, Any]:
    diff_records = _build_diff_records(task_id, quality_variant)
    focus_blocks = [record['focus_block'] for record in diff_records[:MAX_FOCUS_BLOCKS]]
    packet = {
        'commit_message': _commit_message(task_id, diff_records),
        'diff_stats': {
            'files': len(diff_records),
            'added': sum(record['added'] for record in diff_records),
            'deleted': sum(record['deleted'] for record in diff_records),
        },
        'focus_blocks': focus_blocks,
    }
    return packet


def _continuous_coding_min(capture_payload: dict[str, Any]) -> int:
    total = 0
    for window in capture_payload.get('raw_windows', []):
        device_context = window.get('device_context', {})
        if device_context.get('eligible_for_fatigue_model') is True:
            total += 5
    return total


def _scene_semantics(context_packet: dict[str, Any]) -> dict[str, Any]:
    work_clock = context_packet.get('work_clock')
    work_place = context_packet.get('work_place')
    sleep_min = context_packet.get('sleep_last_night_min')
    coding_min = context_packet.get('continuous_coding_min')
    sleep_hours = None
    if isinstance(sleep_min, (int, float)):
        sleep_hours = round(float(sleep_min) / 60.0, 1)
    work_clock_text = f"Current commit-time is {work_clock}" if work_clock else None
    work_place_text = f"Current work place is {work_place}" if work_place else None
    sleep_text = f"Last-night sleep was {sleep_hours} hours" if sleep_hours is not None else None
    continuous_coding_text = f"Continuous coding duration before commit is {coding_min} minutes" if coding_min else None
    parts = [part for part in (work_clock_text, work_place_text, sleep_text, continuous_coding_text) if part]
    scene_summary = '. '.join(parts) + ('.' if parts else '')
    return {
        'work_clock_text': work_clock_text,
        'work_place_text': work_place_text,
        'sleep_text': sleep_text,
        'continuous_coding_text': continuous_coding_text,
        'scene_summary': scene_summary or None,
    }


def _fatigue_summary_text(fatigue_score_seq: list[float]) -> str:
    return format_stage2_fatigue_summary(fatigue_score_seq)


def main() -> None:
    parser = argparse.ArgumentParser(description='Build Stage 2 rollup.json and llm_input.json from window_model.json.')
    parser.add_argument('--participant', help='Optional participant id such as P01')
    parser.add_argument('--session', help='Optional session id such as S01')
    args = parser.parse_args()

    ensure_dirs()
    processed = 0

    for row, _ in iter_schedule_sessions():
        participant_id = row['participant_id']
        session_id = row['session_id']
        task_id = row['task_id']
        if args.participant and participant_id != args.participant:
            continue
        if args.session and session_id != args.session:
            continue

        model_file = window_model_path(participant_id, session_id)
        feature_file = feature_path(participant_id, session_id)
        capture_file = capture_path(participant_id, session_id)
        if not (model_file.exists() and feature_file.exists() and capture_file.exists()):
            continue

        window_model_payload = read_json(model_file)
        feature_payload = read_json(feature_file)
        capture_payload = read_json(capture_file)

        rollup_payload = build_rollup_template(participant_id, session_id, task_id)
        raw_fatigue_score_seq = [
            float(item['fatigue_score'])
            for item in window_model_payload.get('window_predictions', [])
            if item.get('eligible_for_rollup') and item.get('fatigue_score') is not None
        ]
        fatigue_score_seq = prompt_fatigue_score_seq(raw_fatigue_score_seq)
        top_feature_contrib = _aggregate_feature_contrib(window_model_payload, feature_payload, capture_payload)
        rollup_payload['fatigue_packet']['fatigue_score_seq'] = fatigue_score_seq
        rollup_payload['fatigue_packet']['fatigue_summary'] = _fatigue_summary_text(fatigue_score_seq)
        rollup_payload['fatigue_packet']['top_feature_contrib'] = top_feature_contrib
        rollup_payload['fatigue_packet']['feature_evidence_summary'] = [
            item['evidence_sentence']
            for item in top_feature_contrib
            if item.get('evidence_sentence')
        ]
        rollup_payload['context_packet'] = _context_packet(capture_payload)
        quality_variant = QUALITY_DEBT_SESSIONS.get((participant_id, session_id))
        rollup_payload['code_packet'] = _code_packet(participant_id, session_id, task_id, quality_variant)
        write_json(rollup_path(participant_id, session_id), rollup_payload)

        llm_input_payload = build_llm_input_template(participant_id, session_id, task_id)
        llm_input_payload['task_definition'].append(_task_summary(task_id))
        llm_input_payload['evidence_packet'] = {
            'scene_summary': rollup_payload['context_packet'].get('scene_semantics', {}).get('scene_summary'),
            'fatigue_summary': rollup_payload['fatigue_packet'].get('fatigue_summary'),
            'feature_evidence': neutralize_feature_evidence_for_llm(rollup_payload['fatigue_packet'].get('feature_evidence_summary', [])),
            'code_packet': compact_code_packet_for_llm(rollup_payload['code_packet']),
        }
        write_json(llm_input_path(participant_id, session_id), llm_input_payload)
        processed += 1

    print(f"Built Stage 2 rollup.json and llm_input.json for {processed} session(s).")


if __name__ == '__main__':
    main()
