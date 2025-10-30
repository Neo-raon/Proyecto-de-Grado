from kivymd.uix.screen import MDScreen

class Paciente_cargaimagenScreen(MDScreen):
    """
    Pantalla de carga de imagen. Muestra "PACIENTE : <NOMBRE>" en la barra superior.
    Usa set_paciente(...) ANTES de navegar a esta pantalla.
    """
    paciente_id = None
    paciente_nombre = ""

    def on_pre_enter(self, *args):
        # Refresca el encabezado por si ya hay datos seteados
        if "lbl_paciente" in self.ids:
            nombre = (self.paciente_nombre or "").strip()
            self.ids.lbl_paciente.text = f"PACIENTE : {nombre.upper()}" if nombre else "PACIENTE :"

    def set_paciente(self, paciente_id, nombre):
        """Llamar SIEMPRE antes de cambiar a esta pantalla."""
        self.paciente_id = paciente_id
        self.paciente_nombre = nombre or ""
        if "lbl_paciente" in self.ids:
            self.ids.lbl_paciente.text = f"PACIENTE : {self.paciente_nombre.upper()}"

    # Acciones
    def cargar_imagen(self):
        self.manager.current = "carga_imagen"

    def regresar(self):
        # Si prefieres volver a 'paciente_acciones', cambia aquí
        self.manager.current = "usuario_home"