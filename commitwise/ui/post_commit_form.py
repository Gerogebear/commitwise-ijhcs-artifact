from __future__ import annotations

from dataclasses import dataclass
import re
import tkinter as tk
from tkinter import ttk


FATIGUE_LABELS = ("awake", "mild", "heavy")
CODE_RISKS = ("low", "medium", "high")
ACTION_DISPLAY = {
    "PASSIVE_STATUS_TAG": "Passive tag",
    "FATIGUE_AWARENESS": "Fatigue awareness",
    "CODE_QUALITY_WARNING": "Code quality warning",
}

FONT_FAMILY = "Segoe UI"
MONO_FONT = "Consolas"

COLORS = {
    "bg": "#F4F6F8",
    "surface": "#FFFFFF",
    "surface_soft": "#F8FAFC",
    "border": "#D9E0E7",
    "text": "#1F2933",
    "muted": "#667085",
}

ACTION_THEMES = {
    "PASSIVE_STATUS_TAG": {
        "title": "Passive Status Tag",
        "subtitle": "CommitWise recorded the status without interrupting the developer.",
        "accent": "#2F855A",
        "accent_soft": "#E7F5EC",
    },
    "FATIGUE_AWARENESS": {
        "title": "Fatigue Awareness",
        "subtitle": "Fatigue is elevated while code-quality risk is low.",
        "accent": "#D97706",
        "accent_soft": "#FFF7E6",
    },
    "CODE_QUALITY_WARNING": {
        "title": "Code Quality Warning",
        "subtitle": "Visible readability, maintainability, or quality-debt risk was detected.",
        "accent": "#DC2626",
        "accent_soft": "#FEF2F2",
    },
}


@dataclass(frozen=True)
class PostCommitFormResult:
    final_fatigue_label: str
    final_code_risk: str
    final_action: str
    manual_edit: bool
    rejected_fields: list[str]


def action_from_labels(fatigue_label: str, code_risk: str) -> str:
    if code_risk in {"medium", "high"}:
        return "CODE_QUALITY_WARNING"
    if fatigue_label == "heavy":
        return "FATIGUE_AWARENESS"
    return "PASSIVE_STATUS_TAG"


def _action_display(action_label: str) -> str:
    return ACTION_DISPLAY.get(action_label, action_label.replace("_", " ").title())


def _safe_dict(value: object) -> dict[str, object]:
    return value if isinstance(value, dict) else {}


def _safe_list(value: object) -> list[object]:
    return value if isinstance(value, list) else []


def _final_display(payload: dict[str, object] | None) -> dict[str, object]:
    return _safe_dict(_safe_dict(payload).get("final_display"))


def _summary(payload: dict[str, object] | None) -> dict[str, object]:
    return _safe_dict(_final_display(payload).get("summary"))


def _fatigue_score_sequence(payload: dict[str, object] | None) -> list[float]:
    fatigue = _safe_dict(_summary(payload).get("fatigue"))
    values = _safe_list(fatigue.get("fatigue_score_seq"))
    result: list[float] = []
    for value in values:
        if isinstance(value, (int, float)):
            result.append(float(value))
    return result


def _feature_evidence(payload: dict[str, object] | None) -> list[str]:
    fatigue = _safe_dict(_summary(payload).get("fatigue"))
    return [str(item) for item in _safe_list(fatigue.get("feature_evidence")) if isinstance(item, str) and item.strip()]


def _score_band(score: float) -> str:
    if score <= 3.0:
        return "awake"
    if score <= 6.0:
        return "mild"
    return "heavy"


def _score_trend(sequence: list[float]) -> tuple[str, str]:
    if len(sequence) < 2:
        return "stable", ""
    delta = sequence[-1] - sequence[0]
    if delta >= 0.5:
        return "rising", f"+{delta:.1f}"
    if delta <= -0.5:
        return "falling", f"{delta:.1f}"
    return "stable", f"{delta:+.1f}"


def _short_evidence(text: str) -> str:
    shortened = text.strip()
    replacements = (
        ("Longer/slower value for ", ""),
        ("Higher value for ", ""),
        ("Lower-than-baseline value for ", ""),
        (", suggesting more hesitation or correction pressure.", ""),
        (", which should not be read as elevated correction pressure by itself.", ""),
    )
    for old, new in replacements:
        shortened = shortened.replace(old, new)
    return shortened[:150].rstrip() + ("..." if len(shortened) > 150 else "")


