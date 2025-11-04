from __future__ import annotations
from typing import List, Dict, Any, Set

from kivy.metrics import dp
from kivy.clock import Clock
from kivy.utils import get_color_from_hex

from kivymd.uix.screen import MDScreen
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.label import MDLabel
from kivymd.uix.selectioncontrol import MDCheckbox

# Snackbar simple
from kivy.clock import Clock as _Clock
from kivymd.uix.snackbar import MDSnackbar, MDSnackbarText
def notify(msg: str, seconds: float = 2.0):
    def _open(*_):
        MDSnackbar(MDSnackbarText(text=msg), duration=seconds).open()
    _Clock.schedule_once(_open, 0)

# Conexión MySQL (tu módulo)
from BackEnd.conexion_mysql import conectar


class BaseDatosScreen(MDScreen):
    """
    Listado de pacientes con selección múltiple.
    Columnas: [ ]  #  Paciente  Documento  Doctor
    Borrado en cascada: elimina tamizajes (y sus observaciones por FK) y luego pacientes.
    """
    def __init__(self, **kw):
        super().__init__(**kw)
        self._rows_cache: List[Dict[str, Any]] = []
        self._selected_ids: Set[int] = set()
        self._header_color = get_color_from_hex("#1D2635")
        Clock.schedule_once(self._first_build, 0)

    # -------- navegación (botón Regresar) --------
    def volver_admin(self):
        try:
            if self.manager and self.manager.has_screen("pantalla_admin"):
                self.manager.current = "pantalla_admin"
            else:
                notify("No encontré la pantalla 'pantalla_admin'.", 3)
        except Exception as e:
            notify(f"No se pudo regresar: {e}", 3)

    # -------- primer render --------
    def _first_build(self, *_):
        self._render([])

    # -------- ciclo de vida --------
    def on_pre_enter(self, *args):
        self.cargar_datos()

    # ==================== DATOS ====================
    def cargar_datos(self):
        try:
            conn, cur = conectar()
            if not conn:
                raise RuntimeError("Sin conexión a base de datos")

            cur.execute("""
                SELECT p.id,
                       CONCAT(COALESCE(p.nombres,''),' ',COALESCE(p.apellidos,'')) AS paciente,
                       COALESCE(p.documento,'') AS documento,
                       CONCAT(COALESCE(u.nombres,''),' ',COALESCE(u.apellidos,'')) AS doctor
                FROM pacientes p
                LEFT JOIN usuarios u ON u.id = p.usuario_id
                ORDER BY p.id ASC
            """)
            rows = cur.fetchall()
            cols = [d[0] for d in cur.description]
            cur.close(); conn.close()

            base = [dict(zip(cols, r)) for r in rows]
            norm: List[Dict[str, Any]] = []
            for idx, r in enumerate(base, start=1):
                norm.append({
                    "real_id": int(r.get("id") or 0),
                    "display_idx": idx,
                    "paciente": (r.get("paciente") or "").strip(),
                    "documento": (r.get("documento") or "").strip(),
                    "doctor": (r.get("doctor") or "").strip(),
                })

            self._rows_cache = norm
            self._selected_ids.clear()
            self._render(self._rows_cache)

        except Exception as e:
            notify(f"Error cargando datos: {e}", 3)

    # ==================== RENDER ====================
    # -------------------- render --------------------
    def _render(self, rows):
        box = self.ids.tabla_box
        placeholder = self.ids.get("tabla_placeholder")
        if placeholder in box.children:
            box.remove_widget(placeholder)
        box.clear_widgets()

        # ---- medidas consistentes y compactas ----
        ROW_H   = dp(40)      # altura filas/encabezado (antes 44/46)
        PADX    = dp(6)       # padding horizontal
        GAP     = dp(8)       # separación entre celdas
        CB_W    = dp(34)      # ancho columna de checkbox
        NUM_X   = .10
        PAC_X   = .45
        DOC_X   = .22
        DOC2_X  = .23

        def _hdr(text, x_hint, align="left"):
            lab = MDLabel(
                text=text,
                bold=True,
                theme_text_color="Primary",
                halign=align,
                valign="middle",
                size_hint_x=x_hint,
            )
            # centra verticalmente el texto
            lab.bind(size=lambda inst, *_: setattr(inst, "text_size", inst.size))
            return lab

        def _cell(text, x_hint, align="left"):
            lab = MDLabel(
                text=str(text) if text is not None else "",
                halign=align,
                valign="middle",
                size_hint_x=x_hint,
                shorten=True,
                shorten_from="right",
            )
            lab.bind(size=lambda inst, *_: setattr(inst, "text_size", inst.size))
            return lab

        # ---- encabezado ----
        head = MDBoxLayout(
            orientation="horizontal",
            size_hint=(1, None),
            height=ROW_H,
            padding=(PADX, 0),
            spacing=GAP,
        )
        # espacio para la columna de checkbox
        spacer = MDLabel(size_hint_x=None, width=CB_W)
        head.add_widget(spacer)
        head.add_widget(_hdr("#", NUM_X, "left"))
        head.add_widget(_hdr("Paciente", PAC_X, "left"))
        head.add_widget(_hdr("Documento", DOC_X, "left"))
        head.add_widget(_hdr("Doctor", DOC2_X, "left"))
        box.add_widget(head)

        if not rows:
            box.add_widget(
                MDLabel(
                    text="Sin datos",
                    halign="center",
                    size_hint=(1, None),
                    height=dp(44),
                    theme_text_color="Hint",
                )
            )
            return

        # ---- filas ----
        for r in rows:
            fila = MDBoxLayout(
                orientation="horizontal",
                size_hint=(1, None),
                height=ROW_H,
                padding=(PADX, 0),
                spacing=GAP,
            )

            cb = MDCheckbox(
                size_hint=(None, None),
                size=(dp(20), dp(20)),
                pos_hint={"center_y": 0.5},
            )
            real_id = r["real_id"]
            cb.active = real_id in self._selected_ids

            def _on_active(cb_obj, value, _id=real_id):
                if value:
                    self._selected_ids.add(_id)
                else:
                    self._selected_ids.discard(_id)

            cb.bind(active=_on_active)
            # contenedor fijo para alinear con el encabezado
            cb_box = MDBoxLayout(size_hint_x=None, width=CB_W)
            cb_box.add_widget(cb)
            fila.add_widget(cb_box)

            fila.add_widget(_cell(r["display_idx"], NUM_X, "left"))
            fila.add_widget(_cell(r["paciente"], PAC_X, "left"))
            fila.add_widget(_cell(r["documento"], DOC_X, "left"))
            fila.add_widget(_cell(r["doctor"], DOC2_X, "left"))

            box.add_widget(fila)

    # ==================== FILTRO ====================
    def filtrar(self, texto: str):
        t = (texto or "").strip().lower()
        if not t:
            self._render(self._rows_cache)
            return
        def match(r):
            return (t in (r["paciente"] or "").lower()) or (t in (r["documento"] or "").lower())
        self._render([r for r in self._rows_cache if match(r)])

    # ==================== ELIMINACIÓN ====================
    def eliminar_seleccionados(self):
        if not self._selected_ids:
            notify("Selecciona al menos un paciente.", 2)
            return
        try:
            conn, cur = conectar()
            if not conn:
                raise RuntimeError("Sin conexión a base de datos")

            ids = list(self._selected_ids)

            # Documentos de esos pacientes
            q_docs = "SELECT documento FROM pacientes WHERE id IN (%s)" % (
                ",".join(["%s"] * len(ids))
            )
            cur.execute(q_docs, ids)
            documentos = [row[0] for row in cur.fetchall() if row and row[0]]

            # Borra tamizajes (observaciones caen por FK)
            if documentos:
                q_del_t = "DELETE FROM tamizajes WHERE documento IN (%s)" % (
                    ",".join(["%s"] * len(documentos))
                )
                cur.execute(q_del_t, documentos)

            # Borra pacientes
            q_del_p = "DELETE FROM pacientes WHERE id IN (%s)" % (
                ",".join(["%s"] * len(ids))
            )
            cur.execute(q_del_p, ids)

            conn.commit()
            cur.close(); conn.close()

            notify(f"Eliminados {len(ids)} paciente(s).", 2)
            self._selected_ids.clear()
            self.cargar_datos()  # renumera y refresca

        except Exception as e:
            notify(f"Error al eliminar: {e}", 3)