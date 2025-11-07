from __future__ import annotations

import os, time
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
TMP_DIR  = APP_ROOT / "tmp_results"
PDF_DIR  = APP_ROOT / "pdf_results"
PDF_DIR.mkdir(parents=True, exist_ok=True)


def notify(msg: str, seconds: float = 2.0):
    Clock.schedule_once(lambda *_: MDSnackbar(MDSnackbarText(text=msg), duration=seconds).open(), 0)


class Resultados_tamizajeScreen(MDScreen):
    # --- estado interno ---
    _patient: Dict[str, Any] = {}
    _img_panel_path: str = ""
    _isnt_bar_path: str = ""   # solo UI (en PDF ya no se usa)
    _ojo: str = ""
    _isnt: Dict[str, float] = {}
    _ai: Dict[str, Any] = {}
    _cumpl: Optional[float] = None
    _doctor_name: str = ""     # usuario/doctor que realizó el análisis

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
            cursor.execute("""
                SELECT documento, nombres, apellidos, sexo, edad, email, telefono,
                       nombre_familiar, usuario_id
                FROM pacientes
                WHERE documento=%s
            """, (documento,))
            row = cursor.fetchone()
            if not row:
                return {}
            cols = [d[0] for d in cursor.description]
            return dict(zip(cols, row))
        except Exception:
            return {}
        finally:
            try:
                cursor.close()
                conn.close()
            except Exception:
                pass

    # ---------------------- helpers UI ----------------------
    def _fmt_pct(self, x):
        try:
            return f"{int(round(float(x) * 100))}%"
        except Exception:
            return "N/A"

    def _diag_with_conf(self) -> str:
        diag = (self._ai.get("diagnosis") or "—")
        diag_up = str(diag).upper()

        # 1) preferido: confidence
        conf = self._ai.get("confidence")
        try:
            conf = float(conf) if conf is not None else None
        except Exception:
            conf = None

        # 2) probabilities
        if conf is None:
            probs = self._ai.get("probabilities") or {}
            val = None
            if diag_up == "GLAUCOMA":
                val = probs.get("GLAUCOMA", probs.get(1))
            elif diag_up == "NORMAL":
                val = probs.get("NORMAL", probs.get(0))
            try:
                if val is not None:
                    conf = float(val)
            except Exception:
                conf = None

        # 3) proba (asumida prob. de glaucoma)
        if conf is None:
            p = self._ai.get("proba")
            try:
                if p is not None:
                    p = float(p)
                    conf = p if diag_up == "GLAUCOMA" else (1.0 - p if diag_up == "NORMAL" else None)
            except Exception:
                pass

        # 4) features
        if conf is None:
            feats = self._ai.get("features") or {}
            try:
                p = feats.get("_confidence")
                if p is not None:
                    conf = float(p)
            except Exception:
                pass
            if conf is None:
                try:
                    if diag_up == "GLAUCOMA" and feats.get("_proba_glaucoma") is not None:
                        conf = float(feats.get("_proba_glaucoma"))
                    elif diag_up == "NORMAL" and feats.get("_proba_normal") is not None:
                        conf = float(feats.get("_proba_normal"))
                    elif feats.get("_proba") is not None:
                        p0 = float(feats.get("_proba"))  # asumida glaucoma
                        conf = p0 if diag_up == "GLAUCOMA" else (1.0 - p0 if diag_up == "NORMAL" else None)
                except Exception:
                    pass

        # sanitiza rango si llegó algo
        try:
            if conf is not None:
                conf = max(0.0, min(1.0, float(conf)))
        except Exception:
            conf = None

        return f"{diag} ({self._fmt_pct(conf)})"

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
        doctor_name: str = "",
    ):
        ids = self.ids

        self._patient = dict(patient or {})
        self._img_panel_path = img_path or ""
        self._isnt_bar_path = isnt_bar_path or ""
        self._ojo = ojo or ""
        self._isnt = dict(isnt or {})
        self._ai = dict(ai or {})
        self._cumpl = cumplimiento
        self._doctor_name = (doctor_name or "").strip()

        # Paciente
        if "lbl_paciente" in ids:
            doc = self._patient.get("documento", "—")
            nom = f"{self._patient.get('nombres','').strip()} {self._patient.get('apellidos','').strip()}".strip()
            edad = self._patient.get("edad")
            edad_txt = f"  |  Edad: {edad}" if edad is not None else ""
            ids.lbl_paciente.text = f"Paciente: {nom or '—'}  |  Doc: {doc}{edad_txt}"

        # Imagen única
        try:
            if "img_panel" in ids:
                ids.img_panel.source = self._img_panel_path or ""
                ids.img_panel.reload()
        except Exception:
            pass

        # Diagnóstico + porcentaje UNA LÍNEA (con estilo dinámico)
        if "lbl_diag" in ids:
            ids.lbl_diag.text = f"Consideración IA: {self._diag_with_conf()}"
            diag_up = str((self._ai.get("diagnosis") or "")).upper()
            ids.lbl_diag.bold = True
            ids.lbl_diag.theme_text_color = "Custom"
            RED = (0.85, 0.12, 0.12, 1)   # GLAUCOMA
            GRN = (0.08, 0.60, 0.28, 1)   # NORMAL
            ids.lbl_diag.text_color = RED if diag_up == "GLAUCOMA" else GRN

        # ISNT
        try:
            I = int(round(float(self._isnt.get("Inferior", 0))))
            S = int(round(float(self._isnt.get("Superior", 0))))
            N = int(round(float(self._isnt.get("Nasal", 0))))
            T = int(round(float(self._isnt.get("Temporal", 0))))
        except Exception:
            I = S = N = T = 0
        if "lbl_isnt_vals" in ids:
            ids.lbl_isnt_vals.text = f"I: {I}\nS: {S}\nN: {N}\nT: {T}"

        # Gráfico barras (solo UI; en PDF ya no se dibuja)
        if self._isnt_bar_path and "img_barh" in ids:
            ids.img_barh.source = self._isnt_bar_path
            ids.img_barh.reload()

        # Cumplimiento
        if "lbl_cumpl" in ids:
            ids.lbl_cumpl.text = "—" if cumplimiento is None else f"{float(cumplimiento):.1f}%"

    # ================== OBSERVACIONES (ModalView) =================
    def _build_obs_view(self):
        if self._obs_view:
            return
        card = MDCard(
            orientation="vertical", padding=("16dp", "16dp", "16dp", "16dp"),
            spacing="12dp", size_hint=(None, None), size=(560, 360),
            radius=[16, 16, 16, 16], elevation=6, md_bg_color=(1, 1, 1, 1)
        )
        title = MDLabel(text="Agregar observación", bold=True,
                        halign="left", size_hint_y=None, height="28dp")
        self._obs_field = MDTextField(
            hint_text="Escribe la observación del médico...", multiline=True,
            size_hint_y=None, height="200dp"
        )
        btns = MDBoxLayout(orientation="horizontal", spacing="10dp",
                           size_hint_y=None, height="48dp")
        btns.add_widget(MDButton(MDButtonText(text="Cancelar"), style="text",
                                 on_release=lambda *_: self._obs_view.dismiss()))
        btns.add_widget(MDButton(MDButtonText(text="Guardar"), style="filled",
                                 on_release=self._save_obs))
        card.add_widget(title)
        card.add_widget(self._obs_field)
        card.add_widget(btns)
        self._obs_view = ModalView(auto_dismiss=True, size_hint=(None, None),
                                   size=(600, 400), background_color=(0, 0, 0, 0.35))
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
            p = dict(self._patient or {})
            documento = (p.get("documento") or "").strip()
            if not documento:
                notify("Falta el documento del paciente.", 3)
                return

            # Completar sexo/edad si no vinieron desde la pantalla anterior
            sexo = (p.get("sexo") or "").strip()
            if not sexo or p.get("edad") is None:
                dbp = self._fetch_paciente_por_documento(documento)
                if dbp:
                    if not sexo:
                        sexo = (dbp.get("sexo") or "").strip()
                        if sexo:
                            p["sexo"] = sexo
                    if p.get("edad") is None and dbp.get("edad") is not None:
                        p["edad"] = dbp.get("edad")

            # Asegura que tengamos doctor_name (si tu flujo aún no lo pasa en set_result)
            if not getattr(self, "_doctor_name", ""):
                # Ajusta esta línea a tu origen real del usuario logueado si aplica
                self._doctor_name = (p.get("usuario_nombre") or "").strip()

            pid = str(p.get("id") or documento or "sin_id")
            ts = str(int(time.time()))
            run_dir = TMP_DIR / f"{pid}" / f"{ts}"
            run_dir.mkdir(parents=True, exist_ok=True)

            from shutil import copy2
            panel_dst = str(run_dir / f"panel_{ts}.png")
            bar_dst   = str(run_dir / f"isnt_{ts}.png") if self._isnt_bar_path else ""

            if self._img_panel_path and os.path.exists(self._img_panel_path):
                copy2(self._img_panel_path, panel_dst)
            else:
                panel_dst = self._img_panel_path or ""

            # Aunque no se muestra en PDF, se conserva en tmp por si la UI lo usa
            if self._isnt_bar_path and os.path.exists(self._isnt_bar_path):
                copy2(self._isnt_bar_path, bar_dst)
            else:
                bar_dst = self._isnt_bar_path or ""

            # Diagnóstico + probabilidad/confidence (lo que haya llegado)
            diag_val  = self._ai.get("diagnosis")
            proba_val = (
                self._ai.get("confidence") or
                self._ai.get("proba") or
                (self._ai.get("features") or {}).get("_confidence") or
                (self._ai.get("features") or {}).get("_proba")
            )

            pdf_path = str(PDF_DIR / f"tamizaje_{pid}_{ts}.pdf")
            self._build_pdf(
                pdf_path=pdf_path, patient=p, ojo=self._ojo,
                diagnosis=diag_val, proba=proba_val,
                isnt=self._isnt, cumplimiento=self._cumpl,
                observacion=self._obs_text, panel_img=panel_dst,
                bar_img=None,   # DIAGRAMA FUERA DEL PDF
                doctor_name=self._doctor_name
            )

            self._insert_mysql(
                patient=p, ojo=self._ojo, diagnosis=diag_val,
                proba=proba_val, isnt=self._isnt, cumplimiento=self._cumpl,
                panel_path=panel_dst, bar_path=bar_dst, pdf_path=pdf_path,
                observacion=self._obs_text, timestamp=int(ts)
            )

            # Navegar a vista previa del PDF
            try:
                pdf_screen = self.manager.get_screen("pdf_resultados")
                pdf_screen.set_data(p, pdf_path, panel_dst, bar_dst)
                self.manager.current = "pdf_resultados"
            except Exception as nav_err:
                notify(f"PDF generado: {pdf_path}. (No se pudo abrir vista previa: {nav_err})", 4)

        except Exception as e:
            notify(f"Error al guardar: {e}", 4)

    # ======================== INSERTAR EN MYSQL ===================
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
        pdf_path: str,
        observacion: str,
        timestamp: int,
    ) -> None:
        """ Inserta el resultado en la tabla 'tamizajes' y, si hay texto, crea 'observaciones'. """
        conn, cursor = conectar()
        if not conn:
            notify("No hay conexión con la base de datos.", 4)
            return

        try:
            doc = (patient.get("documento") or "").strip()
            if not doc:
                notify("No se pudo guardar: el paciente no tiene documento.", 4)
                return

            # Si no llegó 'proba' desde la llamada, intenta recuperar de self._ai
            if proba is None:
                proba = (
                    self._ai.get("confidence") or
                    self._ai.get("proba") or
                    (self._ai.get("features") or {}).get("_confidence") or
                    (self._ai.get("features") or {}).get("_proba")
                )

            # ISNT seguros
            I = float(isnt.get("Inferior", 0) or 0)
            S = float(isnt.get("Superior", 0) or 0)
            N = float(isnt.get("Nasal", 0) or 0)
            T = float(isnt.get("Temporal", 0) or 0)

            cursor.execute(
                """
                INSERT INTO tamizajes
                (documento, ojo, diagnosis, proba, I, S, N, T,
                 cumplimiento, panel_img, bar_img, pdf_path, ts)
                VALUES
                (%s, %s, %s, %s, %s, %s, %s, %s,
                 %s, %s, %s, %s, %s)
                """,
                (
                    doc,
                    (ojo or ""),
                    (diagnosis or ""),
                    None if proba is None else float(proba),
                    I, S, N, T,
                    None if cumplimiento is None else float(cumplimiento),
                    panel_path or "",
                    bar_path or "",
                    pdf_path or "",
                    int(timestamp),
                ),
            )
            tamizaje_id = cursor.lastrowid

            if (observacion or "").strip():
                cursor.execute(
                    "INSERT INTO observaciones (tamizaje_id, texto) VALUES (%s, %s)",
                    (tamizaje_id, observacion.strip()),
                )

            conn.commit()
            notify("Resultado guardado correctamente.", 2)

        except Exception as e:
            notify(f"Error DB: {e}", 4)
            try:
                conn.rollback()
            except Exception:
                pass
        finally:
            try:
                cursor.close()
                conn.close()
            except Exception:
                pass

    # =========================== PDF EXPORT ======================
    def _build_pdf(self, pdf_path: str, patient: Dict[str, Any], ojo: str,
                   diagnosis: Optional[str], proba: Optional[float],
                   isnt: Dict[str, float], cumplimiento: Optional[float],
                   observacion: str, panel_img: Optional[str], bar_img: Optional[str],
                   doctor_name: str = ""):
        c = canvas.Canvas(pdf_path, pagesize=A4)
        W, H = A4

        # --- Logo Virgilio (si existe) ---
        try:
            logo_path = APP_ROOT / "assets" / "logo_virgilio.png"
            if os.path.exists(logo_path):
                img = ImageReader(str(logo_path))
                lw, lh = img.getSize()
                maxw = 120
                scale = maxw / float(lw)
                c.drawImage(img, 40, H - 70, width=maxw, height=lh * scale,
                            preserveAspectRatio=True, mask='auto')
        except Exception:
            pass

        # Título y fecha
        c.setFont("Helvetica-Bold", 16)
        c.drawString(180, H - 48, "RESULTADO DEL TAMIZAJE")
        c.setFont("Helvetica", 9)
        c.drawRightString(W - 40, H - 40, time.strftime("%d/%m/%Y %H:%M"))

        # Doctor / usuario
        y = H - 84
        c.setFont("Helvetica-Bold", 10)
        c.drawString(40, y, "Usuario/Doctor:")
        c.setFont("Helvetica", 10)
        c.drawString(130, y, (doctor_name or "—"))
        y -= 8

        c.setStrokeColor(colors.lightgrey)
        c.line(40, y, W - 40, y)
        y -= 12

        # Paciente
        c.setFont("Helvetica-Bold", 10)
        c.drawString(40, y, "Paciente:")
        c.setFont("Helvetica", 10)
        c.drawString(110, y, f"{patient.get('nombres','')} {patient.get('apellidos','')}")
        y -= 14
        c.setFont("Helvetica-Bold", 10)
        c.drawString(40, y, "Documento:")
        c.setFont("Helvetica", 10)
        c.drawString(110, y, str(patient.get("documento", "—")))
        c.setFont("Helvetica-Bold", 10)
        c.drawString(300, y, "Sexo:")
        c.setFont("Helvetica", 10)
        c.drawString(335, y, str(patient.get("sexo", "—")))
        y -= 14
        c.setFont("Helvetica-Bold", 10)
        c.drawString(40, y, "Edad:")
        c.setFont("Helvetica", 10)
        c.drawString(110, y, "—" if patient.get("edad") is None else str(patient.get("edad")))
        c.setFont("Helvetica-Bold", 10)
        c.drawString(300, y, "Ojo:")
        c.setFont("Helvetica", 10)
        c.drawString(330, y, ojo or "—")
        y -= 18

        c.setStrokeColor(colors.lightgrey)
        c.line(40, y, W - 40, y)
        y -= 12

        # Consideración IA + % (color dinámico)
        conf_txt = ""
        try:
            if proba is not None:
                conf_txt = f" ({int(round(float(proba) * 100))}%)"
        except Exception:
            pass

        diag_up = (diagnosis or "—").upper()
        GREEN = colors.Color(0.08, 0.60, 0.28)
        RED   = colors.Color(0.85, 0.12, 0.12)
        c.setFont("Helvetica-Bold", 11)
        c.setFillColor(GREEN if diag_up == "NORMAL" else RED)
        c.drawString(40, y, f"Consideración IA: {diagnosis or '—'}{conf_txt}")
        c.setFillColor(colors.black)
        y -= 16

        # ISNT
        I = isnt.get("Inferior", 0)
        S = isnt.get("Superior", 0)
        N = isnt.get("Nasal", 0)
        T = isnt.get("Temporal", 0)
        c.setFont("Helvetica-Bold", 10)
        c.drawString(40, y, "Resultado Regla ISNT:")
        y -= 14
        c.setFont("Helvetica", 10)
        c.drawString(60, y, f"I: {I:.0f}   S: {S:.0f}   N: {N:.0f}   T: {T:.0f}")
        if cumplimiento is not None:
            c.drawString(250, y, f"Cumplimiento: {float(cumplimiento):.1f}%")
        y -= 26  # más espacio

        # Imagen principal del panel
        if panel_img and os.path.exists(panel_img):
            try:
                img = ImageReader(panel_img)
                iw, ih = img.getSize()
                maxw, maxh = W - 80, 260
                scale = min(maxw / iw, maxh / ih)
                w, h = iw * scale, ih * scale
                c.drawImage(img, 40, y - h, width=w, height=h,
                            preserveAspectRatio=True, mask='auto')
                y -= h + 24  # espacio extra debajo
            except Exception:
                pass

        # Observación
        c.setStrokeColor(colors.lightgrey)
        c.line(40, y, W - 40, y)
        y -= 12

        if observacion:
            c.setFont("Helvetica-Bold", 10)
            c.drawString(40, y, "Observación:")
            y -= 12
            c.setFont("Helvetica", 10)
            for line in self._wrap(observacion, 95):
                c.drawString(60, y, line)
                y -= 12
        else:
            c.setFont("Helvetica-Bold", 10)
            c.drawString(40, y, "Observación:")
            y -= 12
            c.setFont("Helvetica", 10)
            c.drawString(60, y, "—")

        c.showPage()
        c.save()

    @staticmethod
    def _wrap(text: str, max_chars: int):
        line, out = "", []
        for w in text.split():
            if len(line) + 1 + len(w) > max_chars:
                out.append(line)
                line = w
            else:
                line = f"{line} {w}".strip()
        if line:
            out.append(line)
        return out

    # ---------- Navegación ----------
    def regresar(self):
        sm = self.manager
        if not sm:
            return
        for name in ("paciente_cargaimagen", "carga_imagen", "paciente_carga_imagen"):
            if sm.has_screen(name):
                sm.current = name
                return
        sm.current = sm.screen_names[0] if getattr(sm, "screen_names", None) else sm.current