def _signal_chip(text: str) -> tuple[str, str, str]:
    lowered = text.lower()
    delta_match = re.search(r"([+-]\d+(?:\.\d+)?)%", text)
    delta = delta_match.group(1) + "%" if delta_match else "changed"
    if "inter-key delay" in lowered:
        return "Typing pace", delta, "slower"
    if "pre-backspace slowing" in lowered:
        return "Before correction", delta, "slower"
    if "backspace ratio" in lowered:
        return "Corrections", delta, "higher"
    if "backspace burst" in lowered:
        return "Correction bursts", delta, "higher"
    if "key hold time" in lowered:
        return "Key hold", delta, "longer"
    if "heart-rate variability" in lowered or "heart rate variability" in lowered:
        return "HR variability", delta, "shifted"
    if "mean heart rate" in lowered or "heart rate" in lowered:
        return "Heart rate", delta, "shifted"
    if "pulse interval variability" in lowered:
        return "Pulse variability", delta, "shifted"
    if "mean pulse interval" in lowered or "pulse interval" in lowered:
        return "Pulse rhythm", delta, "shifted"
    title = _short_evidence(text).split("(", 1)[0].strip()
    return (title[:22] or "Rollup signal"), delta, "vs baseline"


def _top_feature_signal_chips(payload: dict[str, object] | None) -> list[tuple[str, str, str]]:
    summary = _summary(payload)
    fatigue = _safe_dict(summary.get("fatigue"))
    top_items = _safe_list(fatigue.get("top_feature_contrib"))
    chips: list[tuple[str, str, str]] = []
    for item_value in top_items:
        item = _safe_dict(item_value)
        feature = item.get("feature")
        meaning = item.get("meaning") or feature
        delta = item.get("delta_pct")
        share = item.get("share_pct")
        if not meaning:
            continue
        value = str(delta) if delta not in (None, "") else (f"{share}%" if share not in (None, "") else "changed")
        chips.append((str(meaning)[:22], value, str(feature or "feature")))
    if chips:
        return chips[:4]
    return [_signal_chip(item) for item in _feature_evidence(payload)[:4]]


def _scene_items(payload: dict[str, object] | None) -> list[tuple[str, str]]:
    scene = _safe_dict(_summary(payload).get("scene"))
    summary = str(scene.get("scene_summary") or "")
    items: list[tuple[str, str]] = []

    work_clock = scene.get("work_clock")
    if not work_clock and summary:
        match = re.search(r"commit-time is ([^.]+)", summary, re.IGNORECASE)
        work_clock = match.group(1).strip() if match else None
    if work_clock:
        items.append(("Time", str(work_clock)))

    work_place = scene.get("work_place")
    if not work_place and summary:
        match = re.search(r"work place is ([^.]+)", summary, re.IGNORECASE)
        work_place = match.group(1).strip() if match else None
    if work_place:
        items.append(("Place", str(work_place)))

    sleep_min = scene.get("sleep_last_night_min")
    sleep_text = None
    if isinstance(sleep_min, (int, float)):
        sleep_text = f"{float(sleep_min) / 60.0:.1f} h"
    elif summary:
        match = re.search(r"sleep was ([^.]+)", summary, re.IGNORECASE)
        sleep_text = match.group(1).strip() if match else None
    if sleep_text:
        items.append(("Sleep", sleep_text))

    coding_min = scene.get("continuous_coding_min")
    coding_text = None
    if isinstance(coding_min, (int, float)):
        coding_text = f"{int(coding_min)} min"
    elif summary:
        match = re.search(r"coding duration before commit is ([^.]+)", summary, re.IGNORECASE)
        coding_text = match.group(1).strip() if match else None
    if coding_text:
        items.append(("Coding", coding_text))

    return items[:4]


