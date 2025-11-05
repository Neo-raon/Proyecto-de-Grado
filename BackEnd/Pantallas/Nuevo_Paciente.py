from kivymd.uix.screen import MDScreen
from kivy.app import App
from kivy.clock import Clock
from kivymd.uix.snackbar import MDSnackbar, MDSnackbarText
from BackEnd.CRUD import crear_paciente

class Nuevo_PacienteScreen(MDScreen):
    def mostrar_mensaje(self, mensaje):
        # Reemplazo del toast compatible con Windows
        Clock.schedule_once(lambda *a: MDSnackbar(MDSnackbarText(text=mensaje)).open())

    def crear_paciente(self):
        ids = self.ids
        nombres   = ids.np_nombres.text.strip()
        apellidos = ids.np_apellidos.text.strip()
        email     = ids.np_email.text.strip()
        telefono  = ids.np_telefono.text.strip()
        documento = ids.np_documento.text.strip()
        edad      = ids.np_edad.text.strip()
        sexo      = ids.np_sexo.text if ids.np_sexo.text != "Seleccione sexo" else ""
        familiar  = ids.np_familiar.text.strip()

        # --- Validación mínima ---
        if not (nombres and apellidos and documento and sexo):
            ids.np_msg.text = "Complete nombres, apellidos, documento y sexo."
            return
        if edad and not edad.isdigit():
            ids.np_msg.text = "Edad debe ser numérica."
            return

        # --- Usuario en sesión ---
        app = App.get_running_app()
        user = getattr(app, "user_session", None)
        if not user:
            ids.np_msg.text = "No hay sesión de usuario."
            return
        usuario_id = user.get("id")

        # --- Datos a guardar ---
        data = {
            "nombres": nombres,
            "apellidos": apellidos,
            "email": email or None,
            "telefono": telefono or None,
            "documento": documento,
            "edad": int(edad) if edad else None,
            "sexo": sexo,
            "nombre_familiar": familiar or None,
        }

        ok, paciente_id, msg = crear_paciente(data, usuario_id)
        if ok:
            self.mostrar_mensaje("Paciente creado correctamente")

            # --- Limpiar formulario ---
            ids.np_nombres.text = ""
            ids.np_apellidos.text = ""
            ids.np_email.text = ""
            ids.np_telefono.text = ""
            ids.np_documento.text = ""
            ids.np_edad.text = ""
            ids.np_sexo.text = "Seleccione sexo"
            ids.np_familiar.text = ""
            ids.np_msg.text = ""

            # --- Redirigir a la pantalla de carga de imagen ---
            # IMPORTANTE: pasar documento, nombres y apellidos por separado
            scr = app.root.get_screen("paciente_cargaimagen")
            scr.set_paciente(
                paciente_id,
                nombres,                     # nombre(s)
                apellidos=apellidos,
                documento=documento,
                sexo=sexo
            )
            self.manager.current = "paciente_cargaimagen"
        else:
            ids.np_msg.text = msg or "No se pudo crear el paciente."

    def regresar(self):
        self.manager.current = "usuario_home"