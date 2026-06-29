from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, scrolledtext, ttk


def show_info_message(title: str, message: str) -> None:
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    messagebox.showinfo(title, message, parent=root)
    root.destroy()


def show_text_prompt(
    title: str,
    heading: str,
    body: str,
    confirm_text: str = "Confirm",
    cancel_text: str = "Cancel",
    width: str = "760x560",
) -> bool:
    root = tk.Tk()
    root.title(title)
    root.geometry(width)
    root.minsize(620, 420)
    root.attributes("-topmost", True)

    accepted = {"value": False}

    def submit() -> None:
        accepted["value"] = True
        root.destroy()

    def cancel() -> None:
        accepted["value"] = False
        root.destroy()

    ttk.Label(root, text=heading, font=("Microsoft YaHei UI", 15, "bold")).pack(
        anchor="w", padx=18, pady=(16, 10)
    )
    text = scrolledtext.ScrolledText(root, wrap="word", font=("Microsoft YaHei UI", 10))
    text.pack(fill="both", expand=True, padx=18, pady=(0, 14))
    text.insert("1.0", body)
    text.configure(state="disabled")

    button_bar = ttk.Frame(root)
    button_bar.pack(fill="x", padx=18, pady=(0, 18))
    ttk.Button(button_bar, text=cancel_text, command=cancel).pack(side="right")
    ttk.Button(button_bar, text=confirm_text, command=submit).pack(side="right", padx=(0, 8))

    root.protocol("WM_DELETE_WINDOW", cancel)
    root.mainloop()
    return bool(accepted["value"])