def _fatigue_evidence_text(payload: dict[str, object] | None) -> str:
    scene = _safe_dict(_summary(payload).get("scene"))
    sequence = _fatigue_score_sequence(payload)
    trend_label, trend_delta = _score_trend(sequence)
    score_line = "No score sequence available."
    if sequence:
        score_line = (
            " -> ".join(f"{score:.1f}" for score in sequence)
            + f" | final {sequence[-1]:.1f} ({_score_band(sequence[-1])}) | {trend_label}"
        )
        if trend_delta:
            score_line += f" {trend_delta}"

    lines = [
        "Scene",
        str(scene.get("scene_summary") or "No scene summary available."),
        "",
        "Scores",
        score_line,
        "",
        "Feature evidence",
    ]
    evidence_items = _feature_evidence(payload)
    if evidence_items:
        lines.extend(f"- {_short_evidence(item)}" for item in evidence_items)
    else:
        lines.append("No feature evidence available.")
    return "\n".join(lines)


def _code_detail_text(payload: dict[str, object] | None) -> str:
    code = _safe_dict(_summary(payload).get("code"))
    blocks = _safe_list(code.get("focus_blocks"))
    lines = [
        f"Commit message: {code.get('commit_message') or 'n/a'}",
        "",
    ]
    if not blocks:
        lines.append("No code focus block is available.")
        return "\n".join(lines)

    for index, block_value in enumerate(blocks[:3], start=1):
        block = _safe_dict(block_value)
        lines.append(f"{index}. {block.get('file_path') or 'unknown file'}")
        lines.append(f"Block: {block.get('block_name') or 'unnamed block'}")
        changed_code = block.get("changed_code") or block.get("after_code")
        if isinstance(changed_code, str) and changed_code.strip():
            snippet = changed_code.strip()
            if len(snippet) > 900:
                snippet = snippet[:900].rstrip() + "\n..."
            lines.append("Changed code:")
            lines.append(snippet)
        lines.append("")
    return "\n".join(lines).rstrip()


def _code_risk_chips(payload: dict[str, object] | None, code_risk: str) -> list[tuple[str, str]]:
    code = _safe_dict(_summary(payload).get("code"))
    diff_stats = _safe_dict(code.get("diff_stats"))
    chips = [("Risk", code_risk)]
    files = diff_stats.get("files")
    added = diff_stats.get("added")
    deleted = diff_stats.get("deleted")
    if files is not None:
        chips.append(("Files", str(files)))
    if added is not None:
        chips.append(("Added", f"+{added}"))
    if deleted is not None:
        chips.append(("Deleted", f"-{deleted}"))
    return chips[:4]


def _configure_style(root: tk.Tk, accent: str) -> None:
    root.configure(bg=COLORS["bg"])
    root.option_add("*Font", (FONT_FAMILY, 10))
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    style.configure("TFrame", background=COLORS["bg"])
    style.configure("Surface.TFrame", background=COLORS["surface"])
    style.configure("TLabel", background=COLORS["bg"], foreground=COLORS["text"], font=(FONT_FAMILY, 10))
    style.configure("Surface.TLabel", background=COLORS["surface"], foreground=COLORS["text"], font=(FONT_FAMILY, 10))
    style.configure("Muted.Surface.TLabel", background=COLORS["surface"], foreground=COLORS["muted"], font=(FONT_FAMILY, 9))
    style.configure("Title.Surface.TLabel", background=COLORS["surface"], foreground=COLORS["text"], font=(FONT_FAMILY, 12, "bold"))
    style.configure("Accent.Surface.TLabel", background=COLORS["surface"], foreground=accent, font=(FONT_FAMILY, 13, "bold"))
    style.configure("TButton", font=(FONT_FAMILY, 10), padding=(12, 6))
    style.configure("Primary.TButton", font=(FONT_FAMILY, 10, "bold"), padding=(14, 7))
    style.configure("TCheckbutton", background=COLORS["surface"], foreground=COLORS["text"], font=(FONT_FAMILY, 10))
    style.configure("TCombobox", arrowsize=14, padding=(6, 3))


def _card(parent: tk.Widget, row: int, column: int = 0, **grid: object) -> tk.Frame:
    frame = tk.Frame(
        parent,
        bg=COLORS["surface"],
        highlightbackground=COLORS["border"],
        highlightthickness=1,
        bd=0,
        padx=16,
        pady=14,
    )
    frame.grid(row=row, column=column, **grid)
    return frame


