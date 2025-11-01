from kivymd.uix.screen import MDScreen
from BackEnd.CRUD import validar_inicio_usuario
from kivy.app import App
from kivy.clock import Clock
from kivymd.uix.snackbar import MDSnackbar, MDSnackbarText


class InicioUsuarioScreen(MDScreen):
    def mostrar_mensaje(self, mensaje):
        """Muestra un aviso visual tipo Snackbar (reemplazo de toast en Windows)."""
        Clock.schedule_once(lambda *a: MDSnackbar(MDSnackbarText(text=mensaje)).open())

    def iniciar_sesion_usuario(self):
        doc = self.ids.user_documento.text.strip()
        pwd = self.ids.user_contrasena.text

        if not doc or not pwd:
            self.ids.usuario_mensaje.text = "Por favor ingrese todos los campos"
            return

        ok, data = validar_inicio_usuario(doc, pwd)
        if ok:
            App.get_running_app().user_session = data  # guarda la sesión
            self.mostrar_mensaje(f"👋 Bienvenido {data['nombre']}")
            self.manager.current = "usuario_home"      # <-- ir a Home del usuario
        else:
            self.ids.usuario_mensaje.text = "Documento o contraseña incorrectos"