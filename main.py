"""Employee Management System. Run with python main.py."""

import tkinter as tk
from tkinter import messagebox, ttk

import mysql.connector

from employees import Employee, EmployeeStore, ValidationError, connect

NAVY, TEAL, BG = "#122b42", "#08786d", "#f1f5f9"
INK, MUTED, LINE, RED = "#163047", "#526980", "#d8e2ea", "#b33342"
FONT = ("Segoe UI", 10)
BOLD = ("Segoe UI", 10, "bold")


def label(parent, text, font=FONT, color=INK, **kw):
    return tk.Label(parent, text=text, bg=parent["bg"], fg=color,
                    font=font, anchor="w", **kw)


def button(parent, text, command, color=INK, bg="white"):
    return tk.Button(parent, text=text, command=command, font=BOLD,
                     bg=bg, fg=color, activebackground=NAVY, activeforeground="white",
                     relief="flat", bd=0, cursor="hand2", padx=15, pady=8)


def entry(parent, **kw):
    return tk.Entry(parent, font=("Segoe UI", 11), relief="flat", fg=INK,
                    highlightthickness=1, highlightbackground=LINE,
                    highlightcolor=TEAL, **kw)


def place_window(window, width, height):
    window.update_idletasks()
    width = min(max(width, window.winfo_reqwidth()), window.winfo_screenwidth())
    height = min(max(height, window.winfo_reqheight()), window.winfo_screenheight() - 80)
    x = (window.winfo_screenwidth() - width) // 2
    y = (window.winfo_screenheight() - height) // 2 - 15
    window.geometry(f"{width}x{height}+{x}+{max(0, y)}")


def db_message(error):
    if error.errno == 1045:
        return "Login failed. Check your MySQL username and password."
    if error.errno in (1044, 1142):
        return "Your MySQL account needs access to the employee_management database."
    if error.errno in (2002, 2003, 2005):
        return "Cannot reach MySQL. Check the server, host and port."
    if error.errno in (2006, 2013, 2055) or isinstance(error, mysql.connector.OperationalError):
        return "Connection lost. Reconnect and check the record before retrying."
    return f"MySQL error {error.errno}: {error.msg}"


class EmployeeForm(tk.Toplevel):
    fields = (("name", "Full name"), ("email", "Email address"),
              ("phone", "Phone (optional)"), ("department", "Department"),
              ("job_title", "Job title"), ("salary", "Monthly salary (INR)"))

    def __init__(self, app, record=None):
        super().__init__(app)
        self.app = app
        self.employee_id = record["id"] if record else None
        self.transient(app)
        self.configure(bg="white", padx=26, pady=22)
        title = f"Edit employee  #{self.employee_id}" if record else "Add employee"
        self.title(title)
        label(self, title, ("Segoe UI", 16, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 14))
        self.inputs = {}
        for index, (key, caption) in enumerate(self.fields):
            row, col = divmod(index, 2)
            label(self, caption, BOLD).grid(row=row*2+1, column=col, sticky="w", padx=6)
            field = entry(self, width=24)
            field.grid(row=row*2+2, column=col, sticky="ew", padx=6, pady=(4, 14), ipady=6)
            if record and record[key] is not None:
                field.insert(0, str(record[key]))
            self.inputs[key] = field
        self.columnconfigure((0, 1), weight=1)
        self.error = label(self, "", color=RED, wraplength=490, height=2, justify="left")
        self.error.grid(row=7, column=0, columnspan=2, sticky="ew", padx=6)
        actions = tk.Frame(self, bg="white")
        actions.grid(row=8, column=0, columnspan=2, sticky="e", pady=(12, 0))
        button(actions, "Cancel", self.destroy).pack(side="left", padx=8)
        button(actions, "Save employee", self.save, "white", TEAL).pack(side="left")
        self.bind("<Escape>", lambda _: self.destroy())
        self.bind("<Return>", lambda _: self.save())
        place_window(self, 580, 400)
        self.grab_set()
        self.inputs["name"].focus_set()

    def save(self):
        try:
            employee = Employee.from_form(**{k: v.get() for k, v in self.inputs.items()})
            saved_id = self.app.store.save(employee, self.employee_id)
        except ValidationError as exc:
            self.inputs[exc.field].focus_set()
            self.error.config(text=str(exc))
            return
        except (LookupError, mysql.connector.Error) as exc:
            self.error.config(text=db_message(exc) if isinstance(exc, mysql.connector.Error)
                              else str(exc))
            return
        self.destroy()
        self.app.query.set("")
        self.app.refresh(saved_id, f"Saved employee #{saved_id}")