def _subcard(parent: tk.Widget, row: int, title: str, **grid: object) -> tk.Frame:
    frame = tk.Frame(
        parent,
        bg=COLORS["surface"],
        highlightbackground=COLORS["border"],
        highlightthickness=1,
        bd=0,
        padx=12,
        pady=10,
    )
    frame.grid(row=row, column=0, **grid)
    frame.columnconfigure(0, weight=1)
    tk.Label(frame, text=title, bg=COLORS["surface"], fg=COLORS["muted"], font=(FONT_FAMILY, 9, "bold")).grid(row=0, column=0, sticky="w")
    return frame


def _section_heading(parent: tk.Widget, text: str, row: int, columnspan: int = 1) -> None:
    ttk.Label(parent, text=text, style="Title.Surface.TLabel").grid(
        row=row,
        column=0,
        columnspan=columnspan,
        sticky="w",
    )


def _decision_item(
    parent: tk.Widget,
    column: int,
    label: str,
    value: str | None = None,
    textvariable: tk.StringVar | None = None,
    accent: str | None = None,
) -> None:
    item = tk.Frame(parent, bg=COLORS["surface_soft"], padx=10, pady=8)
    item.grid(row=0, column=column, sticky="w", padx=(0 if column == 0 else 8, 0))
    tk.Label(item, text=label.upper(), bg=COLORS["surface_soft"], fg=COLORS["muted"], font=(FONT_FAMILY, 8, "bold")).grid(row=0, column=0, sticky="w")
    tk.Label(
        item,
        text=value,
        textvariable=textvariable,
        bg=COLORS["surface_soft"],
        fg=accent or COLORS["text"],
        font=(FONT_FAMILY, 12, "bold"),
    ).grid(row=1, column=0, sticky="w", pady=(3, 0))


def _text_box(parent: tk.Widget, text: str, height: int, monospace: bool = False) -> tk.Text:
    container = tk.Frame(parent, bg=COLORS["surface"], highlightbackground=COLORS["border"], highlightthickness=1)
    container.grid(row=0, column=0, sticky="nsew")
    container.columnconfigure(0, weight=1)
    container.rowconfigure(0, weight=1)
    widget = tk.Text(
        container,
        height=height,
        wrap="word",
        bd=0,
        padx=10,
        pady=8,
        bg=COLORS["surface_soft"],
        fg=COLORS["text"],
        insertbackground=COLORS["text"],
        font=(MONO_FONT if monospace else FONT_FAMILY, 9 if monospace else 10),
    )
    scrollbar = ttk.Scrollbar(container, orient="vertical", command=widget.yview)
    widget.configure(yscrollcommand=scrollbar.set)
    widget.grid(row=0, column=0, sticky="nsew")
    scrollbar.grid(row=0, column=1, sticky="ns")
    widget.insert("1.0", text)
    widget.configure(state="disabled")
    return widget


def _metric(parent: tk.Widget, column: int, title: str, value: str, accent: str | None = None) -> None:
    frame = tk.Frame(parent, bg=COLORS["surface_soft"], padx=10, pady=8)
    frame.grid(row=0, column=column, sticky="w", padx=(0 if column == 0 else 6, 0))
    tk.Label(frame, text=title.upper(), bg=COLORS["surface_soft"], fg=COLORS["muted"], font=(FONT_FAMILY, 8, "bold")).grid(row=0, column=0, sticky="w")
    tk.Label(frame, text=value, bg=COLORS["surface_soft"], fg=accent or COLORS["text"], font=(FONT_FAMILY, 12, "bold")).grid(row=1, column=0, sticky="w", pady=(3, 0))


def _scene_chip_grid(parent: tk.Widget, payload: dict[str, object] | None, accent_soft: str) -> None:
    items = _scene_items(payload)
    if not items:
        tk.Label(parent, text="No scene context available.", bg=COLORS["surface"], fg=COLORS["muted"], font=(FONT_FAMILY, 9)).grid(row=1, column=0, sticky="w", pady=(8, 0))
        return
    grid = tk.Frame(parent, bg=COLORS["surface"])
    grid.grid(row=1, column=0, sticky="ew", pady=(8, 0))
    for index, (label, value) in enumerate(items):
        row = 0
        column = index
        chip = tk.Frame(grid, bg=accent_soft, highlightbackground=COLORS["border"], highlightthickness=1, padx=9, pady=6)
        chip.grid(row=row, column=column, sticky="w", padx=(0 if column == 0 else 6, 0))
        tk.Label(chip, text=label.upper(), bg=accent_soft, fg=COLORS["muted"], font=(FONT_FAMILY, 7, "bold")).pack(anchor="w")
        tk.Label(chip, text=value, bg=accent_soft, fg=COLORS["text"], font=(FONT_FAMILY, 10, "bold")).pack(anchor="w")


