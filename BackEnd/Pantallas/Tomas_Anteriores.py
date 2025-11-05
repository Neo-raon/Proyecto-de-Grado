# BackEnd/Pantallas/Tomas_anteriores.py
from __future__ import annotations

import os, sys, time
from pathlib import Path
from typing import Dict, Any, List, Optional

from kivy.clock import Clock
from kivy.metrics import dp
from kivymd.uix.screen import MDScreen
from kivymd.uix.snackbar import MDSnackbar, MDSnackbarText
from kivymd.uix.filemanager import MDFileManager

from BackEnd.conexion_mysql import conectar


def notify(msg: str, seconds: float = 2.0):
    def _open(*_):
        MDSnackbar(MDSnackbarText(text=msg), duration=seconds).open()
    Clock.schedule_once(_open, 0)


class TomasAnterioresScreen(MDScreen):
    _patient: Dict[str, Any] = {}
    _rows: List[Dict[str, Any]] = []
    _fm: Optional[MDFileManager] = None

    def set_paciente(self, patient: Dict[str, Any]):
        self._patient = dict(patient or {})

    def on_pre_enter(self, *args):
        ids = self.ids
        nom = f"{self._patient.get('nombres','').strip()} {self._patient.get('apellidos','').strip()}".strip()
        doc = self._patient.get("documento", "—")
        ids.lbl_header.text = f"Tomas anteriores – {nom or '—'}  |  Doc: {doc}"
        self._load_rows()

    def _load_rows(self):
        self._rows = []
        doc = (self._patient.get("documento") or "").strip()
        if not doc:
            notify("Falta documento del paciente.")
            return

        conn, cursor = conectar()
        if not conn:
            notify("No se pudo conectar a la base de datos.")
            return

        try:
            cursor.execute("""
                SELECT id, ts, ojo, diagnosis, cumplimiento, pdf_path
                FROM tamizajes
                WHERE documento=%s
                ORDER BY ts DESC
            """, (doc,))
            cols = [d[0] for d in cursor.description]
            self._rows = [dict(zip(cols, r)) for r in cursor.fetchall()]
        except Exception as e:
            notify(f"Error cargando tomas: {e}", 4)
            self._rows = []
        finally:
            try:
                cursor.close(); conn.close()
            except Exception:
                pass

        self._render_list()

    @staticmethod
    def _fmt_ts(ts_val) -> str:
        try:
            return time.strftime("%d/%m/%Y %H:%M", time.localtime(int(ts_val)))
        except Exception:
            return "—"

    def _render_list(self):
        ids = self.ids
        box = ids.box_list
        box.clear_widgets()

        if not self._rows:
            from kivymd.uix.label import MDLabel
            box.add_widget(MDLabel(
                text="Sin tomas registradas para este paciente.",
                theme_text_color="Secondary",
                halign="center",
                size_hint_y=None,
                height=dp(48),
            ))
            return

        from kivymd.uix.card import MDCard
        from kivymd.uix.boxlayout import MDBoxLayout
        from kivymd.uix.label import MDLabel
        from kivymd.uix.button import MDButton, MDButtonText

        for row in self._rows:
            fecha = self._fmt_ts(row.get("ts"))
            ojo = row.get("ojo") or "—"
            diag = row.get("diagnosis") or "—"
            cump = row.get("cumplimiento")
            cump_txt = "—" if cump is None else f"{float(cump):.1f}%"
            pdf_path = row.get("pdf_path") or ""

            card = MDCard(
                style="outlined",
                radius=[12, 12, 12, 12],
                size_hint=(1, None),
                height=dp(118),
                padding=(dp(12), dp(12), dp(12), dp(12)),
            )

            line = MDBoxLayout(orientation="horizontal", spacing=dp(12))
            info = MDBoxLayout(orientation="vertical", spacing=dp(4))

            info.add_widget(MDLabel(text=f"[b]{fecha}[/b]", markup=True, size_hint_y=None, height=dp(22)))
            info.add_widget(MDLabel(text=f"Ojo: {ojo}   |   Diagnóstico: {diag}", size_hint_y=None, height=dp(20)))
            info.add_widget(MDLabel(text=f"Cumplimiento ISNT: {cump_txt}",
                                    theme_text_color="Secondary", size_hint_y=None, height=dp(18)))

            btns = MDBoxLayout(orientation="horizontal", size_hint_x=None, width=dp(440), spacing=dp(8))

            # Azul corporativo
            azul = (0.09, 0.34, 0.82, 1)

            # Botón Abrir PDF
            btn_abrir = MDButton(
                style="filled",
                theme_bg_color="Custom",
                md_bg_color=azul,
                radius=[14, 14, 14, 14],
                size_hint=(None, None),
                width=dp(210),
                height=dp(52),
                on_release=lambda *_r, p=pdf_path: self.abrir_pdf(p),
            )
            btn_abrir.add_widget(MDButtonText(text="Abrir PDF", theme_text_color="Custom", text_color=(1,1,1,1)))

            # Botón Descargar (igual estilo)
            btn_desc = MDButton(
                style="filled",
                theme_bg_color="Custom",
                md_bg_color=azul,
                radius=[14, 14, 14, 14],
                size_hint=(None, None),
                width=dp(210),
                height=dp(52),
                on_release=lambda *_r, p=pdf_path: self.descargar_pdf(p),
            )
            btn_desc.add_widget(MDButtonText(text="Descargar", theme_text_color="Custom", text_color=(1,1,1,1)))

            btns.add_widget(btn_abrir)
            btns.add_widget(btn_desc)

            line.add_widget(info)
            line.add_widget(btns)
            card.add_widget(line)
            box.add_widget(card)

    # ---------- Acciones ----------
    def abrir_pdf(self, path: str):
        if not path or not os.path.exists(path):
            notify("No se encontró el PDF.")
            return
        try:
            if sys.platform.startswith("win"):
                os.startfile(path)
            elif sys.platform == "darwin":
                os.system(f"open \"{path}\"")
            else:
                os.system(f"xdg-open \"{path}\"")
        except Exception as e:
            notify(f"No se pudo abrir: {e}")

    def descargar_pdf(self, path: str):
        if not path or not os.path.exists(path):
            notify("No hay PDF para guardar.")
            return
        if not self._fm:
            self._fm = MDFileManager(
                select_directory_on_press_button=True,
                exit_manager=lambda *_: self._fm.close(),
                select_path=lambda dst: self._copy_pdf_to(dst, path),
            )
        start_dir = str(Path(path).parent)
        self._fm.show(start_dir)

    def _copy_pdf_to(self, dst_dir: str, src_path: str):
        from shutil import copy2
        try:
            dst = str(Path(dst_dir) / Path(src_path).name)
            copy2(src_path, dst)
            notify(f"Guardado en: {dst}")
        except Exception as e:
            notify(f"Error al copiar: {e}")
        finally:
            if self._fm:
                self._fm.close()

    def volver(self):
        self.manager.current = "paciente_acciones"