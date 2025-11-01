from kivymd.uix.screen import MDScreen
from kivy.app import App
from kivy.clock import Clock
from kivymd.uix.snackbar import MDSnackbar, MDSnackbarText


class Pag_UsuarioScreen(MDScreen):
    def mostrar_mensaje(self, mensaje):
        """Reemplazo del toast (compatible con Windows)."""
        Clock.schedule_once(lambda *a: MDSnackbar(MDSnackbarText(text=mensaje)).open())

    def on_pre_enter(self, *a):
        app = App.get_running_app()
        user = getattr(app, "user_session", None)

        lbl = self.ids.get("lbl_titulo")
        if lbl:
            lbl.text = "USUARIO"

    def ir_nuevo_paciente(self):
        self.manager.current = "nuevo_paciente"

    def ir_buscar_paciente(self):
        self.manager.current = "buscar_paciente"

    def cerrar_sesion(self):
        app = App.get_running_app()
        app.user_session = None
        self.mostrar_mensaje("🔒 Sesión cerrada")
        self.manager.current = "rol"