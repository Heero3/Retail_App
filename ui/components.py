"""Komponen UI yang dipakai ulang: tabel, form dialog, dan pesan."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Callable

from .theme import BORDER, CARD, FONT, MUTED, TEXT


def info(parent, pesan: str, judul: str = "Algomart") -> None:
    messagebox.showinfo(judul, pesan, parent=parent.winfo_toplevel())


def error(parent, pesan: str, judul: str = "Algomart") -> None:
    messagebox.showerror(judul, pesan, parent=parent.winfo_toplevel())


def konfirmasi(parent, pesan: str, judul: str = "Konfirmasi") -> bool:
    return messagebox.askyesno(judul, pesan, parent=parent.winfo_toplevel())


class Card(tk.Frame):
    def __init__(self, master, **kw) -> None:
        super().__init__(
            master,
            bg=CARD,
            highlightbackground=BORDER,
            highlightthickness=1,
            **kw,
        )


class DataTable(tk.Frame):
    """Treeview dengan scrollbar dan penyimpanan baris data asli (dict)."""

    def __init__(
        self,
        master,
        columns: list[dict[str, Any]],
        height: int = 12,
        on_double: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(master, bg=CARD)
        self.columns = columns
        self._rows: list[dict[str, Any]] = []

        self.tree = ttk.Treeview(
            self,
            columns=[col["key"] for col in columns],
            show="headings",
            height=height,
            selectmode="browse",
        )
        for col in columns:
            self.tree.heading(col["key"], text=col["heading"])
            self.tree.column(
                col["key"],
                width=col.get("width", 120),
                minwidth=col.get("minwidth", 60),
                anchor=col.get("anchor", "w"),
                stretch=col.get("stretch", True),
            )
        scroll = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        if on_double:
            self.tree.bind("<Double-1>", lambda _event: on_double())

    def set_rows(self, rows: list[dict[str, Any]]) -> None:
        self.tree.delete(*self.tree.get_children())
        self._rows = list(rows)
        for index, row in enumerate(self._rows):
            values = []
            for col in self.columns:
                formatter = col.get("format")
                values.append(formatter(row) if formatter else row.get(col["key"], ""))
            self.tree.insert(
                "", "end", iid=str(index), values=values,
                tags=("genap" if index % 2 else "ganjil",),
            )
        self.tree.tag_configure("ganjil", background=CARD)
        self.tree.tag_configure("genap", background="#F7F7F7")

    def selected(self) -> dict[str, Any] | None:
        selection = self.tree.selection()
        if not selection:
            return None
        return self._rows[int(selection[0])]

    def count(self) -> int:
        return len(self._rows)


class FormDialog(tk.Toplevel):
    """Dialog form modal. Kembalikan dict nilai, atau None bila dibatalkan.

    Spesifikasi field::
        {"name": "nama", "label": "Nama", "default": "", "kind": "entry"}
        {"name": "id", "label": "Pilihan", "kind": "combo",
         "options": [(value, "Label")]}
        {"name": "catatan", "label": "Catatan", "kind": "text"}
    """

    def __init__(
        self,
        parent,
        title: str,
        fields: list[dict[str, Any]],
        validator: Callable[[dict[str, Any]], None] | None = None,
        submit_text: str = "Simpan",
        width: int = 480,
    ) -> None:
        super().__init__(parent.winfo_toplevel())
        self.title(title)
        self.configure(bg=CARD)
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        self.result: dict[str, Any] | None = None
        self._fields = fields
        self._validator = validator
        self._widgets: dict[str, tk.Widget] = {}
        self._combo_maps: dict[str, dict[str, Any]] = {}

        wrapper = tk.Frame(self, bg=CARD, padx=26, pady=22)
        wrapper.pack(fill="both", expand=True)
        wrapper.columnconfigure(0, weight=1)

        tk.Label(
            wrapper, text=title, font=(FONT, 13, "bold"), bg=CARD, fg=TEXT
        ).grid(row=0, column=0, sticky="w", pady=(0, 16))

        row = 1
        for field in fields:
            name = field["name"]
            tk.Label(
                wrapper, text=field["label"], font=(FONT, 9, "bold"),
                bg=CARD, fg=MUTED,
            ).grid(row=row, column=0, sticky="w", pady=(0, 4))
            row += 1

            kind = field.get("kind", "entry")
            if kind == "combo":
                options: list[tuple[Any, str]] = field.get("options", [])
                mapping = {label: value for value, label in options}
                self._combo_maps[name] = mapping
                default_label = ""
                for value, label in options:
                    if str(value) == str(field.get("default", "")):
                        default_label = label
                        break
                var = tk.StringVar(value=default_label)
                widget = ttk.Combobox(
                    wrapper, textvariable=var, state="readonly",
                    values=[label for _, label in options],
                )
                self._widgets[name] = var
            elif kind == "text":
                widget = tk.Text(
                    wrapper, height=field.get("height", 4), font=(FONT, 10),
                    relief="solid", bd=1, wrap="word",
                )
                widget.insert("1.0", str(field.get("default", "")))
                self._widgets[name] = widget
            else:
                var = tk.StringVar(value=str(field.get("default", "")))
                widget = ttk.Entry(
                    wrapper, textvariable=var,
                    show="*" if kind == "password" else "",
                    state=field.get("state", "normal"),
                )
                self._widgets[name] = var

            widget.grid(row=row, column=0, sticky="ew", pady=(0, 14), ipady=4)
            row += 1

        buttons = tk.Frame(wrapper, bg=CARD)
        buttons.grid(row=row, column=0, sticky="e", pady=(4, 0))
        ttk.Button(
            buttons, text="Batal", style="Secondary.TButton", command=self.destroy
        ).pack(side="right", padx=(8, 0))
        ttk.Button(
            buttons, text=submit_text, style="Primary.TButton", command=self._submit
        ).pack(side="right")

        self.bind("<Escape>", lambda _event: self.destroy())
        self.bind("<Return>", self._on_enter)
        self.update_idletasks()
        self.geometry(f"{width}x{self.winfo_reqheight()}")
        self._center(parent.winfo_toplevel())

    def _on_enter(self, event) -> None:
        if isinstance(event.widget, tk.Text):
            return
        self._submit()

    def _center(self, parent: tk.Misc) -> None:
        self.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_width()) // 2
        y = parent.winfo_rooty() + max(
            0, (parent.winfo_height() - self.winfo_height()) // 2
        )
        self.geometry(f"+{x}+{y}")

    def _collect(self) -> dict[str, Any]:
        values: dict[str, Any] = {}
        for field in self._fields:
            name = field["name"]
            widget = self._widgets[name]
            if isinstance(widget, tk.Text):
                values[name] = widget.get("1.0", "end").strip()
            else:
                raw = widget.get().strip()
                if field.get("kind") == "combo":
                    raw = self._combo_maps[name].get(raw, raw)
                values[name] = raw
        return values

    def _submit(self) -> None:
        values = self._collect()
        if self._validator is not None:
            try:
                self._validator(values)
            except ValueError as exc:
                messagebox.showerror(
                    "Validasi", str(exc), parent=self
                )
                return
        self.result = values
        self.destroy()

    def show(self) -> dict[str, Any] | None:
        self.wait_window(self)
        return self.result
