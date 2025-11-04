from __future__ import annotations
import os, sys
from pathlib import Path
from shutil import copy2
from typing import Optional, List

from kivymd.uix.screen import MDScreen
from kivymd.uix.snackbar import MDSnackbar, MDSnackbarText
from kivy.clock import Clock
from kivymd.uix.filemanager import MDFileManager

try:
    import fitz  # PyMuPDF
except Exception:
    fitz = None


def notify(msg, seconds=2.0):
    Clock.schedule_once(lambda *_: MDSnackbar(MDSnackbarText(text=msg), duration=seconds).open(), 0)


class PDFResultadoScreen(MDScreen):
    _pdf_path: str = ""
    _tmp_images: List[str] = []
    _manager: Optional[MDFileManager] = None

    def on_pre_leave(self, *args):
        for p in self._tmp_images:
            try:
                os.path.exists(p) and os.remove(p)
            except Exception:
                pass
        self._tmp_images.clear()

    def set_data(self, patient: dict, pdf_path: str, panel_img: str = "", bar_img: str = ""):
        self._pdf_path = pdf_path or ""

        if 'lbl_path' in self.ids:
            self.ids['lbl_path'].text = f"Archivo: {self._pdf_path or '—'}"

        if not self._pdf_path or not os.path.exists(self._pdf_path):
            notify("No se encontró el PDF para mostrar.", 3)
            return

        if fitz is None:
            notify("PyMuPDF no está instalado. Solo se podrá abrir externamente.", 4)
            return

        self._render_pdf_to_image()

    # --- Render de la primera página del PDF ---
    def _render_pdf_to_image(self):
        self._tmp_images.clear()
        out_dir = Path(self._pdf_path).parent / "_preview"
        out_dir.mkdir(exist_ok=True)
        try:
            doc = fitz.open(self._pdf_path)
            zoom = 2.0
            mat = fitz.Matrix(zoom, zoom)
            page = doc.load_page(0)
            pix = page.get_pixmap(matrix=mat, alpha=False)
            img_path = str(out_dir / f"{Path(self._pdf_path).stem}_page1.png")
            pix.save(img_path)
            self._tmp_images.append(img_path)
            doc.close()

            if 'img_pdf' in self.ids:
                self.ids['img_pdf'].source = img_path
                self.ids['img_pdf'].reload()
        except Exception as e:
            notify(f"No se pudo renderizar el PDF: {e}", 4)

    # --- Abrir PDF en visor del sistema ---
    def abrir_pdf(self):
        if not self._pdf_path or not os.path.exists(self._pdf_path):
            notify("No se encontró el PDF.")
            return
        try:
            if sys.platform.startswith("win"):
                os.startfile(self._pdf_path)
            elif sys.platform == "darwin":
                os.system(f"open \"{self._pdf_path}\"")
            else:
                os.system(f"xdg-open \"{self._pdf_path}\"")
        except Exception as e:
            notify(f"No se pudo abrir: {e}")

    # --- Guardar copia ---
    def _on_dir_chosen(self, path: str):
        try:
            dst = str(Path(path) / Path(self._pdf_path).name)
            copy2(self._pdf_path, dst)
            notify(f"Guardado en: {dst}")
        except Exception as e:
            notify(f"Error al copiar: {e}")
        finally:
            if self._manager:
                self._manager.close()

    def guardar_pdf_como(self):
        if not self._pdf_path or not os.path.exists(self._pdf_path):
            notify("No hay PDF para guardar.")
            return
        if not self._manager:
            self._manager = MDFileManager(
                select_directory_on_press_button=True,
                exit_manager=lambda *_: self._manager.close(),
                select_path=self._on_dir_chosen,
            )
        start_dir = str(Path(self._pdf_path).parent)
        self._manager.show(start_dir)

    # --- Regresar al home del usuario ---
    def volver(self):
        self.manager.current = "usuario_home"