from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Mapping

import tkinter as tk
from tkinter import messagebox, ttk


PARTICIPANT_PATTERN = re.compile(r'^P\d{2}$')
SESSION_PATTERN = re.compile(r'^S\d{2}$')


@dataclass(frozen=True)
class ParticipantSessionSelection:
    participant_id: str
    session_id: str
    task_id: str
    split: str


@dataclass(frozen=True)
class Stage2SessionSelection:
    participant_id: str
    session_id: str
    task_id: str
    split: str
    sleep_last_night_min: int | None
    work_place: str | None
    work_clock: str | None


def _normalize_upper(text: str) -> str:
    return text.strip().upper()


def show_participant_session_form(
    schedule_map: Mapping[tuple[str, str], Mapping[str, str]],
    initial_participant_id: str | None = None,
    initial_session_id: str | None = None,
) -> ParticipantSessionSelection | None:
    root = tk.Tk()
    root.title('Stage 1 Collection Start')
    root.geometry('460x320')
    root.resizable(False, False)
    root.attributes('-topmost', True)

    result: dict[str, ParticipantSessionSelection | None] = {'value': None}

    participant_var = tk.StringVar(value=initial_participant_id or '')
    session_var = tk.StringVar(value=initial_session_id or '')
    task_var = tk.StringVar(value='Not matched')
    split_var = tk.StringVar(value='Not matched')
    status_var = tk.StringVar(value='Enter participant_id and session_id.')

    def refresh_status(*_: object) -> None:
        participant_id = _normalize_upper(participant_var.get())
        session_id = _normalize_upper(session_var.get())

        if participant_var.get() != participant_id:
            participant_var.set(participant_id)
            return
        if session_var.get() != session_id:
            session_var.set(session_id)
            return

        if not participant_id or not session_id:
            task_var.set('Not matched')
            split_var.set('Not matched')
            status_var.set('Enter participant_id and session_id.')
            return

        if not PARTICIPANT_PATTERN.match(participant_id):
            task_var.set('Not matched')
            split_var.set('Not matched')
            status_var.set('participant_id must look like P01.')
            return

        if not SESSION_PATTERN.match(session_id):
            task_var.set('Not matched')
            split_var.set('Not matched')
            status_var.set('session_id must look like S01.')
            return

        row = schedule_map.get((participant_id, session_id))
        if row is None:
            task_var.set('Not matched')
            split_var.set('Not matched')
            status_var.set('This participant/session pair is missing from stage1_schedule.csv.')
            return

        task_var.set(str(row['task_id']))
        split_var.set(str(row['split']))
        status_var.set('Selection is valid. You can continue to the baseline and formal task.')

    def submit() -> None:
        participant_id = _normalize_upper(participant_var.get())
        session_id = _normalize_upper(session_var.get())
        row = schedule_map.get((participant_id, session_id))

        if not PARTICIPANT_PATTERN.match(participant_id):
            messagebox.showerror('Input Error', 'participant_id must look like P01.', parent=root)
            return
        if not SESSION_PATTERN.match(session_id):
            messagebox.showerror('Input Error', 'session_id must look like S01.', parent=root)
            return
        if row is None:
            messagebox.showerror('Missing Schedule', 'This participant/session pair is not in stage1_schedule.csv.', parent=root)
            return

        result['value'] = ParticipantSessionSelection(
            participant_id=participant_id,
            session_id=session_id,
            task_id=str(row['task_id']),
            split=str(row['split']),
        )
        root.destroy()

    def cancel() -> None:
        result['value'] = None
        root.destroy()

    root.columnconfigure(1, weight=1)

    ttk.Label(root, text='Stage 1 Collection Start', font=('Microsoft YaHei UI', 14, 'bold')).grid(
        row=0, column=0, columnspan=2, padx=18, pady=(18, 8), sticky='w'
    )
    ttk.Label(
        root,
        text='Enter participant/session information. The program will match task_id automatically, then continue to baseline and formal task collection.',
        wraplength=420,
        justify='left',
    ).grid(row=1, column=0, columnspan=2, padx=18, pady=(0, 14), sticky='w')

    ttk.Label(root, text='participant_id').grid(row=2, column=0, padx=(18, 10), pady=6, sticky='w')
    participant_entry = ttk.Entry(root, textvariable=participant_var, width=22)
    participant_entry.grid(row=2, column=1, padx=(0, 18), pady=6, sticky='ew')

    ttk.Label(root, text='session_id').grid(row=3, column=0, padx=(18, 10), pady=6, sticky='w')
    session_entry = ttk.Entry(root, textvariable=session_var, width=22)
    session_entry.grid(row=3, column=1, padx=(0, 18), pady=6, sticky='ew')

    ttk.Separator(root).grid(row=4, column=0, columnspan=2, padx=18, pady=12, sticky='ew')

    ttk.Label(root, text='task_id').grid(row=5, column=0, padx=(18, 10), pady=4, sticky='w')
    ttk.Label(root, textvariable=task_var).grid(row=5, column=1, padx=(0, 18), pady=4, sticky='w')

    ttk.Label(root, text='split').grid(row=6, column=0, padx=(18, 10), pady=4, sticky='w')
    ttk.Label(root, textvariable=split_var).grid(row=6, column=1, padx=(0, 18), pady=4, sticky='w')

    ttk.Label(root, text='status').grid(row=7, column=0, padx=(18, 10), pady=(10, 4), sticky='nw')
    ttk.Label(root, textvariable=status_var, wraplength=300, justify='left').grid(
        row=7, column=1, padx=(0, 18), pady=(10, 4), sticky='w'
    )

    button_bar = ttk.Frame(root)
    button_bar.grid(row=8, column=0, columnspan=2, padx=18, pady=(20, 18), sticky='e')
    ttk.Button(button_bar, text='Cancel', command=cancel).pack(side='right', padx=(8, 0))
    ttk.Button(button_bar, text='Confirm and Start', command=submit).pack(side='right')

    participant_var.trace_add('write', refresh_status)
    session_var.trace_add('write', refresh_status)
    refresh_status()

    participant_entry.focus_set()
    root.protocol('WM_DELETE_WINDOW', cancel)
    root.mainloop()
    return result['value']


