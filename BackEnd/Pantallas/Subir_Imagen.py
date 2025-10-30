# BackEnd/Pantallas/Subir_Imagen.py
import threading
from pathlib import Path

from kivy.clock import Clock
from kivymd.uix.screen import MDScreen
from kivymd.uix.dialog import MDDialog

# Mensajes compatibles (toast/snackbar)
try:
    from kivymd.toast import toast as _toast
except Exception:
    _toast = None
from kivymd.uix.snackbar import Snackbar
from kivymd.uix.label import MDLabel

def notify(msg: str, seconds: float = 2.0):
    """Muestra un breve mensaje (usa toast si existe; si no, Snackbar)."""
    if _toast:
        _toast(msg); return
    try:
        Snackbar(text=msg, duration=seconds).open(); return
    except TypeError:
        pass
    sb = Snackbar(duration=seconds, snackbar_x="16dp", snackbar_y="16dp", size_hint_x=0.9)
    sb.add_widget(MDLabel(text=msg, halign="center", theme_text_color="Custom", text_color=(1, 1, 1, 1)))
    sb.open()

# Explorador nativo (Windows, macOS, Linux)
from plyer import filechooser

# Servicio de tamizaje (adaptado a Kivy)
from BackEnd.IA.Tamizaje import TamizajeScreening

ALLOWED = (".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff")


class Subir_ImagenScreen(MDScreen):
    """
    Flujo:
      - select_file(): abre el explorador y guarda la ruta en el textfield.
      - empezar_analisis(): ejecuta el tamizaje en segundo plano y muestra un diálogo "Procesando".
      - _worker(): llama TamizajeScreening.run(...) y trae el resultado.
      - _on_result(): cierra el diálogo, notifica y navega a la pantalla de resultados.
    """
    selected_path: str = ""
    _progress: MDDialog | None = None
    _svc: TamizajeScreening | None = None

    def on_pre_enter(self, *args):
        # Inicializa el servicio (una sola vez)
        if self._svc is None:
            # Este archivo está en: BackEnd/Pantallas/Subir_Imagen.py
            # Base_dir debe ser BackEnd
            base_dir = Path(__file__).resolve().parents[1]
            self._svc = TamizajeScreening(base_dir=base_dir)

        # Limpia el textfield
        try:
            self.ids.file_path.text = ""
        except Exception:
            pass
        self.selected_path = ""

    # ---------------- Archivo ----------------
    def select_file(self):
        rutas = filechooser.open_file(
            title="Selecciona una imagen de retina",
            filters=[("Imágenes", "*.jpg;*.jpeg;*.png;*.bmp;*.tif;*.tiff;*")],
            multiple=False
        )
        if not rutas:
            return
        path = rutas[0]
        if not path.lower().endswith(ALLOWED):
            notify("Formato no válido. Usa .png .jpg .jpeg .bmp .tif", 3)
            return

        self.selected_path = path
        try:
            self.ids.file_path.text = path
        except Exception:
            pass

    # ---------------- Proceso ----------------
    def empezar_analisis(self):
        if not self.selected_path:
            notify("Selecciona un archivo primero.", 2)
            return

        self._progress = MDDialog(title="Procesando", text="Ejecutando tamizaje…", auto_dismiss=False)
        self._progress.open()

        threading.Thread(target=self._worker, daemon=True).start()

    def _worker(self):
        try:
            result = self._svc.run(self.selected_path)
            payload = {"ok": True, "result": result}
        except Exception as e:
            payload = {"ok": False, "msg": str(e)}
        Clock.schedule_once(lambda *_: self._on_result(payload), 0)

    def _on_result(self, payload):
        # cerrar diálogo
        if self._progress:
            try:
                self._progress.dismiss(force=True)
            except Exception:
                pass
            self._progress = None

        # error?
        if not payload.get("ok"):
            notify(payload.get("msg", "Ocurrió un error"), 3)
            return

        # ---------- A PARTIR DE AQUÍ VA DENTRO DEL MÉTODO ----------
        r = payload["result"]
        notify("Análisis completado", 2)

        # Variables intermedias
        figure_path   = r.get("figure_path") or ""
        eye_type      = r.get("eye_type") or ""
        isnt_dict     = r.get("isnt_measurements") or {}
        features      = r.get("features") or {}
        isnt_bar_path = r.get("isnt_bar_path") or ""
        diagnosis     = r.get("diagnosis") or "—"
        proba         = features.get("_proba")
        cumplimiento  = features.get("Cumplimiento_ISNT_%")

        # Pantalla de resultados
        res = self.manager.get_screen("resultados_tamizaje")
        res.set_result(
            img_path=figure_path,
            ojo=eye_type,
            isnt=isnt_dict,
            ai={"diagnosis": diagnosis, "proba": proba},
            isnt_bar_path=isnt_bar_path,
            cumplimiento=cumplimiento,
        )
        self.manager.current = "resultados_tamizaje"
        # ---------- HASTA AQUÍ DENTRO DEL MÉTODO ----------

    # ---------------- Navegación ----------------
    def volver(self):
        self.manager.current = "usuario_home"