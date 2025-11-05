# BackEnd/Pantallas/Ver_Usuario.py

from kivymd.uix.screen import MDScreen
from kivymd.uix.button import MDButton, MDButtonText
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.label import MDLabel
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.modalview import ModalView
from kivy.uix.scrollview import ScrollView
from kivy.uix.image import Image
from kivy.uix.widget import Widget
from kivy.metrics import dp
from kivy.clock import Clock
from kivymd.uix.snackbar import MDSnackbar, MDSnackbarText

# ------- Imports de datos -------
try:
    from BackEnd.CRUD import listar_usuarios_tabla, listar_pacientes_de_usuario
except ImportError:
    from BackEnd.CRUD import listar_usuarios_tabla

    def listar_pacientes_de_usuario(user_id: int, limit: int = 200):
        return []


ROW_HEIGHT = 44  # alto de cada fila en la tabla principal


class Ver_UsuarioScreen(MDScreen):
    """Pantalla de listado de usuarios con acción para ver sus pacientes."""

    def _msg(self, texto: str):
        Clock.schedule_once(lambda *a: MDSnackbar(MDSnackbarText(text=texto)).open())

    def on_pre_enter(self, *args):
        Clock.schedule_once(self.cargar_tabla, 0)

    def _cell(self, text, col_w, align="center"):
        return MDLabel(
            text=str(text),
            halign=align,
            size_hint_x=col_w,
            shorten=True,
            shorten_from="right",
        )

    def cargar_tabla(self, *args):
        body = self.ids.table_body
        body.clear_widgets()
        row_w = body.width or dp(1100)

        datos = listar_usuarios_tabla()
        if not datos:
            fila = MDBoxLayout(
                orientation="horizontal",
                size_hint=(None, None),
                width=row_w,
                height=dp(ROW_HEIGHT),
                padding=(dp(12), 0),
                spacing=dp(10),
            )
            fila.add_widget(self._cell("-", .08))
            fila.add_widget(self._cell("Sin datos", .22))
            fila.add_widget(self._cell("", .40, "left"))
            fila.add_widget(self._cell("", .18))
            fila.add_widget(self._cell("", .12))
            body.add_widget(fila)
            return

        for idx, (uid, entrada, nombre, doc) in enumerate(datos, start=1):
            fecha_txt = (
                entrada.strftime("%d-%m-%Y %H:%M")
                if hasattr(entrada, "strftime")
                else str(entrada)
            )

            fila = MDBoxLayout(
                orientation="horizontal",
                size_hint=(None, None),
                width=row_w,
                height=dp(ROW_HEIGHT),
                padding=(dp(12), 0),
                spacing=dp(10),
            )

            fila.add_widget(self._cell(idx, .08))
            fila.add_widget(self._cell(fecha_txt, .22))
            fila.add_widget(self._cell(nombre, .40, "left"))
            fila.add_widget(self._cell(doc, .18))

            # Celda botón "Ver"
            celda_btn = AnchorLayout(size_hint_x=.12, anchor_x="center", anchor_y="center")

            btn = MDButton(
                style="filled",
                size_hint=(None, None),
                height=dp(36),
                theme_bg_color="Custom",
                md_bg_color=(0.18, 0.74, 0.53, 1),  # verde
            )
            btn.bind(on_release=lambda _b, user_id=uid, nombre=nombre: self.ver_pacientes(user_id, nombre))
            btn.add_widget(
                MDButtonText(
                    text="Ver",
                    theme_text_color="Custom",
                    text_color=(1, 1, 1, 1),
                )
            )
            celda_btn.add_widget(btn)
            fila.add_widget(celda_btn)

            body.add_widget(fila)

    # ---------- MINI MODAL: lista de pacientes del usuario ----------
    def ver_pacientes(self, user_id, nombre):
        """Abre un modal centrado con scroll interno y botón Cerrar azul."""
        try:
            pacientes = listar_pacientes_de_usuario(user_id)
        except Exception as e:
            self._msg(f"Error al cargar pacientes: {e}")
            return

        # Modal centrado con overlay oscuro
        modal = ModalView(size_hint=(None, None), size=(dp(760), dp(520)), auto_dismiss=True)
        modal.background_color = (0, 0, 0, 0.45)

        # Card contenedor
        root_box = MDBoxLayout(orientation="vertical", padding=dp(20), spacing=dp(12))
        root_box.md_bg_color = (1, 1, 1, 1)
        root_box.radius = [dp(18), dp(18), dp(18), dp(18)]
        root_box.size_hint = (None, None)
        root_box.size = (dp(760), dp(520))

        # Header con título y logo
        header = MDBoxLayout(orientation="horizontal", size_hint_y=None, height=dp(40))
        header.add_widget(Widget(size_hint_x=0.05))

        title = MDLabel(
            text=f"Pacientes de {nombre}",
            bold=True,
            halign="center",
            theme_text_color="Custom",
            text_color=(0.09, 0.34, 0.82, 1),
            font_size="18sp",
        )
        header.add_widget(title)
        header.add_widget(Widget())
        header.add_widget(Image(source="assets/logo_virgilio.png", size_hint=(None, None), size=(dp(140), dp(28))))
        root_box.add_widget(header)

        # Scroll para pacientes
        sv = ScrollView(do_scroll_x=False, bar_width=dp(6))
        body = MDBoxLayout(orientation="vertical", size_hint_y=None, height=0, padding=(dp(8), dp(6)), spacing=dp(8))
        sv.add_widget(body)
        root_box.add_widget(sv)

        if not pacientes:
            body.height = dp(40)
            body.add_widget(MDLabel(text="Sin pacientes registrados", halign="center"))
        else:
            for i, (pid, pnombre, pdoc) in enumerate(pacientes, start=1):
                fila = MDBoxLayout(orientation="horizontal", size_hint_y=None, height=dp(36), spacing=dp(12))
                fila.add_widget(MDLabel(text=str(i), halign="center", size_hint_x=0.10))
                fila.add_widget(MDLabel(text=str(pnombre or ""), halign="left", size_hint_x=0.55, shorten=True))
                fila.add_widget(MDLabel(text=str(pdoc or ""), halign="center", size_hint_x=0.35, shorten=True))
                body.add_widget(fila)
                body.height += dp(36) + dp(8)

        # --- BOTÓN CERRAR (centrado y visible) ---
        btn_close = MDButton(
            style="elevated",
            size_hint=(None, None),
            size=(dp(160), dp(46)),
            theme_bg_color="Custom",
            md_bg_color=(0.09, 0.34, 0.82, 1),   # 🔵 Azul #1756D0
            # md_bg_color=(0.18, 0.74, 0.53, 1), # 🟢 Verde si prefieres
            pos_hint={"center_x": 0.5},
            on_release=lambda *a: modal.dismiss(),
        )
        btn_close.add_widget(
            MDButtonText(
                text="Cerrar",
                theme_text_color="Custom",
                text_color=(1, 1, 1, 1),
            )
        )

        # Espaciador para separar un poco del scroll
        root_box.add_widget(Widget(size_hint_y=None, height=dp(8)))
        root_box.add_widget(btn_close)

        modal.add_widget(root_box)
        modal.open()