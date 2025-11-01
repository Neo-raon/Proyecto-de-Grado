from kivymd.uix.screen import MDScreen
from kivymd.uix.button import MDButton, MDButtonText
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.label import MDLabel
from kivy.uix.anchorlayout import AnchorLayout
from kivy.metrics import dp
from kivy.clock import Clock
from kivymd.uix.snackbar import MDSnackbar, MDSnackbarText

from BackEnd.CRUD import listar_usuarios_tabla

ROW_HEIGHT = 44  # alto de cada fila


class Ver_UsuarioScreen(MDScreen):
    # -------- util: reemplazo de toast --------
    def _msg(self, texto: str):
        Clock.schedule_once(lambda *a: MDSnackbar(MDSnackbarText(text=texto)).open())

    def on_pre_enter(self, *args):
        # Espera a que el layout calcule tamaños para tener el width correcto
        Clock.schedule_once(self.cargar_tabla, 0)

    # Helper para crear celdas consistentes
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

        # Mismo ancho que la cabecera (en el KV el table_body tiene width: dp(1100))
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
            fecha_txt = entrada.strftime("%d-%m-%Y %H:%M") if hasattr(entrada, "strftime") else str(entrada)

            fila = MDBoxLayout(
                orientation="horizontal",
                size_hint=(None, None),     # <- ancho fijo
                width=row_w,
                height=dp(ROW_HEIGHT),
                padding=(dp(12), 0),
                spacing=dp(10),
            )

            # Usa EXACTAMENTE los mismos size_hint_x que la cabecera
            fila.add_widget(self._cell(idx, .08))
            fila.add_widget(self._cell(fecha_txt, .22))
            fila.add_widget(self._cell(nombre, .40, "left"))
            fila.add_widget(self._cell(doc, .18))

            # Celda de acción centrada (.12)
            celda_btn = AnchorLayout(size_hint_x=.12, anchor_x="center", anchor_y="center")

            btn = MDButton(
                style="filled",                # reemplaza MDRaisedButton
                size_hint=(None, None),
                height=dp(36),
                # Si quieres color verde personalizado:
                theme_bg_color="Custom",
                md_bg_color=(0.18, 0.74, 0.53, 1),
            )
            btn.bind(on_release=lambda _b, user_id=uid: self.ver_pacientes(user_id))
            btn.add_widget(MDButtonText(
                text="Ver",
                # Texto en blanco
                theme_text_color="Custom",
                text_color=(1, 1, 1, 1),
            ))

            celda_btn.add_widget(btn)
            fila.add_widget(celda_btn)

            # (Opcional) línea separadora sutil bajo cada fila
            with fila.canvas.after:
                from kivy.graphics import Color, Rectangle
                Color(0, 0, 0, .06)
                Rectangle(size=(row_w, 1), pos=(fila.x, fila.y))

            body.add_widget(fila)

    def ver_pacientes(self, user_id):
        self._msg(f"Pacientes de usuario #{user_id} (pendiente)")