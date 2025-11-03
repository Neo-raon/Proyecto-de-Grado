# BackEnd/Pantallas/Resultado_Tamizaje.py
from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Optional, Dict, Any

from kivy.clock import Clock
from kivy.uix.modalview import ModalView

from kivymd.uix.screen import MDScreen
from kivymd.uix.textfield import MDTextField
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.button import MDButton, MDButtonText
from kivymd.uix.snackbar import MDSnackbar, MDSnackbarText
from kivymd.uix.card import MDCard
from kivymd.uix.label import MDLabel

from BackEnd.conexion_mysql import conectar

from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.lib import colors
from reportlab.pdfgen import canvas

APP_ROOT = Path(__file__).resolve().parents[2]
TMP_DIR = APP_ROOT / "tmp_results"
PDF_DIR = APP_ROOT / "pdf_results"
PDF_DIR.mkdir(parents=True, exist_ok=True)


def notify(msg: str, seconds: float = 2.0):
    def _open(*_):
        MDSnackbar(MDSnackbarText(text=msg), duration=seconds).open()
    Clock.schedule_once(_open, 0)


class Resultados_tamizajeScreen(MDScreen):
    _patient: Dict[str, Any] = {}
    _img_panel_path: str = ""
    _isnt_bar_path: str = ""
    _ojo: str = ""
    _isnt: Dict[str, float] = {}
    _ai: Dict[str, Any] = {}
    _cumpl: Optional[float] = None

    _obs_view: Optional[ModalView] = None
    _obs_field: Optional[MDTextField] = None
    _obs_text: str = ""

    # ---------------------- helpers DB ----------------------
    def _fetch_paciente_por_documento(self, documento: str) -> Dict[str, Any]:
        if not documento:
            return {}
        conn, cursor = conectar()
        if not conn:
            return {}
        try:
            cursor.execute(
                """
                SELECT documento, nombres, apellidos, sexo, edad, email, telefono,
                       nombre_familiar, usuario_id
                FROM pacientes
                WHERE documento=%s
                """,
                (documento,)
            )
            row = cursor.fetchone()
            if not row:
                return {}
            cols = [d[0] for d in cursor.description]
            return dict(zip(cols, row))
        except Exception:
            return {}
        finally:
            try:
                cursor.close(); conn.close()
            except Exception:
                pass

    # ===================== MOSTRAR RESULTADOS =====================
    def set_result(
        self,
        patient: Optional[Dict[str, Any]] = None,
        img_path: str = "",
        ojo: str = "",
        isnt: Optional[Dict[str, float]] = None,
        ai: Optional[Dict[str, Any]] = None,
        isnt_bar_path: str = "",
        cumplimiento: float | None = None,
    ):
        ids = self.ids

        self._patient = dict(patient or {})
        self._img_panel_path = img_path or ""
        self._isnt_bar_path = isnt_bar_path or ""
        self._ojo = ojo or ""
        self._isnt = dict(isnt or {})
        self._ai = dict(ai or {})
        self._cumpl = cumplimiento

        if "lbl_paciente" in ids:
            doc = self._patient.get("documento", "—")
            nom = f"{self._patient.get('nombres','').strip()} {self._patient.get('apellidos','').strip()}".strip()
            edad = self._patient.get("edad")
            edad_txt = f"  |  Edad: {edad}" if edad is not None else ""
            ids.lbl_paciente.text = f"Paciente: {nom or '—'}  |  Doc: {doc}{edad_txt}"

        try:
            ids.img_result.source = self._img_panel_path
            ids.img_result.reload()
        except Exception:
            pass

        diagnosis = self._ai.get("diagnosis", "—")
        if "lbl_diag" in ids:
            ids.lbl_diag.text = f"Diagnóstico IA: {diagnosis}"

        try:
            I = int(round(float(self._isnt.get("Inferior", 0))))
            S = int(round(float(self._isnt.get("Superior", 0))))
            N = int(round(float(self._isnt.get("Nasal", 0))))
            T = int(round(float(self._isnt.get("Temporal", 0))))
        except Exception:
            I = S = N = T = 0
        if "lbl_isnt_vals" in ids:
            ids.lbl_isnt_vals.text = f"I: {I}\nS: {S}\nN: {N}\nT: {T}"

        if self._isnt_bar_path and "img_barh" in ids:
            ids.img_barh.source = self._isnt_bar_path
            ids.img_barh.reload()

        if "lbl_cumpl" in ids:
            txt_c = "—"
            if isinstance(cumplimiento, (int, float)):
                txt_c = f"{float(cumplimiento):.1f}%"
            ids.lbl_cumpl.text = txt_c

    # ================== OBSERVACIONES (ModalView) =================
    def _build_obs_view(self):
        if self._obs_view:
            return

        card = MDCard(
            orientation="vertical",
            padding=("16dp", "16dp", "16dp", "16dp"),
            spacing="12dp",
            size_hint=(None, None),
            size=(560, 360),
            radius=[16, 16, 16, 16],
            elevation=6,
            md_bg_color=(1, 1, 1, 1),
        )

        title = MDLabel(
            text="Agregar observación",
            bold=True,
            halign="left",
            size_hint_y=None,
            height="28dp",
        )

        self._obs_field = MDTextField(
            hint_text="Escribe la observación del médico...",
            multiline=True,
            size_hint_y=None,
            height="200dp",
        )

        btns = MDBoxLayout(
            orientation="horizontal",
            spacing="10dp",
            size_hint_y=None,
            height="48dp",
        )
        btn_cancel = MDButton(
            MDButtonText(text="Cancelar"),
            style="text",
            on_release=lambda *_: self._obs_view.dismiss() if self._obs_view else None,
        )
        btn_save = MDButton(
            MDButtonText(text="Guardar"),
            style="filled",
            on_release=self._save_obs,
        )
        btns.add_widget(btn_cancel)
        btns.add_widget(btn_save)

        card.add_widget(title)
        card.add_widget(self._obs_field)
        card.add_widget(btns)

        self._obs_view = ModalView(
            auto_dismiss=True,
            size_hint=(None, None),
            size=(600, 400),
            background_color=(0, 0, 0, 0.35),
        )
        self._obs_view.add_widget(card)

    def nuevo_analisis(self):
        self._build_obs_view()
        if self._obs_field:
            self._obs_field.text = self._obs_text or ""
        if self._obs_view:
            self._obs_view.open()

    def _save_obs(self, *_):
        self._obs_text = (self._obs_field.text or "").strip() if self._obs_field else ""
        if self._obs_view:
            self._obs_view.dismiss()
        notify("Observación guardada." if self._obs_text else "Observación vacía.")

    # ======================== GUARDAR RESULTADO ===================
    def guardar_resultado(self):
        try:
            # --- paciente base ---
            p = dict(self._patient or {})
            documento = (p.get("documento") or "").strip()
            if not documento:
                notify("Falta el documento del paciente.", 3)
                return

            # Si no viene sexo en el dict, lo buscamos en la tabla pacientes (ya creado previamente)
            sexo = (p.get("sexo") or "").strip()
            if not sexo:
                dbp = self._fetch_paciente_por_documento(documento)
                if dbp:
                    sexo = (dbp.get("sexo") or "").strip()
                    if sexo:
                        p["sexo"] = sexo  # para el PDF
                # si aún no hay sexo, no bloqueamos (solo aparecerá '—' en el PDF)

            pid = str(p.get("id") or documento or "sin_id")
            ts = str(int(time.time()))
            run_dir = TMP_DIR / f"{pid}" / f"{ts}"
            run_dir.mkdir(parents=True, exist_ok=True)

            from shutil import copy2
            panel_dst = str(run_dir / f"panel_{ts}.png")
            bar_dst = str(run_dir / f"isnt_{ts}.png") if self._isnt_bar_path else ""

            if self._img_panel_path and os.path.exists(self._img_panel_path):
                copy2(self._img_panel_path, panel_dst)
            else:
                panel_dst = self._img_panel_path or ""

            if self._isnt_bar_path and os.path.exists(self._isnt_bar_path):
                copy2(self._isnt_bar_path, bar_dst)
            else:
                bar_dst = self._isnt_bar_path or ""

            # --- construir PDF primero y guardar ruta ---
            pdf_path = str(PDF_DIR / f"tamizaje_{pid}_{ts}.pdf")
            self._build_pdf(
                pdf_path=pdf_path,
                patient=p,
                ojo=self._ojo,
                diagnosis=self._ai.get("diagnosis"),
                proba=self._ai.get("proba"),
                isnt=self._isnt,
                cumplimiento=self._cumpl,
                observacion=self._obs_text,
                panel_img=panel_dst,
                bar_img=bar_dst,
            )

            # --- INSERT en MySQL (ahora con pdf_path) ---
            tamizaje_id = self._insert_mysql(
                patient=p,
                ojo=self._ojo,
                diagnosis=self._ai.get("diagnosis"),
                proba=self._ai.get("proba"),
                isnt=self._isnt,
                cumplimiento=self._cumpl,
                panel_path=panel_dst,
                bar_path=bar_dst,
                pdf_path=pdf_path,           # <<<<<<<<<<<<<<<< guardar en BD
                observacion=self._obs_text,
                timestamp=int(ts),
            )

            try:
                pdf_screen = self.manager.get_screen("pdf_resultados")
                pdf_screen.set_data(p, pdf_path, panel_dst, bar_dst)
                self.manager.current = "pdf_resultados"
            except Exception as nav_err:
                notify(f"PDF generado: {pdf_path}. (No se pudo abrir vista previa: {nav_err})", 4)

        except Exception as e:
            notify(f"Error al guardar: {e}", 4)

    # ======================= INSERCIÓN EN MYSQL ===================
    def _insert_mysql(
        self,
        patient: Dict[str, Any],
        ojo: str,
        diagnosis: Optional[str],
        proba: Optional[float],
        isnt: Dict[str, float],
        cumplimiento: Optional[float],
        panel_path: str,
        bar_path: str,
        pdf_path: str,                 # <<<<<<<<<<<<<<<< NUEVO
        observacion: str,
        timestamp: int,
    ) -> int:
        conn, cursor = conectar()
        if not conn:
            raise Exception("No se pudo conectar a la base de datos")

        try:
            documento = (patient.get("documento") or "").strip()
            if not documento:
                raise ValueError("Documento vacío al insertar/relacionar.")

            # ¿Existe ya el paciente?
            cursor.execute("SELECT 1 FROM pacientes WHERE documento=%s", (documento,))
            exists = cursor.fetchone() is not None

            if not exists:
                # Insertar nuevo paciente -> sexo requerido SOLO aquí
                sexo = (patient.get("sexo") or "").strip()
                if not sexo:
                    raise ValueError("El paciente no existe aún y 'sexo' es obligatorio para crearlo.")

                cursor.execute(
                    """
                    INSERT INTO pacientes (
                        documento, nombres, apellidos, sexo, edad, email, telefono, nombre_familiar, usuario_id
                    ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    """,
                    (
                        documento,
                        patient.get("nombres"),
                        patient.get("apellidos"),
                        sexo,
                        patient.get("edad"),
                        patient.get("email"),
                        patient.get("telefono"),
                        patient.get("nombre_familiar"),
                        patient.get("usuario_id"),
                    ),
                )
            # Si existe, NO lo tocamos (evita sobreescribir sexo con vacío)

            # Inserta resultado en tamizajes (ahora con pdf_path)
            cursor.execute(
                """
                INSERT INTO tamizajes
                  (documento, ojo, diagnosis, proba, I, S, N, T, cumplimiento, panel_img, bar_img, pdf_path, ts)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                """,
                (
                    documento,
                    ojo,
                    diagnosis,
                    proba,
                    float(isnt.get("Inferior", 0) or 0),
                    float(isnt.get("Superior", 0) or 0),
                    float(isnt.get("Nasal", 0) or 0),
                    float(isnt.get("Temporal", 0) or 0),
                    float(cumplimiento or 0),
                    panel_path or "",
                    bar_path or "",
                    pdf_path or "",     # <<<<<<<<<<<<<<<< guarda la ruta del PDF
                    timestamp,
                ),
            )
            tamizaje_id = cursor.lastrowid

            if observacion:
                cursor.execute(
                    "INSERT INTO observaciones (tamizaje_id, texto) VALUES (%s,%s)",
                    (tamizaje_id, observacion),
                )

            conn.commit()
            return tamizaje_id

        finally:
            try:
                cursor.close(); conn.close()
            except Exception:
                pass

    # =========================== PDF EXPORT ======================
    def _build_pdf(
        self,
        pdf_path: str,
        patient: Dict[str, Any],
        ojo: str,
        diagnosis: Optional[str],
        proba: Optional[float],
        isnt: Dict[str, float],
        cumplimiento: Optional[float],
        observacion: str,
        panel_img: Optional[str],
        bar_img: Optional[str],
    ):
        c = canvas.Canvas(pdf_path, pagesize=A4)
        W, H = A4

        # Encabezado
        c.setFont("Helvetica-Bold", 12)
        c.drawString(40, H - 40, "RESULTADO DE TAMIZAJE – GLAUCOMA")
        c.setFont("Helvetica", 9)
        c.drawRightString(W - 40, H - 40, time.strftime("%d/%m/%Y %H:%M"))

        # Datos paciente
        y = H - 70
        c.setFont("Helvetica-Bold", 10); c.drawString(40, y, "Paciente:")
        c.setFont("Helvetica", 10)
        c.drawString(110, y, f"{patient.get('nombres','')} {patient.get('apellidos','')}")
        y -= 14
        c.setFont("Helvetica-Bold", 10); c.drawString(40, y, "Documento:")
        c.setFont("Helvetica", 10); c.drawString(110, y, str(patient.get("documento","—")))
        c.setFont("Helvetica-Bold", 10); c.drawString(300, y, "Sexo:")
        c.setFont("Helvetica", 10); c.drawString(335, y, str(patient.get("sexo","—")))
        y -= 14
        c.setFont("Helvetica-Bold", 10); c.drawString(40, y, "Edad:")
        edad_txt = "—" if patient.get("edad") is None else str(patient.get("edad"))
        c.setFont("Helvetica", 10); c.drawString(110, y, edad_txt)
        c.setFont("Helvetica-Bold", 10); c.drawString(300, y, "Ojo:")
        c.setFont("Helvetica", 10); c.drawString(330, y, ojo or "—")

        # Separador
        y -= 10
        c.setStrokeColor(colors.lightgrey); c.line(40, y, W - 40, y); y -= 10

        # Diagnóstico
        c.setFont("Helvetica-Bold", 10)
        c.drawString(40, y, f"Diagnóstico IA: {diagnosis or '—'}")
        if proba is not None:
            c.setFont("Helvetica", 10)
            c.drawString(230, y, f"Prob.: {float(proba):.3f}")
        y -= 16

        # ISNT
        I = isnt.get("Inferior", 0); S = isnt.get("Superior", 0)
        N = isnt.get("Nasal", 0); T = isnt.get("Temporal", 0)
        c.setFont("Helvetica-Bold", 10); c.drawString(40, y, "Regla ISNT:"); y -= 14
        c.setFont("Helvetica", 10)
        c.drawString(60, y, f"I: {I:.0f}   S: {S:.0f}   N: {N:.0f}   T: {T:.0f}")
        if cumplimiento is not None:
            c.drawString(250, y, f"Cumplimiento: {float(cumplimiento):.1f}%")
        y -= 20

        # Imagen panel (dos retinas)
        if panel_img and os.path.exists(panel_img):
            try:
                img = ImageReader(panel_img)
                iw, ih = img.getSize()
                maxw, maxh = W - 80, 260
                scale = min(maxw/iw, maxh/ih)
                w, h = iw*scale, ih*scale
                c.drawImage(img, 40, y-h-10, width=w, height=h, preserveAspectRatio=True, mask='auto')
                y -= h + 16
            except Exception:
                pass

        # Gráfico barras
        if bar_img and os.path.exists(bar_img):
            try:
                img = ImageReader(bar_img)
                iw, ih = img.getSize()
                maxw, maxh = W - 80, 180
                scale = min(maxw/iw, maxh/ih)
                w, h = iw*scale, ih*scale
                c.drawImage(img, 40, y-h, width=w, height=h, preserveAspectRatio=True, mask='auto')
                y -= h + 16
            except Exception:
                pass

        # Observación
        if observacion:
            c.setFont("Helvetica-Bold", 10); c.drawString(40, y, "Observación:")
            y -= 12
            c.setFont("Helvetica", 10)
            for line in self._wrap(observacion, 95):
                c.drawString(60, y, line); y -= 12

        c.showPage(); c.save()

    @staticmethod
    def _wrap(text: str, max_chars: int):
        line, out = "", []
        for word in text.split():
            if len(line) + 1 + len(word) > max_chars:
                out.append(line)
                line = word
            else:
                line = f"{line} {word}".strip()
        if line:
            out.append(line)
        return out

    # ---------- Navegación ----------
    def regresar(self):
        self.manager.current = "carga_imagen"