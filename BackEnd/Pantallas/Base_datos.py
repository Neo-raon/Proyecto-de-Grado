# BackEnd/Pantallas/Base_datos.py
from kivy.metrics import dp
from kivy.utils import get_color_from_hex
from kivy.clock import Clock

from kivymd.uix.screen import MDScreen
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.label import MDLabel
from kivymd.uix.button import MDButton, MDButtonText

# Mensajería simple (evita toast Android en Windows)
from kivy.clock import Clock as _Clock
from kivymd.uix.snackbar import MDSnackbar, MDSnackbarText
def notify(msg: str, seconds: float = 2.0):
    def _open(*_):
        MDSnackbar(MDSnackbarText(text=msg), duration=seconds).open()
    _Clock.schedule_once(_open, 0)

# Tu conexión MySQL
from BackEnd.conexion_mysql import conectar


class BaseDatosScreen(MDScreen):
    """
    Pantalla de visualización de pacientes registrados (ligera, sin MDDataTable).
    - Carga datos desde MySQL al entrar.
    - Permite filtrar (cliente).
    - Botón Eliminar por fila.
    Requiere en el KV:
      ids:
        tabla_box  -> contenedor donde dibujamos la "tabla"
        tabla_placeholder -> placeholder inicial (lo quitamos al renderizar)
        txt_buscar (opcional) -> si quieres bindear on_text
    """
    def __init__(self, **kw):
        super().__init__(**kw)
        self._rows_cache = []   # lista de dicts: {"id", "paciente", "diagnostico", "oftalmologo"}
        self._header_color = get_color_from_hex("#1D2635")
        Clock.schedule_once(self._first_build, 0)

    # ---------- primer render ----------
    def _first_build(self, *_):
        # Si quieres, dibuja cabecera vacía al inicio
        self._render([])

    # ---------- ciclo de vida ----------
    def on_pre_enter(self, *args):
        self.cargar_datos()

    # ---------- dibujar "tabla" ----------
    def _render(self, rows):
        box = self.ids.tabla_box
        placeholder = self.ids.get("tabla_placeholder")
        if placeholder in box.children:
            box.remove_widget(placeholder)

        # Limpia el contenedor
        box.clear_widgets()

        # Cabecera
        head = MDBoxLayout(
            orientation="horizontal",
            size_hint=(1, None),
            height=dp(44),
            padding=(dp(12), 0),
            spacing=dp(10),
        )
        def _h(text, x_hint, align="center"):
            return MDLabel(
                text=text, halign=align, bold=True, theme_text_color="Custom",
                text_color=self._header_color, size_hint_x=x_hint
            )
        head.add_widget(_h("ID", .10))
        head.add_widget(_h("Paciente", .32, "left"))
        head.add_widget(_h("Diagnóstico", .36, "left"))
        head.add_widget(_h("Oftalmólogo", .16, "left"))
        head.add_widget(_h("Acción", .06))
        box.add_widget(head)

        # Filas
        if not rows:
            empty = MDLabel(
                text="Sin datos",
                halign="center",
                size_hint=(1, None),
                height=dp(48),
                theme_text_color="Hint",
            )
            box.add_widget(empty)
            return

        for r in rows:
            fila = MDBoxLayout(
                orientation="horizontal",
                size_hint=(1, None),
                height=dp(44),
                padding=(dp(12), 0),
                spacing=dp(10),
            )

            def _c(text, x_hint, align="center"):
                return MDLabel(
                    text=str(text) if text is not None else "",
                    halign=align,
                    size_hint_x=x_hint,
                    shorten=True,
                    shorten_from="right",
                )

            fila.add_widget(_c(r.get("id", ""), .10))
            fila.add_widget(_c(r.get("paciente", ""), .32, "left"))
            fila.add_widget(_c(r.get("diagnostico", ""), .36, "left"))
            fila.add_widget(_c(r.get("oftalmologo", ""), .16, "left"))

            btn = MDButton(
                MDButtonText(text="Eliminar"),
                size_hint=(None, None),
                pos_hint={"center_y": .5},
            )
            btn.bind(on_release=lambda _b, _id=r.get("id"): self._delete_one(_id))
            cont_btn = MDBoxLayout(size_hint_x=.06)
            cont_btn.add_widget(btn)
            fila.add_widget(cont_btn)

            # Línea sutil
            from kivy.graphics import Color, Rectangle
            with fila.canvas.after:
                Color(0, 0, 0, .06)
                Rectangle(size=(self.width, 1), pos=fila.pos)

            box.add_widget(fila)

    # ---------- datos ----------
    def cargar_datos(self):
        try:
            conn = conectar()
            cur = conn.cursor()

            # Ajusta a tu esquema real
            cur.execute("""
                SELECT id, nombre_paciente, diagnostico, oftalmologo
                FROM pacientes
                ORDER BY id DESC
            """)
            rows = cur.fetchall()
            cur.close()
            conn.close()

            # Normaliza a dicts legibles
            norm = []
            for r in rows:
                # Ajusta índices a tus columnas reales
                _id, _pac, _diag, _oft = r
                norm.append({
                    "id": _id,
                    "paciente": "" if _pac is None else str(_pac),
                    "diagnostico": "" if _diag is None else str(_diag),
                    "oftalmologo": "" if _oft is None else str(_oft),
                })

            self._rows_cache = norm
            self._render(self._rows_cache)

        except Exception as e:
            notify(f"Error cargando datos: {e}", 3)

    def filtrar(self, texto):
        t = (texto or "").strip().lower()
        if not t:
            self._render(self._rows_cache)
            return

        def match(r):
            return any(
                t in (r.get(k, "") or "").lower()
                for k in ("paciente", "diagnostico", "oftalmologo")
            )
        self._render([r for r in self._rows_cache if match(r)])

    # ---------- eliminación ----------
    def _delete_one(self, row_id):
        if not row_id:
            return
        try:
            conn = conectar()
            cur = conn.cursor()
            cur.execute("DELETE FROM pacientes WHERE id=%s", (row_id,))
            conn.commit()
            cur.close()
            conn.close()
            notify(f"Eliminado ID {row_id}", 2)
            self.cargar_datos()
        except Exception as e:
            notify(f"Error al eliminar: {e}", 3)