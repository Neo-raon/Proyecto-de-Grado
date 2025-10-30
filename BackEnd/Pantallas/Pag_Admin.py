from kivymd.uix.screen import MDScreen
from kivymd.toast import toast
from kivy.app import App

class Pag_AdminScreen(MDScreen):
    def ir_crear_usuario(self):
        self.manager.current = "crear_usuario"

    def ir_ver_bd(self):
        self.manager.current = "base_datos"

    def ir_ver_usuarios(self):
        self.manager.current = "ver_usuarios"

    def cerrar_sesion(self):
        app = App.get_running_app()
        app.user_session = None
        toast("Sesión cerrada")
        # vuelve al selector de rol (o usa 'Inicio_Usuario' si prefieres el login directo)
        self.manager.current = "rol"