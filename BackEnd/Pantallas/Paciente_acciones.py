from kivymd.uix.screen import MDScreen
from kivy.properties import NumericProperty, StringProperty
from datetime import datetime, date
from kivy.metrics import dp
from kivy.clock import Clock
from kivymd.uix.snackbar import MDSnackbar, MDSnackbarText


class PacienteAccionesScreen(MDScreen):
    # Datos que llegan a esta pantalla
    paciente_id = NumericProperty(0)
    paciente_nombre = StringProperty("")   # nombre(s) o nombre completo
    paciente_doc = StringProperty("")      # <<-- ESTA es la que tienes disponible
    paciente_edad = StringProperty("")
    paciente_familiar = StringProperty("")
    paciente_sexo = StringProperty("")

    # Layout responsivo (los usa el .kv)
    card_width = NumericProperty(dp(820))
    buttons_width = NumericProperty(dp(260))

    # -------- utilidades UI --------
    def _snack(self, text, secs=2):
        Clock.schedule_once(
            lambda *_: MDSnackbar(MDSnackbarText(text=text), duration=secs).open(), 0
        )

    # -------- layout responsivo --------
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

    # -------- acciones --------
    def ver_tomas_anteriores(self):
        try:
            scr = self.manager.get_screen("tomas_anteriores")
            scr.set_paciente({
                "documento": self.paciente_doc or "",
                "nombres": self.paciente_nombre or "",
                "apellidos": "",  # si tienes este dato, pásalo
            })
            self.manager.current = "tomas_anteriores"
        except Exception as e:
            self._snack(f"No se pudo abrir: {e}")

    def nueva_toma(self):
        """
        Navega a la pantalla de carga/analisis y le pasa el paciente seleccionado.
        Tolera distintos 'name' de la pantalla destino y ausencia de atributos.
        """
        # 1) Detectar el nombre real del screen de carga
        names = set(getattr(self.manager, "screen_names", []) or [])
        candidates = ["carga_imagen", "paciente_carga_imagen", "paciente_cargaimagen"]
        target_name = next((n for n in candidates if n in names), None)
        if not target_name:
            self._snack('No encuentro la pantalla de "carga_imagen". Revisa el name: en tu .kv', 4)
            print("Screens disponibles:", list(names))
            return

        # 2) Construir el dict del paciente de forma segura
        paciente = {
            "id": self.paciente_id,
            "documento": (self.paciente_doc or "").strip(),     # <<-- usamos tu propiedad real
            "nombres": (self.paciente_nombre or "").strip(),
            "apellidos": (getattr(self, "paciente_apellidos", "") or "").strip(),  # opcional
            "sexo": (self.paciente_sexo or "").strip(),
        }

        # 3) Pasar el paciente a la pantalla destino (que debe tener set_paciente)
        scr = self.manager.get_screen(target_name)
        if hasattr(scr, "set_paciente"):
            scr.set_paciente(paciente)  # acepta dict (y también (id, nombre) si dejaste compat)
        else:
            self._snack("La pantalla de carga no expone set_paciente(...)", 3)
            return

        # 4) Navegar
        self.manager.current = target_name

        # Aviso amable si no hay documento
        if not paciente["documento"]:
            self._snack("Este paciente no tiene documento cargado. Se pedirá antes de guardar.", 4)

    def volver(self):
        self.manager.current = "buscar_paciente"