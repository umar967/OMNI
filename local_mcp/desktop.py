"""Local-only user input. No credentials are read from MCP requests."""
from contextlib import contextmanager
import tkinter as tk
from tkinter import messagebox, simpledialog


@contextmanager
def window():
    root = tk.Tk()
    root.withdraw()
    try:
        yield root
    finally:
        root.destroy()


def login():
    with window() as root:
        email = simpledialog.askstring("OMNI • Local MCP", "Allow this client to access your OMNI workspace, including reports?\n"
                                       "Enter your engineer email for 127.0.0.1:8000.", parent=root)
        if not email or '@' not in email:
            return None
        password = simpledialog.askstring("OMNI • Local MCP", "Dashboard password", show="*", parent=root)
        if password:
            return dict(username=email.strip(),password=password)


def key():
    with window() as root:
        return simpledialog.askstring("OMNI • Local MCP", "Gemini API key for evaluations (30 minutes)",
                                      show="*", parent=root)


def approve(action, details):
    with window() as root:
        return messagebox.askyesno("OMNI • " + action, details, default="no", parent=root)