def _score_strip(parent: tk.Widget, payload: dict[str, object] | None, accent: str, accent_soft: str) -> None:
    sequence = _fatigue_score_sequence(payload)
    strip = tk.Frame(parent, bg=COLORS["surface"])
    strip.grid(row=2, column=0, sticky="ew", pady=(10, 0))
    if not sequence:
        tk.Label(strip, text="No rollup score sequence available.", bg=COLORS["surface"], fg=COLORS["muted"], font=(FONT_FAMILY, 10)).grid(row=0, column=0, sticky="w")
        return
    chips = tk.Frame(strip, bg=COLORS["surface"])
    chips.grid(row=0, column=0, sticky="w")
    for index, score in enumerate(sequence):
        tk.Label(
            chips,
            text=f"{score:.1f}",
            bg=accent_soft if index == len(sequence) - 1 else COLORS["surface_soft"],
            fg=accent if index == len(sequence) - 1 else COLORS["text"],
            font=(FONT_FAMILY, 8, "bold"),
            padx=9,
            pady=4,
        ).grid(row=0, column=index, padx=(0, 4))


def _rollup_fatigue_panel(parent: tk.Widget, payload: dict[str, object] | None, accent: str, accent_soft: str) -> None:
    parent.columnconfigure(0, weight=1)
    _section_heading(parent, "Fatigue Evidence", 0)

    scene_frame = _subcard(parent, 1, "SCENE", sticky="w", pady=(10, 0))
    scene_frame.columnconfigure(0, weight=1)
    _scene_chip_grid(scene_frame, payload, accent_soft)

    sequence = _fatigue_score_sequence(payload)
    score_frame = _subcard(parent, 2, "FATIGUE SCORE", sticky="ew", pady=(10, 0))
    score_frame.columnconfigure(0, weight=1)
    metrics = tk.Frame(score_frame, bg=COLORS["surface"])

    if sequence:
        final_score = sequence[-1]
        trend_label, trend_delta = _score_trend(sequence)
        _metric(metrics, 0, "Final score", f"{final_score:.1f}", accent)
        _metric(metrics, 1, "Band", _score_band(final_score), accent)
        _metric(metrics, 2, "Trend", f"{trend_label} {trend_delta}".strip())
    else:
        _metric(metrics, 0, "Final score", "n/a", accent)
        _metric(metrics, 1, "Band", "n/a", accent)
        _metric(metrics, 2, "Trend", "n/a")

    metrics.grid(row=1, column=0, sticky="w", pady=(8, 0))
    _score_strip(score_frame, payload, accent, accent_soft)

    evidence_items = _top_feature_signal_chips(payload)
    evidence_frame = _subcard(parent, 3, "FEATURES", sticky="ew", pady=(10, 0))
    evidence_frame.columnconfigure(0, weight=1)
    if evidence_items:
        chips = tk.Frame(evidence_frame, bg=COLORS["surface"])
        chips.grid(row=1, column=0, sticky="w", pady=(8, 0))
        for column, (title, value, caption) in enumerate(evidence_items[:4]):
            signal = tk.Frame(chips, bg=accent_soft, highlightbackground=COLORS["border"], highlightthickness=1, padx=9, pady=7)
            signal.grid(row=0, column=column, sticky="w", padx=(0 if column == 0 else 6, 0))
            tk.Label(signal, text=title.upper(), bg=accent_soft, fg=COLORS["muted"], font=(FONT_FAMILY, 7, "bold")).grid(row=0, column=0, sticky="w")
            tk.Label(signal, text=value, bg=accent_soft, fg=accent, font=(FONT_FAMILY, 13, "bold")).grid(row=1, column=0, sticky="w", pady=(3, 0))
            tk.Label(signal, text=caption, bg=accent_soft, fg=COLORS["text"], font=(FONT_FAMILY, 8)).grid(row=2, column=0, sticky="w", pady=(1, 0))
    else:
        tk.Label(evidence_frame, text="No feature evidence available.", bg=COLORS["surface"], fg=COLORS["muted"], font=(FONT_FAMILY, 10)).grid(row=1, column=0, sticky="w", pady=(5, 0))


