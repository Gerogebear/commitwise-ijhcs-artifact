from __future__ import annotations

from dataclasses import dataclass

import tkinter as tk
from tkinter import ttk


@dataclass(frozen=True)
class FatigueLabelResult:
    window_id: int
    label_score: float


def show_stage1_fatigue_popup(
    window_id: int,
    start_min: str,
    end_min: str,
    initial_score: float = 5.0,
    min_score: float = 1.0,
    max_score: float = 9.0,
) -> FatigueLabelResult | None:
    root = tk.Tk()
    root.title('Stage 1 Fatigue Label')
    root.geometry('420x230')
    root.resizable(False, False)
    root.attributes('-topmost', True)

    result: dict[str, FatigueLabelResult | None] = {'value': None}
    score_text_var = tk.StringVar()
    initial_value = max(min_score, min(max_score, initial_score))
    entry_var = tk.StringVar(value=f'{initial_value:g}')
    status_var = tk.StringVar(value='')

    def fatigue_band(score: float) -> str:
        if score <= 3.0:
            return 'awake'
        if score <= 6.0:
            return 'mild'
        return 'heavy'

    def refresh_label(value: float | None = None) -> None:
        if value is None:
            value = parse_entry()
        if value is None:
            score_text_var.set('')
            return
        score = value
        score_text_var.set(f'{score:g}  {fatigue_band(score)}')

    def show_validation_error() -> None:
        status_var.set('Enter a decimal value from 1.0 to 9.0.')

    def parse_entry() -> float | None:
        raw_value = entry_var.get().strip()
        if not raw_value:
            show_validation_error()
            return None
        try:
            value = float(raw_value)
        except ValueError:
            show_validation_error()
            return None
        if value < min_score or value > max_score:
            show_validation_error()
            return None
        return value

    def apply_entry(*_: object) -> None:
        value = parse_entry()
        if value is None:
            return
        refresh_label(value)
        status_var.set('')

    def submit() -> None:
        value = parse_entry()
        if value is None:
            return
        result['value'] = FatigueLabelResult(window_id=window_id, label_score=value)
        root.destroy()

    def cancel() -> None:
        result['value'] = None
        root.destroy()

    refresh_label()

    ttk.Label(root, text='Window Fatigue Label', font=('Microsoft YaHei UI', 14, 'bold')).pack(
        anchor='w', padx=18, pady=(18, 8)
    )
    ttk.Label(
        root,
        text=f'Window {window_id} ({start_min} - {end_min})',
        wraplength=370,
        justify='left',
    ).pack(anchor='w', padx=18)
    ttk.Label(
        root,
        text='Enter a fatigue score for the last 5-minute coding window. Scale: 1-3 awake, 4-6 mild, 7-9 heavy. Decimals allowed.',
        wraplength=370,
        justify='left',
    ).pack(anchor='w', padx=18, pady=(8, 14))

    input_frame = ttk.Frame(root)
    input_frame.pack(fill='x', padx=18, pady=(2, 0))
    ttk.Label(input_frame, text='label_score').pack(side='left')
    score_entry = ttk.Entry(input_frame, textvariable=entry_var, width=10)
    score_entry.pack(side='left', padx=(12, 8))
    ttk.Button(input_frame, text='Submit', command=submit).pack(side='left')
    score_entry.bind('<Return>', lambda _: submit())

    value_frame = ttk.Frame(root)
    value_frame.pack(fill='x', padx=18, pady=(12, 0))
    ttk.Label(value_frame, text='Current label').pack(side='left')
    ttk.Label(value_frame, textvariable=score_text_var, font=('Microsoft YaHei UI', 12, 'bold')).pack(side='left', padx=(10, 0))

    ttk.Label(root, textvariable=status_var).pack(anchor='w', padx=18, pady=(12, 0))

    button_bar = ttk.Frame(root)
    button_bar.pack(side='bottom', anchor='e', padx=18, pady=18)
    ttk.Button(button_bar, text='Cancel', command=cancel).pack(side='right', padx=(8, 0))

    entry_var.trace_add('write', lambda *_: refresh_label())
    score_entry.focus_set()
    score_entry.select_range(0, 'end')
    root.protocol('WM_DELETE_WINDOW', cancel)
    root.mainloop()
    return result['value']
