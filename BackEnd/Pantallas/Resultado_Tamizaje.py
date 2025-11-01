# BackEnd/Pantallas/Resultado_Tamizaje.py
from kivymd.uix.screen import MDScreen
from kivymd.uix.dialog import MDDialog
from kivymd.uix.textfield import MDTextField
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.button import MDButton, MDButtonText
from kivymd.uix.snackbar import MDSnackbar, MDSnackbarText
from kivy.clock import Clock


def notify(msg: str, seconds: float = 2.0):
    """Snackbar simple compatible con KivyMD v2."""
    def _open(*_):
        MDSnackbar(MDSnackbarText(text=msg), duration=seconds).open()
    Clock.schedule_once(_open, 0)


class Resultados_tamizajeScreen(MDScreen):
    """
    set_result(img_path, ojo, isnt, ai, isnt_bar_path="", cumplimiento=None)
    - img_path: ruta del PNG con 2 imágenes grandes
    - ojo: "derecho"/"izquierdo"
    - isnt: dict {'Inferior','Superior','Nasal','Temporal'}
    - ai: {'diagnosis': 'NORMAL'/'GLAUCOMA', 'proba': float|None}
    - isnt_bar_path: PNG con barras horizontales
    - cumplimiento: porcentaje (float)
    """

    _obs_dialog = None
    _obs_field: MDTextField | None = None

    def set_result(
        self,
        img_path: str,
        ojo: str,
        isnt: dict,
        ai: dict,
        isnt_bar_path: str = "",
        cumplimiento: float | None = None,
    ):
        ids = self.ids

        # Imagen grande (panel 2 fotos)
        try:
            ids.img_result.source = img_path or ""
            ids.img_result.reload()
        except Exception:
            pass

        # Diagnóstico IA
        diagnosis = (ai or {}).get("diagnosis", "—")
        ids.lbl_diag.text = f"Diagnóstico IA: {diagnosis}"

        # Valores ISNT (en columna)
        try:
            I = int(round(float(isnt.get("Inferior", 0))))
            S = int(round(float(isnt.get("Superior", 0))))
            N = int(round(float(isnt.get("Nasal", 0))))
            T = int(round(float(isnt.get("Temporal", 0))))
        except Exception:
            I = S = N = T = 0

        ids.lbl_isnt_vals.text = f"I: {I}\nS: {S}\nN: {N}\nT: {T}"

        # Gráfico de barras
        try:
            if isnt_bar_path:
                ids.img_barh.source = isnt_bar_path
                ids.img_barh.reload()
        except Exception:
            pass

        # Cumplimiento
        txt_c = "—"
        if isinstance(cumplimiento, (int, float)):
            txt_c = f"{float(cumplimiento):.1f}%"
        ids.lbl_cumpl.text = txt_c

    # ---------------- Botones ----------------
    def nuevo_analisis(self):
        # Abre cuadro para agregar observación del médico
        if self._obs_dialog is None:
            box = MDBoxLayout(orientation="vertical", spacing="12dp", padding="12dp")
            self._obs_field = MDTextField(
                hint_text="Escribe la observación del médico...",
                multiline=True,
                size_hint_y=None,
                height="160dp",
            )
            box.add_widget(self._obs_field)

            self._obs_dialog = MDDialog(
                title="Agregar observación",
                type="custom",
                content_cls=box,
                buttons=[
                    MDButton(
                        MDButtonText(text="Cancelar"),
                        on_release=lambda *_: self._obs_dialog.dismiss(),
                    ),
                    MDButton(
                        MDButtonText(text="Guardar"),
                        on_release=self._save_obs,
                    ),
                ],
            )
        if self._obs_field:
            self._obs_field.text = ""
        self._obs_dialog.open()

    def _save_obs(self, *_):
        text = (self._obs_field.text or "").strip() if self._obs_field else ""
        self._obs_dialog.dismiss()
        if text:
            notify("Observación guardada.", 2)
        else:
            notify("Observación vacía.", 2)

    def regresar(self):
        self.manager.current = "carga_imagen"