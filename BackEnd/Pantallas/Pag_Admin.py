from kivymd.uix.screen import MDScreen
from kivy.app import App
from kivy.clock import Clock
from kivymd.uix.snackbar import MDSnackbar, MDSnackbarText


class Pag_AdminScreen(MDScreen):
    def mostrar_mensaje(self, mensaje):
        """Muestra un aviso visual tipo Snackbar (reemplazo de toast en Windows)."""
        Clock.schedule_once(lambda *a: MDSnackbar(MDSnackbarText(text=mensaje)).open())

    def ir_crear_usuario(self):
        self.manager.current = "crear_usuario"

    def ir_ver_bd(self):
        self.manager.current = "base_datos"

    def ir_ver_usuarios(self):
        self.manager.current = "ver_usuarios"

    def cerrar_sesion(self):
        app = App.get_running_app()
        app.user_session = None
        self.mostrar_mensaje("🔒 Sesión cerrada")
        # vuelve al selector de rol (o usa 'Inicio_Usuario' si prefieres el login directo)
        self.manager.current = "rol"