def _chip_row(parent: tk.Widget, row: int, chips: list[tuple[str, str]], accent: str, accent_soft: str) -> None:
    container = tk.Frame(parent, bg=COLORS["surface"])
    container.grid(row=row, column=0, sticky="w", pady=(8, 0))
    for column, (label, value) in enumerate(chips):
        chip = tk.Frame(container, bg=accent_soft, highlightbackground=COLORS["border"], highlightthickness=1, padx=9, pady=7)
        chip.grid(row=0, column=column, sticky="w", padx=(0 if column == 0 else 6, 0))
        tk.Label(chip, text=label.upper(), bg=accent_soft, fg=COLORS["muted"], font=(FONT_FAMILY, 7, "bold")).pack(anchor="w")
        tk.Label(chip, text=value, bg=accent_soft, fg=accent, font=(FONT_FAMILY, 11, "bold")).pack(anchor="w")


def _code_quality_panel(
    parent: tk.Widget,
    payload: dict[str, object] | None,
    code_risk: str,
    suggestion: str,
    accent: str,
    accent_soft: str,
) -> None:
    parent.columnconfigure(0, weight=1)
    _section_heading(parent, "Code Quality Evidence", 0)

    risk_frame = _subcard(parent, 1, "CODE RISK", sticky="w", pady=(10, 0))
    _chip_row(risk_frame, 1, _code_risk_chips(payload, code_risk), accent, accent_soft)

    suggestion_frame = _subcard(parent, 2, "SUGGESTION", sticky="ew", pady=(10, 0))
    suggestion_frame.columnconfigure(0, weight=1)
    tk.Label(
        suggestion_frame,
        text=suggestion,
        bg=COLORS["surface"],
        fg=accent,
        font=(FONT_FAMILY, 10, "bold"),
        justify="left",
        wraplength=520,
    ).grid(row=1, column=0, sticky="w", pady=(8, 0))

    code_frame = _subcard(parent, 3, "CHANGED CODE", sticky="nsew", pady=(10, 0))
    code_frame.columnconfigure(0, weight=1)
    code_frame.rowconfigure(1, weight=1)
    holder = ttk.Frame(code_frame, style="Surface.TFrame")
    holder.grid(row=1, column=0, sticky="nsew", pady=(8, 0))
    holder.columnconfigure(0, weight=1)
    holder.rowconfigure(0, weight=1)
    _text_box(holder, _code_detail_text(payload), height=9, monospace=True)


