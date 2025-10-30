from kivy.metrics import dp
from kivy.utils import get_color_from_hex
from kivy.clock import Clock
from kivymd.uix.datatables import MDDataTable
from kivymd.uix.screen import MDScreen
from kivymd.toast import toast

# Importa tu conexión y CRUD existentes
# Ajusta los nombres si difieren en tu proyecto
from BackEnd.conexion_mysql import conectar

class BaseDatosScreen(MDScreen):
    """
    Pantalla de visualización de pacientes registrados.
    - Carga datos desde MySQL al entrar.
    - Permite filtrar (cliente) y eliminar filas seleccionadas.
    """
    def __init__(self, **kw):
        super().__init__(**kw)
        self.tabla = None
        self._rows_cache = []   # cache original para filtrar
        self._id_index = 0      # índice de la columna ID en self.tabla

        # Colores por si los necesitas en Py
        self.COLOR_HEADER = get_color_from_hex("#1D2635")

        # Crea la tabla un frame después de montar el KV
        Clock.schedule_once(self._build_table, 0)

    # ---------- Construcción de la tabla ----------
    def _build_table(self, *_):
        if self.tabla:
            return

        # Columnas (incluye ID para poder eliminar con seguridad)
        columnas = [
            ("ID", dp(70)),
            ("Paciente", dp(300)),
            ("Diagnóstico", dp(360)),
            ("Oftalmólogo", dp(260)),
        ]

        self.tabla = MDDataTable(
            check=True,
            use_pagination=True,
            rows_num=10,
            column_data=columnas,
            row_data=[],
            elevation=0,
            background_color_header=(1,1,1,1),
            background_color_selected_cell=get_color_from_hex("#E9F4FF"),
        )

        # Inserta la tabla en el contenedor
        tabla_box = self.ids.tabla_box
        tabla_placeholder = self.ids.tabla_placeholder
        tabla_box.remove_widget(tabla_placeholder)
        tabla_box.add_widget(self.tabla)

    # ---------- Ciclo de vida ----------
    def on_pre_enter(self, *args):
        # Carga/Refresca datos cada vez que entras
        self.cargar_datos()

    # ---------- Cargar datos desde MySQL ----------
    def cargar_datos(self):
        try:
            cur = conectar.cursor()

            # Ajusta el nombre de tabla/columnas a tu esquema real
            # Supuesto: tabla 'pacientes' con id, nombre, diagnostico, oftalmologo
            cur.execute("""
                SELECT id, nombre_paciente, diagnostico, oftalmologo
                FROM pacientes
                ORDER BY id DESC
            """)
            rows = cur.fetchall()
            cur.close()
            conn.close()

            # Guarda cache y pinta
            self._rows_cache = [tuple(map(lambda x: "" if x is None else str(x), r)) for r in rows]
            self._pintar(self._rows_cache)

        except Exception as e:
            toast(f"Error cargando datos: {e}")

    def _pintar(self, rows):
        if not self.tabla:
            return
        self.tabla.row_data = rows

    # ---------- Filtro local (por texto) ----------
    def filtrar(self, texto):
        t = (texto or "").strip().lower()
        if not t:
            self._pintar(self._rows_cache)
            return

        def match(r):
            # busca en todas menos el ID
            return any(t in (c or "").lower() for c in r[1:])

        self._pintar([r for r in self._rows_cache if match(r)])

    # ---------- Eliminar filas seleccionadas ----------
    def eliminar_seleccionados(self):
        if not self.tabla:
            return

        seleccion = self.tabla.get_row_checks()
        if not seleccion:
            toast("Selecciona al menos un registro.")
            return

        ids = [int(row[0]) for row in seleccion]  # primera col = ID
        try:
            conn = get_connection()
            cur = conn.cursor()

            # Borra en lote
            formato = ",".join(["%s"] * len(ids))
            cur.execute(f"DELETE FROM pacientes WHERE id IN ({formato})", ids)
            conn.commit()
            cur.close()
            conn.close()

            toast(f"Eliminados: {len(ids)}")
            self.cargar_datos()

        except Exception as e:
            toast(f"Error al eliminar: {e}")