# BackEnd/Pantallas/Buscar_Paciente.py
from kivymd.uix.screen import MDScreen
from kivy.properties import BooleanProperty
from kivy.metrics import dp

# Reemplazos M3 (antes: OneLineRightIconListItem, IconRightWidget)
from kivymd.uix.list import (
    MDListItem,
    MDListItemHeadlineText,
    MDListItemTrailingIcon,
)

from BackEnd.CRUD import buscar_pacientes, obtener_paciente_por_id


class Buscar_PacienteScreen(MDScreen):
    mostrar_resultados = BooleanProperty(False)

    def on_pre_enter(self, *args):
        if "txt_buscar" in self.ids:
            self.ids.txt_buscar.text = ""
        self._clear_list()

    # --- helpers UI
    def _clear_list(self):
        self.ids.lista_pacientes.clear_widgets()
        self.mostrar_resultados = False

    # --- eventos
    def on_text_change(self, text: str):
        q = (text or "").strip()
        if q.isdigit():
            if len(q) >= 3:
                self._buscar(q)
            else:
                self._clear_list()
            return

        if len(q) >= 2:
            self._buscar(q)
        else:
            self._clear_list()

    def buscar_btn(self):
        self._buscar(self.ids.txt_buscar.text)

    # --- búsqueda y render
    def _buscar(self, q: str):
        q = (q or "").strip()
        if not q:
            self._clear_list()
            return

        filas = buscar_pacientes(q, limit=50)
        lista = self.ids.lista_pacientes
        lista.clear_widgets()

        if not filas:
            from kivymd.uix.label import MDLabel
            lista.add_widget(
                MDLabel(
                    text="Sin resultados",
                    halign="center",
                    theme_text_color="Hint",
                    size_hint_y=None,
                    height=dp(48),
                )
            )
            self.mostrar_resultados = True
            return

        for pid, nombre, doc in filas:
            # Item M3
            item = MDListItem(
                on_release=lambda *_a, _pid=pid, _n=nombre, _d=doc: self._ir_detalle(_pid, _n, _d),
                theme_line_color="Custom",
            )
            # Texto principal
            item.add_widget(
                MDListItemHeadlineText(text=f"{nombre}  •  {doc}")
            )
            # Icono a la derecha (chevron)
            item.add_widget(
                MDListItemTrailingIcon(icon="chevron-right")
            )

            lista.add_widget(item)

        self.mostrar_resultados = True

    def _ir_detalle(self, paciente_id: int, nombre: str, doc: str):
        """
        Navega a paciente_acciones y pasa:
        - nombre, documento
        - edad (si existe)
        - familiar (nombre_familiar si existe)
        """
        scr = self.manager.get_screen("paciente_acciones")

        # básicos
        scr.paciente_id = paciente_id
        scr.paciente_nombre = nombre
        scr.paciente_doc = doc

        # detalles desde tu CRUD
        edad_txt = "—"
        fam_txt = "—"

        det = obtener_paciente_por_id(paciente_id) or {}
        # det: {"id","nombres","apellidos","documento","email","telefono","edad","sexo","nombre_familiar","creado_en"}

        # documento (si quieres sobreescribir con el de BD)
        doc_db = det.get("documento")
        if doc_db:
            scr.paciente_doc = str(doc_db)

        # edad
        if det.get("edad") is not None:
            try:
                edad_txt = f"{int(det['edad'])} años"
            except Exception:
                edad_txt = str(det["edad"])

        # familiar
        fam_db = det.get("nombre_familiar")
        if fam_db:
            fam_txt = str(fam_db)

        scr.paciente_edad = edad_txt
        scr.paciente_familiar = fam_txt

        # navegar
        self.manager.current = "paciente_acciones"

    def regresar(self):
        self.manager.current = "usuario_home"