class Directory(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Employee Management System")
        self.configure(bg=BG)
        self.store = None
        self.protocol("WM_DELETE_WINDOW", self.close)
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Treeview", font=FONT, rowheight=39, borderwidth=0,
                        foreground=INK, background="white", fieldbackground="white")
        style.configure("Treeview.Heading", font=BOLD, background="#e1eaf1",
                        foreground=NAVY, padding=(8, 9), relief="flat")
        style.map("Treeview", background=[("selected", "#ccece6")],
                  foreground=[("selected", NAVY)])
        self.login()

    def clear(self):
        for child in self.winfo_children():
            child.destroy()

    def login(self):
        if self.store:
            self.store.db.close()
            self.store = None
        self.clear()
        self.minsize(420, 420)
        box = tk.Frame(self, bg="white", padx=30, pady=22)
        box.pack(padx=22, pady=22, fill="both", expand=True)
        box.columnconfigure(0, weight=1)
        label(box, "EMPLOYEE MANAGEMENT SYSTEM", BOLD, TEAL).grid(
            row=0, column=0, columnspan=2, sticky="w")
        label(box, "Connect to MySQL", ("Segoe UI", 17, "bold")).grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(4, 14))
        self.credentials = {}
        for key, caption, default, row, col in (
                ("host", "Host", "127.0.0.1", 2, 0), ("port", "Port", "3306", 2, 1),
                ("user", "MySQL username", "root", 4, 0),
                ("password", "Password", "", 6, 0)):
            span = 1 if row == 2 else 2
            pad = (12, 0) if col else 0
            label(box, caption, BOLD).grid(row=row, column=col, columnspan=span,
                                           sticky="w", padx=pad)
            field = entry(box, width=7 if col else 22, show="*" if key == "password" else "")
            field.insert(0, default)
            field.grid(row=row+1, column=col, columnspan=span, sticky="ew",
                       padx=pad, ipady=5, pady=(4, 10))
            field.bind("<Return>", self.sign_in)
            self.credentials[key] = field
        self.login_error = label(box, "", color=RED, wraplength=375, justify="left", height=2)
        self.login_error.grid(row=8, column=0, columnspan=2, sticky="ew")
        button(box, "Connect", self.sign_in, "white", TEAL).grid(
            row=9, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        place_window(self, 490, 480)
        self.credentials["password"].focus_set()

    def sign_in(self, event=None):
        values = {k: v.get() for k, v in self.credentials.items()}
        try:
            port = int(values["port"])
            if not 1 <= port <= 65535:
                raise ValueError
        except ValueError:
            self.login_error.config(text="Enter a port between 1 and 65535.")
            return
        host, user = values["host"].strip(), values["user"].strip()
        if not host or not user:
            self.login_error.config(text="Enter both host and username.")
            return
        try:
            db = connect(host, port, user, values["password"])
        except mysql.connector.Error as exc:
            self.login_error.config(text=db_message(exc))
            return
        except OSError:
            self.login_error.config(text="Could not read schema.sql. Check the project files.")
            return
        self.store = EmployeeStore(db)
        self.directory()

    def directory(self):
        self.clear()
        self.minsize(820, 480)
        header = tk.Frame(self, bg=NAVY, padx=24, pady=12)
        header.pack(fill="x")
        label(header, "Employee Management System", ("Segoe UI", 13, "bold"),
              "white").pack(side="left")
        button(header, "Disconnect", self.login, "white", "#29465e").pack(side="right")
        label(header, "●  MySQL", BOLD, "#83e6ca").pack(side="right", padx=18)

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=24, pady=20)
        top = tk.Frame(body, bg=BG)
        top.pack(fill="x", pady=(0, 16))
        label(top, "Employee directory", ("Segoe UI", 19, "bold")).pack(side="left")
        button(top, "+  Add employee", lambda: EmployeeForm(self), "white", TEAL).pack(side="right")

        bar = tk.Frame(body, bg="white", padx=14, pady=12)
        bar.pack(fill="x")
        label(bar, "Search", BOLD).pack(side="left")
        self.query = tk.StringVar()
        search = entry(bar, textvariable=self.query)
        search.pack(side="left", fill="x", expand=True, padx=12, ipady=5)
        search.bind("<Return>", lambda _: self.refresh())
        search.bind("<Escape>", lambda _: self.reset_search())
        button(bar, "Search", self.refresh, "white", NAVY).pack(side="left")
        button(bar, "Show all", self.reset_search).pack(side="left", padx=(6, 0))

        panel = tk.Frame(body, bg="white")
        panel.pack(fill="both", expand=True)
        columns = (("id", "ID", 62), ("name", "Name", 160), ("email", "Email", 195),
                   ("phone", "Phone", 122), ("department", "Department", 130),
                   ("job_title", "Job title", 138), ("salary", "Salary (INR)", 130))
        self.table = ttk.Treeview(panel, show="headings", selectmode="browse", height=8,
                                  columns=[k for k, _, _ in columns])
        for key, caption, width in columns:
            anchor = "e" if key == "salary" else "w"
            self.table.heading(key, text=caption, anchor=anchor)
            self.table.column(key, width=width, minwidth=width, anchor=anchor)
        for axis in ("x", "y"):
            horizontal = axis == "x"
            scroll = ttk.Scrollbar(panel, orient="horizontal" if horizontal else "vertical",
                                   command=self.table.xview if horizontal else self.table.yview)
            self.table.configure(**{axis + "scrollcommand": scroll.set})
            scroll.grid(row=int(horizontal), column=int(not horizontal), sticky="nsew")
        self.table.grid(row=0, column=0, sticky="nsew")
        panel.columnconfigure(0, weight=1)
        panel.rowconfigure(0, weight=1)
        self.table.tag_configure("alt", background="#f6f9fc")
        self.table.bind("<Double-1>", lambda e: self.edit() if self.table.identify_row(e.y) else None)
        self.table.bind("<Return>", lambda _: self.edit())
        self.table.bind("<<TreeviewSelect>>", self.selection_changed)

        footer = tk.Frame(body, bg="white", padx=14, pady=10)
        footer.pack(fill="x")
        self.status = label(footer, "", color=MUTED)
        self.status.pack(side="left")
        self.edit_button = button(footer, "Edit employee", self.edit, "white", TEAL)
        self.edit_button.pack(side="right")
        self.delete_button = button(footer, "Delete", self.delete, RED)
        self.delete_button.pack(side="right", padx=10)
        button(footer, "Refresh", self.refresh).pack(side="right")
        place_window(self, 1130, 670)
        self.refresh()

    def reset_search(self):
        self.query.set("")
        self.refresh()

    def selection_changed(self, event=None):
        state = "normal" if self.table.selection() else "disabled"
        self.edit_button.config(state=state)
        self.delete_button.config(state=state)

    def refresh(self, select_id=None, notice=""):
        try:
            rows = self.store.search(self.query.get())
        except mysql.connector.Error as exc:
            self.status.config(text="Refresh failed")
            messagebox.showerror("Directory", db_message(exc), parent=self)
            return
        self.table.delete(*self.table.get_children())
        self.records = {str(row["id"]): row for row in rows}
        for i, (key, row) in enumerate(self.records.items()):
            values = [row[k] if row[k] is not None else "–" for k in self.table["columns"]]
            values[-1] = f"{row['salary']:,.2f}"
            self.table.insert("", "end", iid=key, values=values, tags=("alt",) if i % 2 else ())
        if str(select_id) in self.records:
            self.table.selection_set(str(select_id))
            self.table.see(str(select_id))
        self.selection_changed()
        count = f"{len(rows)} employee{'s' if len(rows) != 1 else ''}"
        if not rows:
            count = "No matching employees" if self.query.get().strip() else "No employees yet"
        self.status.config(text=f"{notice}   •   {count}" if notice else count)

    def edit(self):
        selected = self.table.selection()
        if selected:
            EmployeeForm(self, self.records[selected[0]])

    def delete(self):
        selected = self.table.selection()
        if not selected:
            return
        record = self.records[selected[0]]
        if not messagebox.askyesno("Delete employee",
                f"Delete {record['name']} (#{record['id']})?\nThis cannot be undone.",
                parent=self, default="no", icon="warning"):
            return
        try:
            self.store.delete(record["id"])
        except (LookupError, mysql.connector.Error) as exc:
            messagebox.showerror("Delete failed", db_message(exc) if isinstance(
                exc, mysql.connector.Error) else str(exc), parent=self)
            return
        self.refresh(notice=f"Deleted employee #{record['id']}")

    def close(self):
        if self.store:
            self.store.db.close()
        self.destroy()


if __name__ == "__main__":
    Directory().mainloop()
