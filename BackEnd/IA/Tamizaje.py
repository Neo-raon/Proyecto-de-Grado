from pathlib import Path
import numpy as np
import cv2
import joblib
import pandas as pd
from datetime import datetime

# Matplotlib en modo no-interactivo (seguro desde hilos)
import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib import gridspec

try:
    from ultralytics import YOLO
except Exception:
    YOLO = None


class TamizajeScreening:
    def __init__(self, base_dir: Path | None = None):
        # base_dir = .../BackEnd
        if base_dir is None:
            base_dir = Path(__file__).resolve().parents[1]
        self.base_dir = Path(base_dir).resolve()
        self.models_dir = self.base_dir / "IA" / "Modelos"
        self.outputs_dir = self.base_dir.parent / "assets" / "outputs"
        self.outputs_dir.mkdir(parents=True, exist_ok=True)

        self.segmentation_model = None
        self.classification_model = None
        self.scaler = None

        self._load_models()

    # ============== CARGA DE MODELOS ==============
    def _load_models(self):
        print("=== DEBUG TAMIZAJE ===")
        print("base_dir:", self.base_dir)
        print("models_dir:", self.models_dir)
        print("models_dir exists?", self.models_dir.exists())
        pts = [p.name for p in self.models_dir.glob("*.pt")]
        print("PT encontrados:", pts)
        print("ultralytics disponible?", YOLO is not None)

        # --- YOLO ---
        if YOLO is not None:
            model_path = None
            best = self.models_dir / "best.pt"
            if best.exists():
                model_path = best
            else:
                cands = sorted(self.models_dir.glob("*.pt"))
                if cands:
                    model_path = cands[0]
            if model_path is not None:
                try:
                    self.segmentation_model = YOLO(str(model_path))
                    print("✅ YOLO cargado:", model_path.name)
                except Exception as e:
                    print("⚠️ Error YOLO:", e)
            else:
                print("⚠️ No encontré .pt en", self.models_dir)
        else:
            print("⚠️ 'ultralytics' no instalado.")

        # --- Clasificador (opcional) ---
        for fn in ["modelo_ganador_100_runs.pkl", "modelo_ganador.pkl", "gradientboosting_ultra_optimizado.pkl"]:
            p = self.models_dir / fn
            if p.exists():
                try:
                    self.classification_model = joblib.load(str(p))
                    print("✓ Clasificador:", fn)
                    break
                except Exception as e:
                    print("⚠️ Error cargando", fn, e)

        # --- Scaler (opcional) ---
        for fn in ["scaler_ganador_100_runs.pkl", "scaler_ganador.pkl", "scaler.pkl"]:
            p = self.models_dir / fn
            if p.exists():
                try:
                    self.scaler = joblib.load(str(p))
                    print("✓ Scaler:", fn)
                    break
                except Exception as e:
                    print("⚠️ Error cargando", fn, e)

    # ============== UTILIDADES DE PROCESO ==============
    def resize_image_640x640(self, image_path):
        img = cv2.imread(image_path)
        if img is None:
            raise ValueError(f"No pude leer la imagen: {image_path}")
        resized = cv2.resize(img, (640, 640), interpolation=cv2.INTER_LANCZOS4)
        return resized, img.shape[:2][::-1]

    def detect_eye_side_automatically(self, disc_roi):
        w = disc_roi.shape[1]
        mid = w // 2
        left_red = np.sum(disc_roi[:, :mid, 2])
        right_red = np.sum(disc_roi[:, mid:, 2])
        return "izquierdo" if left_red > right_red else "derecho"

    def detect_cup_convex_hull(self, disc_roi):
        hsv = cv2.cvtColor(disc_roi, cv2.COLOR_BGR2HSV)
        gray = cv2.cvtColor(disc_roi, cv2.COLOR_BGR2GRAY)
        lower = np.array([0, 0, 180]); upper = np.array([180, 30, 255])
        mask_hsv = cv2.inRange(hsv, lower, upper)
        _, mask_gray = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        cup_mask = cv2.bitwise_or(mask_hsv, mask_gray)
        kE = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
        kS = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        cup_mask = cv2.morphologyEx(cup_mask, cv2.MORPH_OPEN, kS)
        cup_mask = cv2.morphologyEx(cup_mask, cv2.MORPH_CLOSE, kE)
        h, w = cup_mask.shape
        center_mask = np.zeros_like(cup_mask)
        cv2.ellipse(center_mask, (w//2, h//2), (w//3, h//3), 0, 0, 360, 255, -1)
        cup_mask = cv2.bitwise_and(cup_mask, center_mask)
        cnts, _ = cv2.findContours(cup_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if cnts:
            hull = cv2.convexHull(max(cnts, key=cv2.contourArea))
            hull_mask = np.zeros_like(cup_mask)
            cv2.drawContours(hull_mask, [hull], -1, 255, -1)
            cup_mask = hull_mask
        return cup_mask

    def create_disc_mask(self, disc_roi):
        h, w = disc_roi.shape[:2]
        m = np.zeros((h, w), dtype=np.uint8)
        cv2.ellipse(m, (w//2, h//2), (int(w*0.45), int(h*0.45)), 0, 0, 360, 255, -1)
        return m

    def find_border_distance(self, mask, cx, cy, dx, dy):
        maxd = max(mask.shape)
        for d in range(1, maxd):
            x = cx + int(dx*d); y = cy + int(dy*d)
            if x < 0 or x >= mask.shape[1] or y < 0 or y >= mask.shape[0] or mask[y, x] == 0:
                return d - 1
        return maxd - 1

    def calculate_cup_center(self, cup_mask):
        cnts, _ = cv2.findContours(cup_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if cnts:
            c = max(cnts, key=cv2.contourArea)
            M = cv2.moments(c)
            if M["m00"] != 0:
                return (int(M["m10"]/M["m00"]), int(M["m01"]/M["m00"]))
        y, x = np.where(cup_mask > 0)
        if len(x): return (int(np.mean(x)), int(np.mean(y)))
        h, w = cup_mask.shape
        return (w//2, h//2)

    def calculate_isnt_measurements(self, cup_mask, disc_mask, cup_center, eye_type):
        if eye_type == "derecho":
            dirs = {'Inferior': (0,1), 'Superior': (0,-1), 'Nasal': (-1,0), 'Temporal': (1,0)}
        else:
            dirs = {'Inferior': (0,1), 'Superior': (0,-1), 'Nasal': (1,0),  'Temporal': (-1,0)}
        cx, cy = cup_center
        out = {}; pts = {}
        for name,(dx,dy) in dirs.items():
            dd = self.find_border_distance(disc_mask, cx, cy, dx, dy)
            cd = self.find_border_distance(cup_mask,  cx, cy, dx, dy)
            rim = dd - cd
            out[name] = rim
            pts[name] = {
                "disc_point": (cx + int(dx*dd), cy + int(dy*dd)),
                "cup_point":  (cx + int(dx*cd), cy + int(dy*cd)),
                "rim_thickness": rim
            }
        return out, pts

    def _extract_color_features(self, roi):
        b,g,r = cv2.split(roi)
        feats = {}
        for ch, name in [(b,'B'),(g,'G'),(r,'R')]:
            feats[f'Color_{name}_Mean'] = np.mean(ch)
            feats[f'Color_{name}_Std']  = np.std(ch)
            feats[f'Color_{name}_Min']  = np.min(ch)
            feats[f'Color_{name}_Max']  = np.max(ch)
        return feats

    def _extract_gray_features(self, roi):
        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY) if roi.ndim==3 else roi
        return {'Gray_Mean': np.mean(gray),'Gray_Std': np.std(gray),'Gray_Min': np.min(gray),'Gray_Max': np.max(gray)}

    def _calculate_hu_moments(self, mask):
        hu = cv2.HuMoments(cv2.moments(mask)).flatten()
        return -np.sign(hu) * np.log10(np.abs(hu) + 1e-10)

    def extract_all_70_features(self, image, disc_roi, cup_mask, disc_mask, isnt, cup_center, disc_coords):
        import math
        I,S,N,T = isnt['Inferior'], isnt['Superior'], isnt['Nasal'], isnt['Temporal']
        f = {'I':I,'S':S,'N':N,'T':T,
             'Centro_Excavacion_X': cup_center[0], 'Centro_Excavacion_Y': cup_center[1],
             'Disco_X1': disc_coords[0], 'Disco_Y1': disc_coords[1], 'Disco_X2': disc_coords[2], 'Disco_Y2': disc_coords[3],
             'I/S': I/(S+1e-8),'I/N': I/(N+1e-8),'I/T': I/(T+1e-8),
             'S/N': S/(N+1e-8),'S/T': S/(T+1e-8),'N/T': N/(T+1e-8),
             'I^2': I**2,'S^2': S**2,'N^2': N**2,'T^2': T**2,
             'I*S': I*S,'I*N': I*N,'I*T': I*T,'S*N': S*N,'S*T': S*T,'N*T': N*T,
             'Sen(I)': math.sin(math.radians(I)),'Sen(S)': math.sin(math.radians(S)),
             'Sen(N)': math.sin(math.radians(N)),'Sen(T)': math.sin(math.radians(T))}
        vals = [I,S,N,T]
        f['ISNT_Mean']=np.mean(vals); f['ISNT_Std']=np.std(vals); f['ISNT_Sum']=np.sum(vals); f['ISNT_Range']=np.max(vals)-np.min(vals)
        f.update(self._extract_color_features(disc_roi))
        f.update(self._extract_gray_features(disc_roi))
        hu = self._calculate_hu_moments(cup_mask)
        for i,v in enumerate(hu[:4],1): f[f'Hu_Moment_{i}']=v
        total = I+S+N+T+1e-8
        f['ISNT_dominancia_I']=I/total; f['ISNT_dominancia_S']=S/total
        f['ISNT_simetria_vertical']=abs(I-S)/(I+S+1e-8)
        f['ISNT_simetria_horizontal']=abs(N-T)/(N+T+1e-8)
        f['ISNT_asimetria_total']=(abs(I-S)+abs(N-T))/total
        arr=np.array([I,S,N,T])
        f['ISNT_coef_variacion']=np.std(arr)/(np.mean(arr)+1e-8)
        p=arr/(np.sum(arr)+1e-8)
        f['ISNT_entropia']=-np.sum(p*np.log(p+1e-8))
        f['ISNT_momento_3']=np.mean(arr**3)
        f['ISNT_indice_glaucoma']=(I+S)/(N+T+1e-8)
        f['ISNT_regla_violacion']=(I<=S)+(S<=N)+(N<=T)
        comp=0
        if I>S: comp+=33.33
        if S>N: comp+=33.33
        if N>=T: comp+=33.34
        f['Cumplimiento_ISNT_%']=comp
        return f

    # ======== Visuales ========
    def _create_segmentation_with_isnt(
        self, original_image, cup_mask, disc_mask, disc_coords, cup_center, eye_type, measurement_points, isnt
    ):
        x1, y1, x2, y2 = disc_coords
        img = original_image.copy()
        GREEN=(0,255,0); RED=(255,0,0); BLUE=(0,0,255); YEL=(255,255,0); CYAN=(0,255,255)

        cv2.rectangle(img, (x1,y1), (x2,y2), GREEN, 3)
        disc_global = np.zeros((640,640), np.uint8); cup_global = np.zeros((640,640), np.uint8)
        disc_global[y1:y2, x1:x2] = disc_mask; cup_global[y1:y2, x1:x2] = cup_mask
        dc,_ = cv2.findContours(disc_global, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if dc: cv2.drawContours(img, dc, -1, GREEN, 3)
        cc,_ = cv2.findContours(cup_global, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if cc: cv2.drawContours(img, cc, -1, RED, 4)

        # Centro excavación
        cx,cy = cup_center[0]+x1, cup_center[1]+y1
        cv2.circle(img, (cx,cy), 6, BLUE, -1)

        # Mediciones ISNT (líneas)
        for dirn, p in measurement_points.items():
            dpt = (p['disc_point'][0]+x1, p['disc_point'][1]+y1)
            cpt = (p['cup_point'][0]+x1,  p['cup_point'][1]+y1)
            cv2.line(img, cpt, dpt, YEL, 4)
            cv2.circle(img, dpt, 5, CYAN, -1); cv2.circle(img, cpt, 5, CYAN, -1)
            mid = ((cpt[0]+dpt[0])//2, (cpt[1]+dpt[1])//2)
            cv2.putText(img, f"{dirn[0]}: {p['rim_thickness']:.0f}", (mid[0]+8, mid[1]-8),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, YEL, 2)

        # IMPORTANTE: NO escribir texto blanco (“OJO DERECHO”, “ISNT: …”) sobre la imagen
        return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

    def _panel_two_big_images(self, original_image, final_segmentation, eye_type) -> str:
        """
        Guarda una figura con SOLO dos imágenes grandes (original + segm),
        sin títulos, sin recortes, y con poco espacio entre paneles.
        """
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        fname = self.outputs_dir / f"panel_2imgs_{eye_type}_{ts}.png"

        fig = plt.figure(figsize=(14, 7), dpi=160)
        gs = gridspec.GridSpec(1, 2, wspace=0.01)

        ax1 = plt.subplot(gs[0, 0])
        ax1.imshow(cv2.cvtColor(original_image, cv2.COLOR_BGR2RGB))
        ax1.axis('off')

        ax2 = plt.subplot(gs[0, 1])
        ax2.imshow(final_segmentation)
        ax2.axis('off')

        # Evitar recortes: sin tight_layout agresivo y sin bbox_inches='tight'
        fig.subplots_adjust(left=0, right=1, bottom=0, top=1, wspace=0.01, hspace=0.0)
        fig.savefig(fname, dpi=160, bbox_inches=None, pad_inches=0.05, facecolor='white')
        plt.close(fig)
        return str(fname)

    def _save_isnt_horizontal_bar(self, I, S, N, T):
        """
        Genera un PNG con barras horizontales (I,S,N,T) compacto y legible.
        """
        import matplotlib.pyplot as plt
        import numpy as np
        from datetime import datetime

        labels = ["I", "S", "N", "T"]
        values = [float(I), float(S), float(N), float(T)]
        y = np.arange(len(labels))

        fig, ax = plt.subplots(figsize=(7.2, 3.4), dpi=160)
        bars = ax.barh(y, values, edgecolor="black")

        ax.set_yticks(y)
        ax.set_yticklabels(labels)
        ax.set_xlabel("Grosor (px)")
        ax.grid(axis="x", alpha=0.25, linestyle="-")
        ax.invert_yaxis()

        xmax = max(values) if values else 1.0
        ax.set_xlim(0, xmax * 1.18)

        for b, v in zip(bars, values):
            ax.text(v + xmax * 0.03, b.get_y() + b.get_height() / 2, f"{v:.1f}", va="center", fontsize=10)

        plt.tight_layout(rect=[0.10, 0.08, 0.98, 0.96])
        out = self.outputs_dir / f"isnt_bar_{datetime.now():%Y%m%d_%H%M%S}.png"
        fig.savefig(out, dpi=160, bbox_inches="tight", facecolor="white")
        plt.close(fig)
        return str(out)

    # ============== API PRINCIPAL PARA KIVY ==============
    def run(self, image_path: str) -> dict:
        if self.segmentation_model is None:
            raise RuntimeError("Modelo YOLO no cargado. Asegura ultralytics y best.pt en BackEnd/IA/Modelos")

        resized, _ = self.resize_image_640x640(image_path)
        results = self.segmentation_model(resized)
        r = results[0]
        if len(r.boxes) == 0:
            raise RuntimeError("No se detectó disco óptico.")

        x1, y1, x2, y2 = r.boxes.xyxy.cpu().numpy()[0].astype(int)
        disc_roi = resized[y1:y2, x1:x2]

        eye = self.detect_eye_side_automatically(disc_roi)
        cup_mask  = self.detect_cup_convex_hull(disc_roi)
        disc_mask = self.create_disc_mask(disc_roi)
        cup_center = self.calculate_cup_center(cup_mask)
        isnt, points = self.calculate_isnt_measurements(cup_mask, disc_mask, cup_center, eye)
        feats = self.extract_all_70_features(resized, disc_roi, cup_mask, disc_mask, isnt, cup_center, [x1,y1,x2,y2])

        # Clasificación
        if self.classification_model is None:
            comp=feats['Cumplimiento_ISNT_%']; viol=feats['ISNT_regla_violacion']
            pred = 1 if (comp<50 or viol>=2) else 0
            proba = 0.75 if pred==1 else 0.25
        else:
            expected = [
                'Cumplimiento_ISNT_%','Centro_Excavacion_X','Centro_Excavacion_Y',
                'Disco_X1','Disco_Y1','Disco_X2','Disco_Y2','I','S','N','T','I/S','I/N','I/T','S/N','S/T','N/T',
                'I^2','S^2','N^2','T^2','I*S','I*N','I*T','S*N','S*T','N*T','Sen(I)','Sen(S)','Sen(N)','Sen(T)',
                'ISNT_Mean','ISNT_Std','ISNT_Sum','ISNT_Range','Color_B_Mean','Color_B_Std','Color_B_Min','Color_B_Max',
                'Color_G_Mean','Color_G_Std','Color_G_Min','Color_G_Max','Color_R_Mean','Color_R_Std','Color_R_Min','Color_R_Max',
                'Gray_Mean','Gray_Std','Gray_Min','Gray_Max','Hu_Moment_1','Hu_Moment_2','Hu_Moment_3','Hu_Moment_4',
                'ISNT_dominancia_I','ISNT_dominancia_S','ISNT_simetria_vertical','ISNT_simetria_horizontal','ISNT_asimetria_total',
                'ISNT_coef_variacion','ISNT_entropia','ISNT_momento_3','ISNT_indice_glaucoma','ISNT_regla_violacion',
                'Gray_contraste','Gray_homogeneidad','Color_RG_ratio','Color_GB_ratio','Color_saturacion'
            ]
            import numpy as np
            X = np.array([feats.get(k,0) for k in expected]).reshape(1,-1)
            if self.scaler is not None:
                X = self.scaler.transform(X)
            else:
                X = (X - X.mean())/(X.std()+1e-8)
            pred = self.classification_model.predict(X)[0]
            try:
                proba = self.classification_model.predict_proba(X)[0][1]
            except Exception:
                proba = 0.8 if pred==1 else 0.2

        feats["_pred"] = int(pred)
        feats["_proba"] = float(proba)

        # Imagen compuesta
        final_seg = self._create_segmentation_with_isnt(resized, cup_mask, disc_mask, [x1,y1,x2,y2], cup_center, eye, points, isnt)
        figure_path = self._panel_two_big_images(resized, final_seg, eye)

        # Barra horizontal ISNT
        I, S, N, T = feats['I'], feats['S'], feats['N'], feats['T']
        barh_path = self._save_isnt_horizontal_bar(I, S, N, T)

        # % cumplimiento
        cumpl = float(feats.get("Cumplimiento_ISNT_%", 0.0))

        # CSV
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        csv_path = self.outputs_dir / f"datos_glaucoma_{eye}_{ts}.csv"
        row = feats.copy(); row["Imagen"] = Path(image_path).name; row["Tipo_Ojo"] = eye
        row["Opinion_IA"] = "GLAUCOMA" if pred==1 else "NORMAL"
        pd.DataFrame([row]).to_csv(csv_path, index=False)

        return {
            "eye_type": eye,
            "diagnosis": "GLAUCOMA" if pred==1 else "NORMAL",
            "isnt_measurements": isnt,
            "features": feats,
            "figure_path": str(figure_path),
            "isnt_bar_path": str(barh_path),
            "cumplimiento": cumpl,
            "csv_path": str(csv_path),
        }