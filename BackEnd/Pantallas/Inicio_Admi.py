from kivymd.uix.screen import MDScreen
from BackEnd.CRUD import validar_Inicio_admin
from kivy.clock import Clock
from kivymd.uix.snackbar import MDSnackbar, MDSnackbarText


class InicioAdmiScreen(MDScreen):
    def mostrar_mensaje(self, mensaje):
        """Muestra un aviso tipo Snackbar (reemplazo de toast en Windows)."""
        Clock.schedule_once(lambda *a: MDSnackbar(MDSnackbarText(text=mensaje)).open())

    def iniciar_sesion(self):
        usuario = self.ids.admin_usuario.text
        contraseña = self.ids.admin_contraseña.text

        if usuario and contraseña:
            if validar_Inicio_admin(usuario, contraseña):
                self.mostrar_mensaje("✅ Acceso exitoso")
                self.manager.current = "pantalla_admin"
            else:
                self.ids.admin_mensaje.text = "Usuario o contraseña incorrectos"
        else:
            self.ids.admin_mensaje.text = "Por favor ingrese todos los campos"