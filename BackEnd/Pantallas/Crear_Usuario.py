from kivymd.uix.screen import MDScreen
from kivy.clock import Clock
from kivymd.uix.snackbar import MDSnackbar, MDSnackbarText
from BackEnd.CRUD import crear_usuario_db
import re

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

class Crear_UsuarioScreen(MDScreen):  # usa el mismo nombre que en tu KV
    def mostrar_mensaje(self, mensaje):
        """Reemplazo del toast con Snackbar (compatible con Windows)."""
        Clock.schedule_once(lambda *a: MDSnackbar(MDSnackbarText(text=mensaje)).open())

    def limpiar(self):
        i = self.ids
        i.txt_nombres.text = ""
        i.txt_apellidos.text = ""
        i.txt_email.text = ""
        i.txt_documento.text = ""
        i.txt_password.text = ""
        i.txt_confirm.text = ""
        i.sp_especialidad.text = "Seleccione su especialidad"

    def _volver_admin(self, *_):
        self.manager.current = "pantalla_admin"

    def crear_usuario(self):
        i = self.ids
        nombres = i.txt_nombres.text.strip()
        apellidos = i.txt_apellidos.text.strip()
        email = i.txt_email.text.strip()
        documento = i.txt_documento.text.strip()
        especialidad = i.sp_especialidad.text.strip()
        pwd = i.txt_password.text
        confirm = i.txt_confirm.text

        # Validaciones mínimas
        if not all([nombres, apellidos, email, documento, pwd, confirm]) or especialidad.startswith("Seleccione"):
            self.mostrar_mensaje("⚠️ Completa todos los campos.")
            return
        if not EMAIL_RE.match(email):
            self.mostrar_mensaje("📧 Email no válido.")
            return
        if pwd != confirm:
            self.mostrar_mensaje("🔑 Las contraseñas no coinciden.")
            return
        if not documento.isdigit():
            self.mostrar_mensaje("🧾 El documento debe ser numérico.")
            return

        ok, msg = crear_usuario_db(nombres, apellidos, email, documento, especialidad, pwd)
        if ok:
            self.limpiar()
            self.mostrar_mensaje("✅ Usuario creado correctamente.")
            Clock.schedule_once(self._volver_admin, 1.0)
        else:
            self.mostrar_mensaje(msg or "❌ No se pudo crear el usuario.")
    
    def regresar(self):
        self.manager.current = "pantalla_admin"