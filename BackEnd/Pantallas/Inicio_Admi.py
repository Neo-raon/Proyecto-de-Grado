from kivymd.uix.screen import MDScreen
from BackEnd.CRUD import validar_Inicio_admin
from kivymd.toast import toast

class InicioAdmiScreen(MDScreen):
    def iniciar_sesion(self):
        usuario = self.ids.admin_usuario.text
        contraseña = self.ids.admin_contraseña.text

        if usuario and contraseña:
            if validar_Inicio_admin(usuario, contraseña):
                toast("Acceso exitoso")
                # Aquí puedes redirigir a la pantalla de menú del admin
                self.manager.current = "pantalla_admin"
            else:
                self.ids.admin_mensaje.text = "Usuario o contraseña incorrectos"
        else:
            self.ids.admin_mensaje.text = "Por favor ingrese todos los campos"