def show_post_commit_form(
    participant_id: str,
    session_id: str,
    task_id: str,
    stage2_ui_payload: dict[str, object] | None,
    confirm_text: str = "Confirm and Commit",
    cancel_text: str = "Cancel Commit",
) -> PostCommitFormResult | None:
    final_display = _final_display(stage2_ui_payload)
    fatigue_label = str(final_display.get("fatigue_label") or "awake")
    code_risk = str(final_display.get("code_risk") or "low")
    action_label = str(final_display.get("action_label") or action_from_labels(fatigue_label, code_risk))
    cot = str(final_display.get("cot") or "")
    suggestion = str(final_display.get("code_quality_suggestion") or "No code-quality warning.")
    theme = ACTION_THEMES.get(action_label, ACTION_THEMES["PASSIVE_STATUS_TAG"])

    root = tk.Tk()
    root.title("CommitWise Post-Commit Support")
    root.geometry("620x760")
    root.minsize(580, 700)
    root.resizable(True, True)
    root.attributes("-topmost", True)
    _configure_style(root, theme["accent"])

    result: dict[str, PostCommitFormResult | None] = {"value": None}
    fatigue_var = tk.StringVar(value=fatigue_label)
    risk_var = tk.StringVar(value=code_risk)
    action_var = tk.StringVar(value=action_from_labels(fatigue_var.get(), risk_var.get()))
    action_display_var = tk.StringVar(value=_action_display(action_var.get()))
    reject_fatigue_var = tk.BooleanVar(value=False)
    reject_risk_var = tk.BooleanVar(value=False)

    def refresh_action(*_: object) -> None:
        next_action = action_from_labels(fatigue_var.get(), risk_var.get())
        action_var.set(next_action)
        action_display_var.set(_action_display(next_action))

    fatigue_var.trace_add("write", refresh_action)
    risk_var.trace_add("write", refresh_action)

    root.columnconfigure(0, weight=1)
    root.rowconfigure(1, weight=1)

    header = tk.Frame(root, bg=theme["accent"], padx=24, pady=18)
    header.grid(row=0, column=0, sticky="ew")
    header.columnconfigure(0, weight=1)
    tk.Label(header, text=theme["title"], bg=theme["accent"], fg="white", font=(FONT_FAMILY, 18, "bold")).grid(row=0, column=0, sticky="w")
    tk.Label(header, text=theme["subtitle"], bg=theme["accent"], fg="#F8FAFC", font=(FONT_FAMILY, 10)).grid(row=1, column=0, sticky="w", pady=(4, 0))
    tk.Label(header, text=f"{participant_id} / {session_id} / {task_id}", bg=theme["accent"], fg="#F8FAFC", font=(FONT_FAMILY, 10, "bold")).grid(row=0, column=1, rowspan=2, sticky="e", padx=(20, 0))

    body = ttk.Frame(root, padding=(14, 14, 14, 10))
    body.grid(row=1, column=0, sticky="nsew")
    body.columnconfigure(0, weight=1)
    body.rowconfigure(1, weight=1)

    decision = _card(body, 0, sticky="ew")
    _decision_item(decision, 0, "Fatigue", fatigue_label)
    _decision_item(decision, 1, "Code risk", code_risk)
    _decision_item(decision, 2, "Action", textvariable=action_display_var, accent=theme["accent"])

    details = _card(body, 1, sticky="nsew", pady=(12, 0))
    details.columnconfigure(0, weight=1)
    details.rowconfigure(2, weight=1)

    if action_label == "CODE_QUALITY_WARNING":
        _code_quality_panel(
            details,
            stage2_ui_payload,
            code_risk,
            suggestion,
            theme["accent"],
            theme["accent_soft"],
        )
    elif action_label == "FATIGUE_AWARENESS":
        _rollup_fatigue_panel(details, stage2_ui_payload, theme["accent"], theme["accent_soft"])
    else:
        _section_heading(details, "Status Summary", 0)
        ttk.Label(details, text="The current commit only needs a passive status tag. You can still inspect fatigue evidence or correct labels before saving this record.", style="Surface.TLabel", wraplength=780, justify="left").grid(row=1, column=0, sticky="ew", pady=(8, 0))

    reasoning_frame = _card(body, 2, sticky="ew", pady=(12, 0))
    reasoning_frame.grid_remove()
    reasoning_frame.columnconfigure(0, weight=1)
    reasoning_frame.rowconfigure(1, weight=1)
    _section_heading(reasoning_frame, "Decision Reasoning", 0)
    reasoning_holder = ttk.Frame(reasoning_frame, style="Surface.TFrame")
    reasoning_holder.grid(row=1, column=0, sticky="nsew", pady=(8, 0))
    reasoning_holder.columnconfigure(0, weight=1)
    reasoning_holder.rowconfigure(0, weight=1)
    _text_box(reasoning_holder, cot or "No COT is available.", height=8)

    evidence_frame = _card(body, 3, sticky="nsew", pady=(12, 0))
    evidence_frame.grid_remove()
    evidence_frame.columnconfigure(0, weight=1)
    evidence_frame.rowconfigure(1, weight=1)
    _section_heading(evidence_frame, "Need More Evidence", 0)
    evidence_holder = ttk.Frame(evidence_frame, style="Surface.TFrame")
    evidence_holder.grid(row=1, column=0, sticky="nsew", pady=(8, 0))
    evidence_holder.columnconfigure(0, weight=1)
    evidence_holder.rowconfigure(0, weight=1)
    _text_box(evidence_holder, _fatigue_evidence_text(stage2_ui_payload), height=8)

    edit_frame = _card(body, 4, sticky="ew", pady=(12, 0))
    edit_frame.grid_remove()
    for column in range(6):
        edit_frame.columnconfigure(column, weight=1 if column in {1, 3, 5} else 0)
    _section_heading(edit_frame, "Reject / Edit Labels", 0, columnspan=6)
    ttk.Checkbutton(edit_frame, text="Reject fatigue", variable=reject_fatigue_var).grid(row=1, column=0, sticky="w", pady=(10, 0))
    ttk.Combobox(edit_frame, textvariable=fatigue_var, values=FATIGUE_LABELS, width=14, state="readonly").grid(row=1, column=1, sticky="w", padx=(8, 22), pady=(10, 0))
    ttk.Checkbutton(edit_frame, text="Reject code risk", variable=reject_risk_var).grid(row=1, column=2, sticky="w", pady=(10, 0))
    ttk.Combobox(edit_frame, textvariable=risk_var, values=CODE_RISKS, width=14, state="readonly").grid(row=1, column=3, sticky="w", padx=(8, 22), pady=(10, 0))
    ttk.Label(edit_frame, text="Recomputed action", style="Muted.Surface.TLabel").grid(row=1, column=4, sticky="e", pady=(10, 0))
    ttk.Label(edit_frame, textvariable=action_var, style="Accent.Surface.TLabel").grid(row=1, column=5, sticky="w", padx=(8, 0), pady=(10, 0))

    buttons = tk.Frame(root, bg=COLORS["bg"], padx=20, pady=0)
    buttons.grid(row=2, column=0, sticky="ew", pady=(0, 18))
    buttons.columnconfigure(3, weight=1)

    evidence_button = ttk.Button(buttons, text="Need more evidence")
    reasoning_button = ttk.Button(buttons, text="Reasoning")
    edit_button = ttk.Button(buttons, text="Reject / Edit")
    button_column = 0
    if action_label != "FATIGUE_AWARENESS":
        evidence_button.grid(row=0, column=button_column, sticky="w")
        button_column += 1
    reasoning_button.grid(row=0, column=button_column, sticky="w", padx=(8 if button_column else 0, 0))
    button_column += 1
    edit_button.grid(row=0, column=button_column, sticky="w", padx=(8, 0))

    def toggle_evidence() -> None:
        if evidence_frame.winfo_ismapped():
            evidence_frame.grid_remove()
            evidence_button.configure(text="Need more evidence")
        else:
            evidence_frame.grid()
            evidence_button.configure(text="Hide evidence")

    def toggle_edit() -> None:
        if edit_frame.winfo_ismapped():
            edit_frame.grid_remove()
            edit_button.configure(text="Reject / Edit")
        else:
            edit_frame.grid()
            edit_button.configure(text="Hide editor")

    def toggle_reasoning() -> None:
        if reasoning_frame.winfo_ismapped():
            reasoning_frame.grid_remove()
            reasoning_button.configure(text="Reasoning")
        else:
            reasoning_frame.grid()
            reasoning_button.configure(text="Hide reasoning")

    evidence_button.configure(command=toggle_evidence)
    reasoning_button.configure(command=toggle_reasoning)
    edit_button.configure(command=toggle_edit)

    def submit() -> None:
        rejected_fields: list[str] = []
        if reject_fatigue_var.get() or fatigue_var.get() != fatigue_label:
            rejected_fields.append("fatigue_label")
        if reject_risk_var.get() or risk_var.get() != code_risk:
            rejected_fields.append("code_risk")
        final_action = action_from_labels(fatigue_var.get(), risk_var.get())
        result["value"] = PostCommitFormResult(
            final_fatigue_label=fatigue_var.get(),
            final_code_risk=risk_var.get(),
            final_action=final_action,
            manual_edit=bool(rejected_fields),
            rejected_fields=rejected_fields,
        )
        root.destroy()

    def cancel() -> None:
        result["value"] = None
        root.destroy()

    if cancel_text.strip().casefold() != confirm_text.strip().casefold():
        ttk.Button(buttons, text=cancel_text, command=cancel).grid(row=0, column=4, sticky="e", padx=(0, 8))
    ttk.Button(buttons, text=confirm_text, command=submit, style="Primary.TButton").grid(row=0, column=5, sticky="e")

    root.protocol("WM_DELETE_WINDOW", cancel)
    root.mainloop()
    return result["value"]
