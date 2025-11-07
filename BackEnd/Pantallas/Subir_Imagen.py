from __future__ import annotations

import threading
from pathlib import Path
from typing import Dict, Any

from kivy.clock import Clock
from kivy.metrics import dp
from kivy.properties import BooleanProperty, ObjectProperty
from kivy.uix.modalview import ModalView
from kivy.uix.anchorlayout import AnchorLayout

from kivymd.uix.screen import MDScreen
from kivymd.uix.snackbar import MDSnackbar, MDSnackbarText
from kivymd.uix.card import MDCard
from kivymd.uix.label import MDLabel

# Explorador nativo (Windows, macOS, Linux)
from plyer import filechooser

# Servicio de tamizaje (adaptado a Kivy)
from BackEnd.IA.Tamizaje import TamizajeScreening

ALLOWED = (".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff")


def notify(msg: str, seconds: float = 2.0):
    """Snackbar simple y compatible con KivyMD v2 (UI thread-safe)."""
    try:
        MDSnackbar(MDSnackbarText(text=msg), duration=seconds).open()
    except Exception:
        pass


class Subir_ImagenScreen(MDScreen):
    """
    Flujo:
      - select_file(): abre el explorador y guarda la ruta en el textfield.
      - empezar_analisis(): ejecuta el tamizaje en segundo plano y muestra overlay “Procesando…”.
      - _worker(): llama TamizajeScreening.run(...) en hilo.
      - _on_result(): cierra overlay, notifica y navega a la pantalla de resultados.

    Requiere que antes se llame a set_paciente({...}).
    """

    # Estados/refs
    selected_path: str = ""
    _progress = ObjectProperty(allownone=True)
    _svc = ObjectProperty(allownone=True)
    _running = BooleanProperty(False)

    # Paciente seleccionado (DEBE venir con 'documento')
    _patient: Dict[str, Any] = {
        "id": None,
        "documento": "",
        "nombres": "",
        "apellidos": "",
        "sexo": "",
    }

    # ---------------- Setup / Header ----------------
    def on_pre_enter(self, *args):
        # Inicializa el servicio (una sola vez)
        if not self._svc:
            base_dir = Path(__file__).resolve().parents[1]  # .../BackEnd
            self._svc = TamizajeScreening(base_dir=base_dir)

        # Limpia ruta de archivo
        try:
            self.ids.file_path.text = ""
        except Exception:
            pass
        self.selected_path = ""

        # Header con el nombre del paciente, si el .kv trae lbl_paciente
        try:
            if "lbl_paciente" in self.ids:
                nom = f"{(self._patient.get('nombres') or '').strip()} {(self._patient.get('apellidos') or '').strip()}".strip()
                self.ids.lbl_paciente.text = f"PACIENTE : {nom.upper()}" if nom else "PACIENTE :"
        except Exception:
            pass

    # --- API pública: recibe paciente desde la pantalla anterior ---
    def set_paciente(self, *args, **kwargs):
        """
        Acepta:
        - set_paciente({"id":..,"documento":..,"nombres":..,"apellidos":..})
        - set_paciente(paciente_id, nombre, documento="...", apellidos="...")
        """
        if args and isinstance(args[0], dict):
            p = dict(args[0])
            doc = p.get("documento") or p.get("doc") or p.get("dni") or p.get("cedula") or ""
            self._patient = {
                "id": p.get("id"),
                "documento": str(doc).strip(),
                "nombres": (p.get("nombres") or "").strip(),
                "apellidos": (p.get("apellidos") or "").strip(),
                "sexo": (p.get("sexo") or "").strip(),
            }
        else:
            paciente_id = args[0] if len(args) >= 1 else None
            nombres = args[1] if len(args) >= 2 else ""
            self._patient = {
                "id": paciente_id,
                "documento": (kwargs.get("documento", "") or "").strip(),
                "nombres": (nombres or "").strip(),
                "apellidos": (kwargs.get("apellidos", "") or "").strip(),
                "sexo": (kwargs.get("sexo", "") or "").strip(),
            }

        # Refresca header si está montado
        try:
            if "lbl_paciente" in self.ids:
                nom = f"{self._patient['nombres']} {self._patient['apellidos']}".strip()
                self.ids.lbl_paciente.text = f"PACIENTE : {nom.upper()}" if nom else "PACIENTE :"
        except Exception:
            pass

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

    # ---------------- Overlay ----------------
    def _show_processing_overlay(self):
        view = ModalView(size_hint=(1, 1), auto_dismiss=False, background_color=(0, 0, 0, 0))
        layout = AnchorLayout(anchor_x="center", anchor_y="center")

        card = MDCard(
            orientation="vertical",
            size_hint=(None, None),
            width=dp(520),
            height=dp(160),
            radius=[dp(24)] * 4,
            elevation=4,
            md_bg_color=(1, 1, 1, 0.9),
            padding=dp(22),
        )

        title = MDLabel(
            text="Procesando",
            halign="center",
            bold=True,
            font_size="20sp",
            size_hint_y=None,
            height=dp(38),
        )
        sub = MDLabel(
            text="Ejecutando tamizaje…",
            halign="center",
            theme_text_color="Secondary",
        )

        card.add_widget(title)
        card.add_widget(sub)
        layout.add_widget(card)
        view.add_widget(layout)

        self._progress = view
        self._progress.open()

    def _close_processing_overlay(self):
        if self._progress:
            try:
                self._progress.dismiss()
            except Exception:
                pass
        self._progress = None

    # ---------------- Proceso ----------------
    def empezar_analisis(self):
        # Validaciones clave para no llegar a 'documento' NULL
        if not self._patient.get("documento"):
            notify("No hay paciente válido. Regresa y selecciona uno con documento.", 3)
            return
        if not self.selected_path:
            notify("Selecciona un archivo primero.", 2)
            return
        if self._running:
            notify("Ya hay un análisis en curso…", 2)
            return

        self._running = True
        self._show_processing_overlay()
        threading.Thread(target=self._worker, daemon=True).start()

    def _worker(self):
        try:
            result = self._svc.run(self.selected_path)
            payload = {"ok": True, "result": result}
        except Exception as e:
            payload = {"ok": False, "msg": str(e)}
        Clock.schedule_once(lambda *_: self._on_result(payload), 0)

    def _on_result(self, payload):
        self._close_processing_overlay()
        self._running = False

        if not payload.get("ok"):
            notify(payload.get("msg", "Ocurrió un error"), 3)
            return

        r = payload["result"]
        notify("Análisis completado", 2)

    # Logs útiles para depurar
        try:
            print("DEBUG TAMIZAJE OUT KEYS:", list(r.keys()))
            print("DEBUG OUT DIAG:", r.get("diagnosis"))
            print("DEBUG OUT CONFIDENCE:", r.get("confidence"))
            print("DEBUG OUT PROBABILITIES:", r.get("probabilities"))
            print("DEBUG OUT PROBA(glaucoma):", r.get("proba"))
            f = r.get("features") or {}
            print("DEBUG OUT FEATS:", {k: f.get(k) for k in ["_confidence","_proba_glaucoma","_proba_normal"]})
        except Exception:
            pass

        figure_path   = r.get("figure_path") or ""
        eye_type      = r.get("eye_type") or ""
        isnt_dict     = r.get("isnt_measurements") or {}
        features      = r.get("features") or {}
        isnt_bar_path = r.get("isnt_bar_path") or ""
        diagnosis     = r.get("diagnosis") or "—"
        cumplimiento  = r.get("cumplimiento")  # Tómalo directo del return

    # pasa todo lo que el resultado trae sobre probabilidades
        ai_payload = {
            "diagnosis":     diagnosis,
            "confidence":    r.get("confidence"),       # prob. de la clase elegida (0..1)
            "probabilities": r.get("probabilities"),    # {"NORMAL": p0, "GLAUCOMA": p1}
            "proba":         r.get("proba"),            # prob. de glaucoma (compatibilidad)
            "features":      features,                  # para fallbacks y CSV
        }

        res = self.manager.get_screen("resultados_tamizaje")
        res.set_result(
        patient=self._patient,
        img_path=figure_path,
        ojo=eye_type,
        isnt=isnt_dict,
        ai=ai_payload,                 # <<--- AHORA SÍ
        isnt_bar_path=isnt_bar_path,
        cumplimiento=cumplimiento,
        doctor_name=getattr(self, "_usuario_actual", "")  # si manejas usuario
    )
        self.manager.current = "resultados_tamizaje"

    # ---------------- Navegación ----------------
    def volver(self):
        self._close_processing_overlay()
        self._running = False
        self.manager.current = "usuario_home"