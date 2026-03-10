#!/usr/bin/env python3
"""Desktop GUI for the image metadata tool."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, ttk

from image_metadata import (
    collect_metadata,
    normalize_extensions,
    render_csv,
    render_geojson,
    render_json,
    write_text,
)

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD

    HAS_DND = True
except ImportError:
    DND_FILES = None
    TkinterDnD = None
    HAS_DND = False


class MetadataApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Image Metadata Extractor")
        self.root.geometry("980x700")
        self.paths: list[str] = []

        self.recursive_var = tk.BooleanVar(value=True)
        self.hash_var = tk.BooleanVar(value=False)
        self.p_hash_var = tk.BooleanVar(value=False)
        self.camera_only_var = tk.BooleanVar(value=False)
        self.summary_var = tk.BooleanVar(value=True)
        self.duplicates_var = tk.BooleanVar(value=False)
        self.similar_var = tk.BooleanVar(value=False)
        self.related_files_var = tk.BooleanVar(value=False)
        self.privacy_audit_var = tk.BooleanVar(value=False)
        self.integrity_check_var = tk.BooleanVar(value=False)
        self.geojson_export_var = tk.BooleanVar(value=False)
        self.similarity_threshold_var = tk.StringVar(value="8")
        self.redact_dir_var = tk.StringVar(value="")
        self.format_var = tk.StringVar(value="both")
        self.extensions_var = tk.StringVar(
            value="jpg,jpeg,png,tif,tiff,webp,bmp,gif,heic,heif,avif"
        )

        self._build_layout()

    def _build_layout(self) -> None:
        header = ttk.Label(
            self.root,
            text="Drop files/folders, or add them manually. Then preview or export metadata.",
            font=("Segoe UI", 11, "bold"),
        )
        header.pack(anchor="w", padx=12, pady=(10, 6))

        drop_text = "Drag files/folders here" if HAS_DND else "Add files/folders using buttons"
        self.drop_label = ttk.Label(
            self.root,
            text=drop_text,
            relief="solid",
            padding=14,
        )
        self.drop_label.pack(fill="x", padx=12, pady=(0, 8))
        if HAS_DND:
            self.drop_label.drop_target_register(DND_FILES)
            self.drop_label.dnd_bind("<<Drop>>", self._on_drop)

        list_frame = ttk.Frame(self.root)
        list_frame.pack(fill="both", expand=False, padx=12, pady=(0, 8))

        self.path_list = tk.Listbox(list_frame, height=11, selectmode=tk.EXTENDED)
        scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=self.path_list.yview)
        self.path_list.configure(yscrollcommand=scrollbar.set)
        self.path_list.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        buttons_frame = ttk.Frame(self.root)
        buttons_frame.pack(fill="x", padx=12, pady=(0, 10))
        ttk.Button(buttons_frame, text="Add Files", command=self._add_files).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(buttons_frame, text="Add Folder", command=self._add_folder).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(
            buttons_frame, text="Remove Selected", command=self._remove_selected
        ).pack(side="left", padx=(0, 6))
        ttk.Button(buttons_frame, text="Clear All", command=self._clear_all).pack(
            side="left", padx=(0, 6)
        )

        options_frame = ttk.LabelFrame(self.root, text="Options")
        options_frame.pack(fill="x", padx=12, pady=(0, 8))

        ttk.Checkbutton(
            options_frame, text="Recursive folder scan", variable=self.recursive_var
        ).grid(row=0, column=0, sticky="w", padx=8, pady=6)
        ttk.Checkbutton(
            options_frame, text="Include SHA-256 hash", variable=self.hash_var
        ).grid(row=0, column=1, sticky="w", padx=8, pady=6)
        ttk.Checkbutton(
            options_frame, text="Include perceptual hash", variable=self.p_hash_var
        ).grid(row=0, column=2, sticky="w", padx=8, pady=6)

        ttk.Checkbutton(
            options_frame, text="Camera-only output", variable=self.camera_only_var
        ).grid(row=1, column=0, sticky="w", padx=8, pady=6)
        ttk.Checkbutton(
            options_frame, text="Include aggregate summary", variable=self.summary_var
        ).grid(row=1, column=1, sticky="w", padx=8, pady=6)
        ttk.Checkbutton(
            options_frame, text="Detect duplicate files", variable=self.duplicates_var
        ).grid(row=1, column=2, sticky="w", padx=8, pady=6)

        ttk.Checkbutton(
            options_frame, text="Detect similar images", variable=self.similar_var
        ).grid(row=2, column=0, sticky="w", padx=8, pady=6)
        ttk.Label(options_frame, text="Similarity threshold:").grid(
            row=2, column=1, sticky="e", padx=(6, 4), pady=6
        )
        ttk.Entry(
            options_frame, textvariable=self.similarity_threshold_var, width=8
        ).grid(row=2, column=2, sticky="w", padx=(0, 8), pady=6)

        ttk.Checkbutton(
            options_frame, text="Related/sidecar files", variable=self.related_files_var
        ).grid(row=3, column=0, sticky="w", padx=8, pady=6)
        ttk.Checkbutton(
            options_frame, text="Privacy audit", variable=self.privacy_audit_var
        ).grid(row=3, column=1, sticky="w", padx=8, pady=6)
        ttk.Checkbutton(
            options_frame, text="Integrity check", variable=self.integrity_check_var
        ).grid(row=3, column=2, sticky="w", padx=8, pady=6)

        ttk.Checkbutton(
            options_frame,
            text="Also export GeoJSON",
            variable=self.geojson_export_var,
        ).grid(row=4, column=0, sticky="w", padx=8, pady=6)
        ttk.Label(options_frame, text="Output format:").grid(
            row=4, column=1, sticky="e", padx=(6, 4), pady=6
        )
        ttk.Combobox(
            options_frame,
            textvariable=self.format_var,
            values=("json", "csv", "both"),
            width=10,
            state="readonly",
        ).grid(row=4, column=2, sticky="w", padx=(0, 8), pady=6)

        ttk.Label(options_frame, text="Redact output dir:").grid(
            row=5, column=0, sticky="w", padx=8, pady=(0, 8)
        )
        ttk.Entry(options_frame, textvariable=self.redact_dir_var).grid(
            row=5, column=1, sticky="ew", padx=(8, 8), pady=(0, 8)
        )
        ttk.Button(
            options_frame, text="Browse", command=self._select_redact_dir
        ).grid(row=5, column=2, sticky="w", padx=(0, 8), pady=(0, 8))

        ttk.Label(options_frame, text="Extensions (comma-separated):").grid(
            row=6, column=0, sticky="w", padx=8, pady=(0, 8)
        )
        ttk.Entry(options_frame, textvariable=self.extensions_var).grid(
            row=6, column=1, columnspan=2, sticky="ew", padx=(8, 8), pady=(0, 8)
        )

        options_frame.columnconfigure(1, weight=1)

        actions_frame = ttk.Frame(self.root)
        actions_frame.pack(fill="x", padx=12, pady=(0, 8))
        ttk.Button(actions_frame, text="Preview JSON", command=self._preview_json).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(actions_frame, text="Export", command=self._export).pack(side="left")

        self.log = scrolledtext.ScrolledText(self.root, wrap="word", height=16)
        self.log.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self._append_log(
            "Ready. Drag and drop files/folders or use the Add buttons.\n"
            "Tip: Install tkinterdnd2 to enable drag-and-drop if it is disabled."
        )

    def _append_log(self, text: str) -> None:
        self.log.insert("end", text + "\n")
        self.log.see("end")

    def _normalize_path(self, raw: str) -> str:
        path_text = raw.strip()
        if path_text.startswith("{") and path_text.endswith("}"):
            path_text = path_text[1:-1]
        return str(Path(path_text).expanduser())

    def _add_path(self, path_text: str) -> None:
        resolved = self._normalize_path(path_text)
        if resolved in self.paths:
            return
        if not Path(resolved).exists():
            self._append_log(f"Skipped missing path: {resolved}")
            return

        self.paths.append(resolved)
        self.path_list.insert("end", resolved)

    def _on_drop(self, event: tk.Event) -> None:
        try:
            dropped_items = self.root.tk.splitlist(event.data)
        except Exception:
            dropped_items = [event.data]

        for item in dropped_items:
            self._add_path(item)
        self._append_log(f"Added {len(dropped_items)} dropped path(s).")

    def _add_files(self) -> None:
        selected = filedialog.askopenfilenames(
            title="Select image files",
            filetypes=[("Image Files", "*.jpg *.jpeg *.png *.tif *.tiff *.webp *.bmp *.gif *.heic *.heif *.avif"), ("All Files", "*.*")],
        )
        for path in selected:
            self._add_path(path)
        if selected:
            self._append_log(f"Added {len(selected)} file(s).")

    def _add_folder(self) -> None:
        selected = filedialog.askdirectory(title="Select folder")
        if selected:
            self._add_path(selected)
            self._append_log(f"Added folder: {selected}")

    def _select_redact_dir(self) -> None:
        selected = filedialog.askdirectory(title="Select redaction output directory")
        if selected:
            self.redact_dir_var.set(selected)

    def _remove_selected(self) -> None:
        selections = list(self.path_list.curselection())
        selections.reverse()
        for index in selections:
            self.path_list.delete(index)
            del self.paths[index]
        if selections:
            self._append_log(f"Removed {len(selections)} item(s).")

    def _clear_all(self) -> None:
        self.path_list.delete(0, "end")
        self.paths.clear()
        self._append_log("Cleared all selected paths.")

    def _collect(self) -> tuple[dict[str, object] | None, int]:
        if not self.paths:
            messagebox.showwarning("No input", "Add at least one file or folder.")
            return None, 1

        try:
            similarity_threshold = int(self.similarity_threshold_var.get().strip() or "8")
            if similarity_threshold < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror(
                "Invalid threshold", "Similarity threshold must be a non-negative integer."
            )
            return None, 1

        raw_extensions = [
            item.strip()
            for item in self.extensions_var.get().split(",")
            if item.strip()
        ]
        allowed_extensions = normalize_extensions(raw_extensions if raw_extensions else None)
        redact_dir = self.redact_dir_var.get().strip() or None

        report, exit_code = collect_metadata(
            inputs=self.paths,
            recursive=self.recursive_var.get(),
            include_hash=self.hash_var.get(),
            camera_only=self.camera_only_var.get(),
            include_summary=self.summary_var.get(),
            detect_duplicates=self.duplicates_var.get(),
            include_perceptual_hash=self.p_hash_var.get(),
            detect_similar=self.similar_var.get(),
            similarity_threshold=similarity_threshold,
            include_related_files=self.related_files_var.get(),
            include_privacy_audit=self.privacy_audit_var.get(),
            include_integrity=self.integrity_check_var.get(),
            redact_dir=redact_dir,
            allowed_extensions=allowed_extensions,
        )
        return report, exit_code

    def _preview_json(self) -> None:
        report, _ = self._collect()
        if report is None:
            return
        self.log.delete("1.0", "end")
        self.log.insert("end", render_json(report))
        self._append_log("Preview complete.")

    def _export(self) -> None:
        report, exit_code = self._collect()
        if report is None:
            return

        output_format = self.format_var.get()
        wrote_paths: list[Path] = []

        try:
            if output_format in {"json", "both"}:
                json_path = filedialog.asksaveasfilename(
                    title="Save JSON output",
                    defaultextension=".json",
                    filetypes=[("JSON files", "*.json"), ("All Files", "*.*")],
                )
                if not json_path:
                    return
                wrote_paths.append(write_text(json_path, render_json(report)))

            if output_format in {"csv", "both"}:
                csv_path = filedialog.asksaveasfilename(
                    title="Save CSV output",
                    defaultextension=".csv",
                    filetypes=[("CSV files", "*.csv"), ("All Files", "*.*")],
                )
                if not csv_path:
                    return
                wrote_paths.append(write_text(csv_path, render_csv(report["results"])))

            if self.geojson_export_var.get():
                geojson_path = filedialog.asksaveasfilename(
                    title="Save GeoJSON output",
                    defaultextension=".geojson",
                    filetypes=[("GeoJSON files", "*.geojson"), ("JSON files", "*.json"), ("All Files", "*.*")],
                )
                if not geojson_path:
                    return
                wrote_paths.append(write_text(geojson_path, render_geojson(report["results"])))
        except Exception as exc:
            messagebox.showerror("Export failed", str(exc))
            self._append_log(f"Export failed: {exc}")
            return

        self._append_log("Export completed.")
        for path in wrote_paths:
            self._append_log(f"Wrote: {path.resolve()}")
        if exit_code != 0:
            self._append_log("Some files failed during extraction; check output for error rows.")


def create_root() -> tk.Tk:
    if HAS_DND and TkinterDnD is not None:
        return TkinterDnD.Tk()
    return tk.Tk()


def main() -> int:
    root = create_root()
    MetadataApp(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