def show_stage2_session_form(
    schedule_map: Mapping[tuple[str, str], Mapping[str, str]],
    initial_participant_id: str | None = None,
    initial_session_id: str | None = None,
) -> Stage2SessionSelection | None:
    root = tk.Tk()
    root.title('Stage 2 Collection Start')
    root.geometry('520x460')
    root.resizable(False, False)
    root.attributes('-topmost', True)

    result: dict[str, Stage2SessionSelection | None] = {'value': None}

    participant_var = tk.StringVar(value=initial_participant_id or '')
    session_var = tk.StringVar(value=initial_session_id or '')
    sleep_var = tk.StringVar(value='')
    work_place_var = tk.StringVar(value='')
    work_clock_var = tk.StringVar(value='')
    task_var = tk.StringVar(value='Not matched')
    split_var = tk.StringVar(value='Not matched')
    status_var = tk.StringVar(value='Enter participant_id and session_id.')

    def refresh_status(*_: object) -> None:
        participant_id = _normalize_upper(participant_var.get())
        session_id = _normalize_upper(session_var.get())

        if participant_var.get() != participant_id:
            participant_var.set(participant_id)
            return
        if session_var.get() != session_id:
            session_var.set(session_id)
            return

        if not participant_id or not session_id:
            task_var.set('Not matched')
            split_var.set('Not matched')
            status_var.set('Enter participant_id and session_id.')
            return

        if not PARTICIPANT_PATTERN.match(participant_id):
            task_var.set('Not matched')
            split_var.set('Not matched')
            status_var.set('participant_id must look like P01.')
            return

        if not SESSION_PATTERN.match(session_id):
            task_var.set('Not matched')
            split_var.set('Not matched')
            status_var.set('session_id must look like S01.')
            return

        row = schedule_map.get((participant_id, session_id))
        if row is None:
            task_var.set('Not matched')
            split_var.set('Not matched')
            status_var.set('This participant/session pair is missing from stage2_schedule.csv.')
            return

        task_var.set(str(row['task_id']))
        split_var.set(str(row['split']))
        status_var.set('Selection is valid. You can continue to Stage 2 collection.')

    def submit() -> None:
        participant_id = _normalize_upper(participant_var.get())
        session_id = _normalize_upper(session_var.get())
        row = schedule_map.get((participant_id, session_id))

        if not PARTICIPANT_PATTERN.match(participant_id):
            messagebox.showerror('Input Error', 'participant_id must look like P01.', parent=root)
            return
        if not SESSION_PATTERN.match(session_id):
            messagebox.showerror('Input Error', 'session_id must look like S01.', parent=root)
            return
        if row is None:
            messagebox.showerror('Missing Schedule', 'This participant/session pair is not in stage2_schedule.csv.', parent=root)
            return

        sleep_value: int | None = None
        if sleep_var.get().strip():
            try:
                sleep_value = int(sleep_var.get().strip())
            except ValueError:
                messagebox.showerror('Input Error', 'sleep_last_night_min must be an integer number of minutes.', parent=root)
                return

        work_place = work_place_var.get().strip() or None
        work_clock = work_clock_var.get().strip() or None
        result['value'] = Stage2SessionSelection(
            participant_id=participant_id,
            session_id=session_id,
            task_id=str(row['task_id']),
            split=str(row['split']),
            sleep_last_night_min=sleep_value,
            work_place=work_place,
            work_clock=work_clock,
        )
        root.destroy()

    def cancel() -> None:
        result['value'] = None
        root.destroy()

    root.columnconfigure(1, weight=1)

    ttk.Label(root, text='Stage 2 Collection Start', font=('Microsoft YaHei UI', 14, 'bold')).grid(
        row=0, column=0, columnspan=2, padx=18, pady=(18, 8), sticky='w'
    )
    ttk.Label(
        root,
        text='Enter participant/session information and the session context used by Stage 2.',
        wraplength=460,
        justify='left',
    ).grid(row=1, column=0, columnspan=2, padx=18, pady=(0, 14), sticky='w')

    ttk.Label(root, text='participant_id').grid(row=2, column=0, padx=(18, 10), pady=6, sticky='w')
    participant_entry = ttk.Entry(root, textvariable=participant_var, width=22)
    participant_entry.grid(row=2, column=1, padx=(0, 18), pady=6, sticky='ew')

    ttk.Label(root, text='session_id').grid(row=3, column=0, padx=(18, 10), pady=6, sticky='w')
    session_entry = ttk.Entry(root, textvariable=session_var, width=22)
    session_entry.grid(row=3, column=1, padx=(0, 18), pady=6, sticky='ew')

    ttk.Label(root, text='sleep_last_night_min').grid(row=4, column=0, padx=(18, 10), pady=6, sticky='w')
    ttk.Entry(root, textvariable=sleep_var, width=22).grid(row=4, column=1, padx=(0, 18), pady=6, sticky='ew')

    ttk.Label(root, text='work_place').grid(row=5, column=0, padx=(18, 10), pady=6, sticky='w')
    ttk.Entry(root, textvariable=work_place_var, width=22).grid(row=5, column=1, padx=(0, 18), pady=6, sticky='ew')

    ttk.Label(root, text='work_clock').grid(row=6, column=0, padx=(18, 10), pady=6, sticky='w')
    ttk.Entry(root, textvariable=work_clock_var, width=22).grid(row=6, column=1, padx=(0, 18), pady=6, sticky='ew')

    ttk.Separator(root).grid(row=7, column=0, columnspan=2, padx=18, pady=12, sticky='ew')

    ttk.Label(root, text='task_id').grid(row=8, column=0, padx=(18, 10), pady=4, sticky='w')
    ttk.Label(root, textvariable=task_var).grid(row=8, column=1, padx=(0, 18), pady=4, sticky='w')

    ttk.Label(root, text='split').grid(row=9, column=0, padx=(18, 10), pady=4, sticky='w')
    ttk.Label(root, textvariable=split_var).grid(row=9, column=1, padx=(0, 18), pady=4, sticky='w')

    ttk.Label(root, text='status').grid(row=10, column=0, padx=(18, 10), pady=(10, 4), sticky='nw')
    ttk.Label(root, textvariable=status_var, wraplength=340, justify='left').grid(
        row=10, column=1, padx=(0, 18), pady=(10, 4), sticky='w'
    )

    button_bar = ttk.Frame(root)
    button_bar.grid(row=11, column=0, columnspan=2, padx=18, pady=(20, 18), sticky='e')
    ttk.Button(button_bar, text='Cancel', command=cancel).pack(side='right', padx=(8, 0))
    ttk.Button(button_bar, text='Confirm and Start', command=submit).pack(side='right')

    participant_var.trace_add('write', refresh_status)
    session_var.trace_add('write', refresh_status)
    refresh_status()

    participant_entry.focus_set()
    root.protocol('WM_DELETE_WINDOW', cancel)
    root.mainloop()
    return result['value']
