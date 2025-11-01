from kivymd.uix.screen import MDScreen
from kivy.properties import NumericProperty, StringProperty
from datetime import datetime, date
from kivy.metrics import dp
from kivy.clock import Clock
from kivymd.uix.snackbar import MDSnackbar, MDSnackbarText

class PacienteAccionesScreen(MDScreen):
    # Datos
    paciente_id = NumericProperty(0)
    paciente_nombre = StringProperty("")
    paciente_doc = StringProperty("")
    paciente_edad = StringProperty("")
    paciente_familiar = StringProperty("")

    # Layout responsivo (los usa el .kv)
    card_width = NumericProperty(dp(820))
    buttons_width = NumericProperty(dp(260))

    def _snack(self, text, secs=2):
        Clock.schedule_once(lambda *_: MDSnackbar(MDSnackbarText(text=text), duration=secs).open(), 0)

    def on_kv_post(self, base_widget):
        self._reflow()

    def on_size(self, *args):
        self._reflow()

    def _reflow(self, *args):
        try:
            area_w = self.ids.area.width
        except Exception:
            area_w = self.width
        target = area_w * 0.66
        min_w, max_w = dp(680), dp(1024)
        self.card_width = max(min_w, min(max_w, target))
        inner = self.card_width - dp(64) - dp(16)
        bw = inner / 2.0
        self.buttons_width = max(dp(180), min(dp(340), bw))

    @staticmethod
    def edad_desde_fecha(fecha_str: str) -> int | None:
        if not fecha_str:
            return None
        for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d"):
            try:
                n = datetime.strptime(fecha_str, fmt).date()
                hoy = date.today()
                return hoy.year - n.year - ((hoy.month, hoy.day) < (n.month, n.day))
            except ValueError:
                continue
        return None

    # ----- acciones -----
    def ver_tomas_anteriores(self):
        # Si luego navegas a otra screen, cámbialo aquí:
        self._snack(f"Tomas anteriores - ID {self.paciente_id}")

    def nueva_toma(self):
        scr = self.manager.get_screen("paciente_cargaimagen")
        scr.set_paciente(self.paciente_id, self.paciente_nombre)
        self.manager.current = "paciente_cargaimagen"

    def volver(self):
        self.manager.current = "buscar_paciente"