from kivymd.uix.screen import MDScreen
from kivy.app import App
from kivymd.toast import toast

class Pag_UsuarioScreen(MDScreen):
    def on_pre_enter(self, *a):
        # Toma el usuario si existe
        app = App.get_running_app()
        user = getattr(app, "user_session", None)

        # Actualiza el título SOLO si el id existe (evita el KeyError)
        lbl = self.ids.get("lbl_titulo")
        if lbl:
            # Si quisieras personalizar: f"USUARIO — {user['nombre']}" si tienes ese dato
            lbl.text = "USUARIO"

    def ir_nuevo_paciente(self):
        self.manager.current = "nuevo_paciente"

    def ir_buscar_paciente(self):
        self.manager.current = "buscar_paciente"

    def cerrar_sesion(self):
        app = App.get_running_app()
        app.user_session = None
        toast("Sesión cerrada")
        self.manager.current = "rol"   # Asegúrate de que exista una Screen con name="rol"