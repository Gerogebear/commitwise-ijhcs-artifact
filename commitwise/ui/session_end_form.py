from __future__ import annotations

from dataclasses import dataclass
import tkinter as tk
from tkinter import ttk


@dataclass(frozen=True)
class SessionEndRatings:
    fatigue_fit: int
    code_risk_fit: int
    action_fit: int
    evidence_fit: int
    reasoning_fit: int
    helpfulness: int


def _safe_dict(value: object) -> dict[str, object]:
    return value if isinstance(value, dict) else {}


def show_session_end_form(
    participant_id: str,
    session_id: str,
    stage2_ui_payload: dict[str, object] | None = None,
) -> SessionEndRatings | None:
    final_display = _safe_dict(_safe_dict(stage2_ui_payload).get("final_display"))

    root = tk.Tk()
    root.title("CommitWise Evaluation")
    root.geometry("760x640")
    root.minsize(720, 600)
    root.attributes("-topmost", True)

    result: dict[str, SessionEndRatings | None] = {"value": None}
    fatigue_fit_var = tk.IntVar(value=4)
    code_risk_fit_var = tk.IntVar(value=4)
    action_fit_var = tk.IntVar(value=4)
    evidence_fit_var = tk.IntVar(value=4)
    reasoning_fit_var = tk.IntVar(value=4)
    helpfulness_var = tk.IntVar(value=4)

    def add_scale(row: int, label: str, variable: tk.IntVar, hint: str) -> None:
        row_frame = ttk.Frame(root)
        row_frame.grid(row=row, column=0, padx=22, pady=8, sticky="ew")
        row_frame.columnconfigure(1, weight=1)
        ttk.Label(row_frame, text=label, width=18, font=("Segoe UI", 10, "bold")).grid(row=0, column=0, sticky="w")
        scale = ttk.Scale(
            row_frame,
            from_=1,
            to=7,
            orient="horizontal",
            command=lambda value, var=variable: var.set(int(round(float(value)))),
        )
        scale.set(variable.get())
        scale.grid(row=0, column=1, sticky="ew", padx=(0, 10))
        ttk.Label(row_frame, textvariable=variable, width=3).grid(row=0, column=2, sticky="w")
        ttk.Label(row_frame, text=hint, wraplength=690, foreground="#4A5568").grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(6, 0)
        )

    def submit() -> None:
        result["value"] = SessionEndRatings(
            fatigue_fit=int(fatigue_fit_var.get()),
            code_risk_fit=int(code_risk_fit_var.get()),
            action_fit=int(action_fit_var.get()),
            evidence_fit=int(evidence_fit_var.get()),
            reasoning_fit=int(reasoning_fit_var.get()),
            helpfulness=int(helpfulness_var.get()),
        )
        root.destroy()

    def cancel() -> None:
        result["value"] = None
        root.destroy()

    root.columnconfigure(0, weight=1)

    ttk.Label(root, text="CommitWise Evaluation", font=("Segoe UI", 16, "bold")).grid(
        row=0, column=0, padx=22, pady=(20, 8), sticky="w"
    )

    top_text = (
        f"Participant: {participant_id}    Session: {session_id}\n"
        "Rate the confirmed CommitWise result from 1 to 7."
    )
    if final_display:
        top_text += (
            f"\nFatigue: {final_display.get('fatigue_label')}    "
            f"Code risk: {final_display.get('code_risk')}    "
            f"Action: {final_display.get('action_label')}"
        )
    ttk.Label(root, text=top_text, justify="left").grid(row=1, column=0, padx=22, pady=(0, 14), sticky="w")

    start_row = 2
    add_scale(start_row, "fatigue_fit", fatigue_fit_var, "How well did the fatigue label fit your state at commit time?")
    add_scale(start_row + 1, "code_risk_fit", code_risk_fit_var, "How well did the code-risk label fit the readability, maintainability, and potential-risk situation?")
    add_scale(start_row + 2, "action_fit", action_fit_var, "How well did the action intensity fit this commit situation?")
    add_scale(start_row + 3, "evidence_fit", evidence_fit_var, "How well did the presented evidence support the result?")
    add_scale(start_row + 4, "reasoning_fit", reasoning_fit_var, "How well did the reasoning explain the result?")
    add_scale(start_row + 5, "helpfulness", helpfulness_var, "Overall, how helpful was CommitWise at this commit moment?")

    button_bar = ttk.Frame(root)
    button_bar.grid(row=start_row + 6, column=0, padx=22, pady=(16, 20), sticky="e")
    ttk.Button(button_bar, text="Cancel", command=cancel).pack(side="right")
    ttk.Button(button_bar, text="Save Session-End Ratings", command=submit).pack(side="right", padx=(0, 8))

    root.protocol("WM_DELETE_WINDOW", cancel)
    root.mainloop()
    return result["value"]
