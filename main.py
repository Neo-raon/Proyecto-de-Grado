from kivy.config import Config
Config.set('graphics', 'width', '1024')
Config.set('graphics', 'height', '600')
# pantalla completa:
# Config.set('graphics', 'fullscreen', 'auto')

from kivy.lang import Builder
from kivy.uix.screenmanager import ScreenManager, Screen

import sys, types
from kivymd.uix.snackbar import MDSnackbar, MDSnackbarText
# Crea un módulo falso 'kivymd.toast' que usa MDSnackbar
m = types.ModuleType("kivymd.toast")
def toast(text):
    try:
        snack = MDSnackbar(MDSnackbarText(text=text), duration=2)
        snack.open()
    except Exception as e:
        print("No se pudo mostrar Snackbar:", e)
        print(text)

m.toast = toast
sys.modules["kivymd.toast"] = m

from kivymd.app import MDApp

from BackEnd.Pantallas.Inicio_Admi import InicioAdmiScreen
from BackEnd.Pantallas.Pag_Admin import Pag_AdminScreen
from BackEnd.Pantallas.Crear_Usuario import Crear_UsuarioScreen
from BackEnd.Pantallas.Ver_Usuario import Ver_UsuarioScreen
from BackEnd.Pantallas.Inicio_Usuario import InicioUsuarioScreen
from BackEnd.Pantallas.Pag_Usuario import Pag_UsuarioScreen
from BackEnd.Pantallas.Nuevo_Paciente import Nuevo_PacienteScreen
from BackEnd.Pantallas.Paciente_cargaimagen import Paciente_cargaimagenScreen
from BackEnd.Pantallas.Buscar_Paciente import Buscar_PacienteScreen
from BackEnd.Pantallas.Subir_Imagen import Subir_ImagenScreen
from BackEnd.Pantallas.Resultado_Tamizaje import Resultados_tamizajeScreen
from BackEnd.Pantallas.Base_datos import BaseDatosScreen
from BackEnd.Pantallas.Paciente_acciones import PacienteAccionesScreen

class RolScreen(Screen):
    pass

class MiApp(MDApp):
    def build(self):
        Builder.load_file("FrontEnd/InicioRol.kv")
        Builder.load_file("FrontEnd/Inicio_Admi.kv")
        Builder.load_file("FrontEnd/Pag_Admin.kv")
        Builder.load_file("FrontEnd/Crear_Usuario.kv")
        Builder.load_file("FrontEnd/Ver_Usuario.kv")
        Builder.load_file("FrontEnd/Inicio_Usuario.kv")
        Builder.load_file("FrontEnd/Pag_Usuario.kv")
        Builder.load_file("FrontEnd/Nuevo_Paciente.kv")
        Builder.load_file("FrontEnd/Paciente_cargaimagen.kv")
        Builder.load_file("FrontEnd/Buscar_Paciente.kv")
        Builder.load_file("FrontEnd/Subir_imagen.kv")
        Builder.load_file("FrontEnd/Resultado_Tamizaje.kv")
        Builder.load_file("FrontEnd/Base_datos.kv")
        Builder.load_file("FrontEnd/Paciente_acciones.kv")

  

        sm = ScreenManager()
        sm.add_widget(RolScreen(name="rol"))
        sm.add_widget(InicioAdmiScreen(name="Inicio_Admi"))
        sm.add_widget(Pag_AdminScreen(name="pantalla_admin"))
        sm.add_widget(Crear_UsuarioScreen(name="crear_usuario"))
        sm.add_widget(Ver_UsuarioScreen(name="ver_usuarios"))
        sm.add_widget(InicioUsuarioScreen(name="Inicio_Usuario"))
        sm.add_widget(Pag_UsuarioScreen(name="usuario_home"))
        sm.add_widget(Nuevo_PacienteScreen(name="nuevo_paciente"))
        sm.add_widget(Paciente_cargaimagenScreen(name="paciente_cargaimagen"))
        sm.add_widget(Buscar_PacienteScreen(name="buscar_paciente"))
        sm.add_widget(Subir_ImagenScreen(name="carga_imagen"))
        sm.add_widget(Resultados_tamizajeScreen(name="resultados_tamizaje"))
        sm.add_widget(BaseDatosScreen(name="base_datos"))
        sm.add_widget(PacienteAccionesScreen(name="paciente_acciones"))


        return sm

if __name__ == '__main__':
    MiApp().run()
