from kivymd.uix.screen import MDScreen
from kivymd.uix.snackbar import MDSnackbar, MDSnackbarText

def _notify(msg: str, seconds: float = 2.0):
    try:
        MDSnackbar(MDSnackbarText(text=msg), duration=seconds).open()
    except Exception:
        pass


class Paciente_cargaimagenScreen(MDScreen):
    """
    Pantalla de carga de imagen. Debe recibir SIEMPRE un paciente como dict:
        {
            "id": <int|str>,
            "documento": <str>,   # REQUERIDO (NOT NULL en MySQL)
            "nombres": <str>,
            "apellidos": <str>
        }
    """

    _patient = {
        "id": None,
        "documento": "",
        "nombres": "",
        "apellidos": "",
        "sexo": "",
    }

    # --------- Ciclo de vida ----------
    def on_pre_enter(self, *args):
        # Refresca el encabezado con el nombre si existe el id "lbl_paciente" en el .kv
        try:
            if "lbl_paciente" in self.ids:
                nom = f"{(self._patient.get('nombres') or '').strip()} {(self._patient.get('apellidos') or '').strip()}".strip()
                self.ids.lbl_paciente.text = f"PACIENTE : {nom.upper()}" if nom else "PACIENTE :"
        except Exception:
            pass

    # --------- API pública ----------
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

        # Refresca encabezado si está montado
        try:
            if "lbl_paciente" in self.ids:
                nom = f"{self._patient['nombres']} {self._patient['apellidos']}".strip()
                self.ids.lbl_paciente.text = f"PACIENTE : {nom.upper()}" if nom else "PACIENTE :"
        except Exception:
            pass

    # --------- Acciones ----------
    def cargar_imagen(self):
        """
        Pasa el paciente a la pantalla de subir/analizar imagen.
        """
        # Validación temprana: documento es obligatorio
        if not self._patient.get("documento"):
            _notify("Selecciona un paciente válido (con documento) antes de continuar.", 3)
            return

        scr = self.manager.get_screen("carga_imagen")  # id en tu ScreenManager
        # Subir_ImagenScreen expone set_paciente(...)
        if hasattr(scr, "set_paciente"):
            scr.set_paciente(self._patient)
        self.manager.current = "carga_imagen"

    def regresar(self):
        self.manager.current = "usuario_home"