from __future__ import annotations 
import os, sys
from pathlib import Path
from shutil import copy2
from typing import Optional, List, Dict, Any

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
    _panel_img: str = ""      # fallback si no se puede renderizar PDF
    _bar_img: str = ""        # no se usa en PDF, pero lo guardamos por compatibilidad
    _tmp_images: List[str] = []
    _manager: Optional[MDFileManager] = None

    def on_pre_leave(self, *args):
        # Limpia previews temporales
        for p in self._tmp_images:
            try:
                os.path.exists(p) and os.remove(p)
            except Exception:
                pass
        self._tmp_images.clear()

    def set_data(self, patient: Dict[str, Any], pdf_path: str, panel_img: str = "", bar_img: str = ""):
        self._pdf_path = pdf_path or ""
        self._panel_img = panel_img or ""
        self._bar_img = bar_img or ""

        # Mostrar ruta si existe el label
        if 'lbl_path' in self.ids:
            self.ids['lbl_path'].text = f"Archivo: {self._pdf_path or '—'}"

        if not self._pdf_path or not os.path.exists(self._pdf_path):
            notify("No se encontró el PDF para mostrar.", 3)
            # Fallback a panel_img si existe
            self._show_fallback_panel()
            return

        # Si no hay PyMuPDF, usar fallback
        if fitz is None:
            notify("PyMuPDF no está instalado. Vista previa con la imagen del análisis.", 3)
            self._show_fallback_panel()
            return

        # Intentar renderizar PDF → imagen
        self._render_pdf_to_image()

    # --- Render de la primera página del PDF ---
    def _render_pdf_to_image(self):
        self._tmp_images.clear()
        out_dir = Path(self._pdf_path).parent / "_preview"
        out_dir.mkdir(exist_ok=True)
        try:
            doc = fitz.open(self._pdf_path)
            zoom = 2.0  # nitidez
            mat = fitz.Matrix(zoom, zoom)
            page = doc.load_page(0)
            pix = page.get_pixmap(matrix=mat, alpha=False)
            img_path = str(out_dir / f"{Path(self._pdf_path).stem}_page1.png")
            pix.save(img_path)
            self._tmp_images.append(img_path)
            doc.close()

            if 'img_pdf' in self.ids:
                self.ids['img_pdf'].source = img_path
                try:
                    self.ids['img_pdf'].reload()
                except Exception:
                    pass
        except Exception as e:
            notify(f"No se pudo renderizar el PDF: {e}", 4)
            # Fallback a panel
            self._show_fallback_panel()

    def _show_fallback_panel(self):
        """Muestra la imagen del panel como vista previa si no es posible renderizar el PDF."""
        if 'img_pdf' in self.ids:
            if self._panel_img and os.path.exists(self._panel_img):
                self.ids['img_pdf'].source = self._panel_img
                try:
                    self.ids['img_pdf'].reload()
                except Exception:
                    pass
            else:
                # Si tampoco hay panel, deja vacío y avisa
                self.ids['img_pdf'].source = ""
                notify("Vista previa no disponible. Usa 'Abrir externo' o 'Descargar'.", 4)

    # --- Abrir PDF en visor del sistema ---
    def abrir_pdf(self):
        if not self._pdf_path or not os.path.exists(self._pdf_path):
            notify("No se encontró el PDF.")
            return
        try:
            if sys.platform.startswith("win"):
                os.startfile(self._pdf_path)  # type: ignore[attr-defined]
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
        try:
            self.manager.current = "usuario_home"
        except Exception:
            pass