
from pathlib import Path
import numpy as np
import cv2
import joblib
import pandas as pd
from datetime import datetime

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
        if base_dir is None:
            base_dir = Path(__file__).resolve().parents[1]
        self.base_dir = Path(base_dir).resolve()
        self.models_dir = self.base_dir / "IA" / "Modelos"
        self.outputs_dir = self.base_dir.parent / "assets" / "outputs"
        self.outputs_dir.mkdir(parents=True, exist_ok=True)

        self.segmentation_model = None
        self.classification_model = None
        self.scaler = None
        self.model_is_pipeline = False

        # mapeo auto-detectado de índice -> glaucoma/normal
        self.glaucoma_class_index = None  # se define en _autodetect_class_mapping()

        self._load_models()

    # ===================== CARGA =====================
    def _load_models(self):
        print("=== CARGA STRICT-ORIGINAL ===")

        # YOLO
        if YOLO is not None:
            best = self.models_dir / "best.pt"
            if best.exists():
                self.segmentation_model = YOLO(str(best))
                print("✅ YOLO:", best.name)
            else:
                print("⚠️ Falta best.pt")
        else:
            print("⚠️ ultralytics no disponible")

        # Clasificador
        for fn in ["modelo_ganador_100_runs.pkl", "modelo_ganador.pkl", "gradientboosting_ultra_optimizado.pkl"]:
            p = self.models_dir / fn
            if p.exists():
                try:
                    self.classification_model = joblib.load(str(p))
                    print("✅ Modelo:", fn)
                    break
                except Exception as e:
                    print("⚠️ Error cargando", fn, e)

        if self.classification_model is not None:
            print("📁 Modelo IA:", type(self.classification_model))
            print("➡️  Ubicación:", self.models_dir)
            if hasattr(self.classification_model, "classes_"):
                print("📚 Clases:", self.classification_model.classes_)

        # ¿es pipeline? Si lo es, NO aplicar scaler aparte.
        if self.classification_model is not None:
            self.model_is_pipeline = hasattr(self.classification_model, "steps") or hasattr(
                self.classification_model, "named_steps"
            )

        # Scaler (solo si NO es pipeline)
        if not self.model_is_pipeline and (self.classification_model is not None):
            for fn in ["scaler_ganador_100_runs.pkl", "scaler_ganador.pkl", "scaler.pkl"]:
                p = self.models_dir / fn
                if p.exists():
                    try:
                        self.scaler = joblib.load(str(p))
                        print("✅ Scaler:", fn)
                        break
                    except Exception as e:
                        print("⚠️ Error cargando scaler:", e)
            if self.scaler is None:
                print("⚠️ Sin scaler: se usará z-score de respaldo")

        # Auto-calibrar qué índice es GLAUCOMA
        if self.classification_model is not None:
            try:
                self.glaucoma_class_index = self._autodetect_class_mapping()
                print(f"🎯 Mapeo auto-detectado → índice glaucoma = {self.glaucoma_class_index}")
            except Exception as e:
                print("⚠️ No se pudo auto-detectar el mapeo de clases:", e)
                # fallback: si hay classes_ y es [0,1], asumimos 1 = glaucoma (solo como respaldo)
                classes = getattr(self.classification_model, "classes_", None)
                if classes is not None and len(classes) >= 2:
                    try:
                        # heurística: si aparece un '1' literal en classes_, tomarlo como glaucoma
                        if 1 in list(classes):
                            self.glaucoma_class_index = list(classes).index(1)
                        else:
                            self.glaucoma_class_index = 1
                    except Exception:
                        self.glaucoma_class_index = 1
                else:
                    self.glaucoma_class_index = 0  # último recurso

    # ============ AUTO-CALIBRACIÓN DEL MAPEO DE CLASES ============
    def _synthetic_features(self, mode: str) -> dict:
        """
        Construye un conjunto sintético de features para:
          - 'normal': regla ISNT cumplida fuerte (I>S>N>=T), bajo índice glaucoma.
          - 'glaucoma': regla ISNT violada máximo, alto índice glaucoma.
        Sólo se llenan las variables usadas por el modelo; el resto va a 0.
        """
        # Valores "razonables" en píxeles para un disco típico escalado a 640
        if mode == "normal":
            I, S, N, T = 80.0, 60.0, 30.0, 25.0  # I>S>N>=T
            cumpl = 100.0
            viol  = 0.0
        else:  # glaucoma
            I, S, N, T = 20.0, 22.0, 40.0, 45.0  # viola I>S y S>N; N>=T también
            cumpl = 0.0
            viol  = 3.0

        disc_coords = [200, 200, 440, 440]
        cx, cy = 120, 120  # centro relativo dentro del recorte

        feats = {
            'I': I, 'S': S, 'N': N, 'T': T,
            'Centro_Excavacion_X': cx, 'Centro_Excavacion_Y': cy,
            'Disco_X1': disc_coords[0], 'Disco_Y1': disc_coords[1],
            'Disco_X2': disc_coords[2], 'Disco_Y2': disc_coords[3],
            'I/S': I/(S+1e-8), 'I/N': I/(N+1e-8), 'I/T': I/(T+1e-8),
            'S/N': S/(N+1e-8), 'S/T': S/(T+1e-8), 'N/T': N/(T+1e-8),
            'I^2': I**2, 'S^2': S**2, 'N^2': N**2, 'T^2': T**2,
            'I*S': I*S, 'I*N': I*N, 'I*T': I*T, 'S*N': S*N, 'S*T': S*T, 'N*T': N*T,
            'Sen(I)': 0.0, 'Sen(S)': 0.0, 'Sen(N)': 0.0, 'Sen(T)': 0.0,  # irrelevantes aquí
            'ISNT_Mean': np.mean([I,S,N,T]), 'ISNT_Std': np.std([I,S,N,T]),
            'ISNT_Sum': I+S+N+T, 'ISNT_Range': np.max([I,S,N,T])-np.min([I,S,N,T]),
            'Hu_Moment_1': 0.0, 'Hu_Moment_2': 0.0, 'Hu_Moment_3': 0.0, 'Hu_Moment_4': 0.0,
            'ISNT_dominancia_I': I/(I+S+N+T+1e-8), 'ISNT_dominancia_S': S/(I+S+N+T+1e-8),
            'ISNT_simetria_vertical': abs(I-S)/(I+S+1e-8),
            'ISNT_simetria_horizontal': abs(N-T)/(N+T+1e-8),
            'ISNT_asimetria_total': (abs(I-S)+abs(N-T))/(I+S+N+T+1e-8),
            'ISNT_coef_variacion': np.std([I,S,N,T])/(np.mean([I,S,N,T])+1e-8),
            'ISNT_entropia': 0.0, 'ISNT_momento_3': np.mean(np.array([I,S,N,T])**3),
            'ISNT_indice_glaucoma': (I+S)/(N+T+1e-8),
            'ISNT_regla_violacion': viol,
            'Cumplimiento_ISNT_%': cumpl,
            # rellenamos canales color/gray con medios neutros
            'Color_B_Mean': 128.0, 'Color_B_Std': 10.0, 'Color_B_Min': 0.0, 'Color_B_Max': 255.0,
            'Color_G_Mean': 128.0, 'Color_G_Std': 10.0, 'Color_G_Min': 0.0, 'Color_G_Max': 255.0,
            'Color_R_Mean': 128.0, 'Color_R_Std': 10.0, 'Color_R_Min': 0.0, 'Color_R_Max': 255.0,
            'Gray_Mean': 128.0, 'Gray_Std': 10.0, 'Gray_Min': 0.0, 'Gray_Max': 255.0,
            'Gray_contraste': 10.0/(128.0+1e-8), 'Gray_homogeneidad': 1.0/(1.0+10.0),
            'Color_RG_ratio': 1.0, 'Color_GB_ratio': 1.0, 'Color_saturacion': 128.0
        }
        # sanitizar
        for k,v in list(feats.items()):
            if not np.isfinite(v):
                feats[k] = 0.0
        return feats

    def _autodetect_class_mapping(self) -> int:
        """
        Devuelve el índice que el modelo usa para la clase 'GLAUCOMA'.
        Estrategia: generar dos vectores sintéticos (normal vs glaucoma) y ver
        cuál índice activa cada uno. Se basa en predict_proba si existe; si no, en predict.
        """
        # construir DataFrames con nombres correctos
        f_norm = self._synthetic_features("normal")
        f_glau = self._synthetic_features("glaucoma")
        Xn = self._vectorize_features_strict(f_norm)
        Xg = self._vectorize_features_strict(f_glau)

        classes = getattr(self.classification_model, "classes_", None)
        # Si hay predict_proba, usarlo
        try:
            pn = self.classification_model.predict_proba(Xn)[0]
            pg = self.classification_model.predict_proba(Xg)[0]
            pn = np.asarray(pn, dtype=float); pg = np.asarray(pg, dtype=float)

            # asumimos que 'glaucoma' debe tener probabilidad MAYOR en el vector glaucomatoso
            # comparamos componente a componente
            dif = pg - pn  # si dif[i] > 0 grande, esa componente responde a glaucoma
            idx_glau = int(np.argmax(dif))
            return idx_glau
        except Exception:
            # fallback a predict
            yn = self.classification_model.predict(Xn)[0]
            yg = self.classification_model.predict(Xg)[0]
            # si las clases son numéricas, escogemos la que aparece para 'glaucoma'
            try:
                yg = int(yg)
            except Exception:
                pass
            if classes is not None:
                # devolvemos el índice dentro de classes_ que corresponde a yg
                try:
                    return list(classes).index(yg)
                except Exception:
                    # si falla, devolver 1 si hay 2 clases
                    return 1 if len(classes) > 1 else 0
            else:
                # sin classes_: si binario, 0/1
                return int(yg) if isinstance(yg, (int, np.integer)) else 1

    # ===================== UTILIDADES DE PROCESO =====================
    def resize_image_640x640(self, path):
        img = cv2.imread(path)
        if img is None:
            raise RuntimeError(f"No se pudo leer: {path}")
        return cv2.resize(img, (640, 640), interpolation=cv2.INTER_LANCZOS4), img.shape[:2][::-1]

    def detect_eye_side_automatically(self, disc_roi):
        w = disc_roi.shape[1]
        mid = w // 2
        left_red = np.sum(disc_roi[:, :mid, 2])
        right_red = np.sum(disc_roi[:, mid:, 2])
        return "izquierdo" if left_red > right_red else "derecho"

    def detect_cup_convex_hull(self, disc_roi):
        hsv = cv2.cvtColor(disc_roi, cv2.COLOR_BGR2HSV)
        gray = cv2.cvtColor(disc_roi, cv2.COLOR_BGR2GRAY)

        lower_cup_hsv = np.array([0, 0, 180])
        upper_cup_hsv = np.array([180, 30, 255])
        mask_hsv = cv2.inRange(hsv, lower_cup_hsv, upper_cup_hsv)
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
            x = cx + int(dx * d)
            y = cy + int(dy * d)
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
        if len(x):
            return (int(np.mean(x)), int(np.mean(y)))
        h, w = cup_mask.shape
        return (w//2, h//2)

    def calculate_isnt_measurements(self, cup_mask, disc_mask, cup_center, eye_type):
        if eye_type == "derecho":
            dirs = {'Inferior': (0,1), 'Superior': (0,-1), 'Nasal': (-1,0), 'Temporal': (1,0)}
        else:
            dirs = {'Inferior': (0,1), 'Superior': (0,-1), 'Nasal': (1,0), 'Temporal': (-1,0)}
        cx, cy = cup_center
        out, pts = {}, {}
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
        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        return {'Gray_Mean': np.mean(gray),
                'Gray_Std':  np.std(gray),
                'Gray_Min':  np.min(gray),
                'Gray_Max':  np.max(gray)}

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

        # Saneamiento NaN/Inf
        for k,v in list(f.items()):
            if not np.isfinite(v):
                f[k]=0.0

        # derivados si están
        if 'Gray_Mean' in f and 'Gray_Std' in f:
            f['Gray_contraste'] = f['Gray_Std'] / (f['Gray_Mean'] + 1e-8)
            f['Gray_homogeneidad'] = 1.0 / (1.0 + f['Gray_Std'])
        if all(k in f for k in ['Color_R_Mean','Color_G_Mean','Color_B_Mean']):
            f['Color_RG_ratio'] = f['Color_R_Mean'] / (f['Color_G_Mean'] + 1e-8)
            f['Color_GB_ratio'] = f['Color_G_Mean'] / (f['Color_B_Mean'] + 1e-8)
            f['Color_saturacion'] = (f['Color_R_Mean'] + f['Color_G_Mean'] + f['Color_B_Mean']) / 3.0

        return f

    # ====== Vectorización con nombres ======
    def _vectorize_features_strict(self, feats: dict) -> np.ndarray:
        expected = [
            'Cumplimiento_ISNT_%','Centro_Excavacion_X','Centro_Excavacion_Y','Disco_X1','Disco_Y1','Disco_X2','Disco_Y2',
            'I','S','N','T','I/S','I/N','I/T','S/N','S/T','N/T','I^2','S^2','N^2','T^2',
            'I*S','I*N','I*T','S*N','S*T','N*T','Sen(I)','Sen(S)','Sen(N)','Sen(T)',
            'ISNT_Mean','ISNT_Std','ISNT_Sum','ISNT_Range',
            'Color_B_Mean','Color_B_Std','Color_B_Min','Color_B_Max',
            'Color_G_Mean','Color_G_Std','Color_G_Min','Color_G_Max',
            'Color_R_Mean','Color_R_Std','Color_R_Min','Color_R_Max',
            'Gray_Mean','Gray_Std','Gray_Min','Gray_Max',
            'Hu_Moment_1','Hu_Moment_2','Hu_Moment_3','Hu_Moment_4',
            'ISNT_dominancia_I','ISNT_dominancia_S','ISNT_simetria_vertical','ISNT_simetria_horizontal','ISNT_asimetria_total',
            'ISNT_coef_variacion','ISNT_entropia','ISNT_momento_3','ISNT_indice_glaucoma','ISNT_regla_violacion',
            'Gray_contraste','Gray_homogeneidad','Color_RG_ratio','Color_GB_ratio','Color_saturacion'
        ]
        row = {k: float(feats.get(k, 0.0)) for k in expected}
        df = pd.DataFrame([row])

        scaler_cols = getattr(self.scaler, "feature_names_in_", None)
        model_cols  = getattr(self.classification_model, "feature_names_in_", None)

        if scaler_cols is not None:
            for c in scaler_cols:
                if c not in df.columns:
                    df[c] = 0.0
            df = df.loc[:, list(scaler_cols)]
        elif model_cols is not None:
            for c in model_cols:
                if c not in df.columns:
                    df[c] = 0.0
            df = df.loc[:, list(model_cols)]
        else:
            df = df.loc[:, expected]

        df = df.replace([np.inf, -np.inf], 0.0).fillna(0.0)

        if not self.model_is_pipeline:
            if self.scaler is not None:
                X = self.scaler.transform(df)
            else:
                vals = df.values.astype(float)
                X = (vals - vals.mean(axis=0, keepdims=True)) / (vals.std(axis=0, keepdims=True) + 1e-8)
        else:
            X = df.values.astype(float)

        X = np.nan_to_num(X, nan=0.0, posinf=1e6, neginf=-1e6)
        return X

    # ===================== VISUAL =====================
    def _create_segmentation_with_isnt(self, original_image, cup_mask, disc_mask, disc_coords,
                                       cup_center, eye_type, measurement_points, isnt_measurements):
        x1, y1, x2, y2 = disc_coords
        img = original_image.copy()
        GREEN=(0,255,0); RED=(255,0,0); BLUE=(0,0,255); YEL=(255,255,0); CYAN=(0,255,255)

        cv2.rectangle(img,(x1,y1),(x2,y2),GREEN,3)
        disc_full = np.zeros((640,640), np.uint8); cup_full = np.zeros((640,640), np.uint8)
        disc_full[y1:y2, x1:x2] = disc_mask; cup_full[y1:y2, x1:x2] = cup_mask
        dc,_ = cv2.findContours(disc_full, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cc,_ = cv2.findContours(cup_full,  cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if dc: cv2.drawContours(img, dc, -1, GREEN, 3)
        if cc: cv2.drawContours(img, cc, -1, RED,   4)

        cx, cy = cup_center[0]+x1, cup_center[1]+y1
        cv2.circle(img, (cx,cy), 6, BLUE, -1)

        for _,p in measurement_points.items():
            dpt=(p['disc_point'][0]+x1,p['disc_point'][1]+y1)
            cpt=(p['cup_point'][0]+x1, p['cup_point'][1]+y1)
            cv2.line(img, cpt, dpt, YEL, 4)
            cv2.circle(img, dpt, 5, CYAN, -1)
            cv2.circle(img, cpt, 5, CYAN, -1)

        return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

    def _panel_two_big_images(self, original_image, final_segmentation, eye_type) -> str:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        fname = self.outputs_dir / f"panel_2imgs_{eye_type}_{ts}.png"
        fig = plt.figure(figsize=(14,7), dpi=160)
        gs = gridspec.GridSpec(1,2,wspace=0.01)
        ax1 = plt.subplot(gs[0,0]); ax1.imshow(cv2.cvtColor(original_image,cv2.COLOR_BGR2RGB)); ax1.axis('off')
        ax2 = plt.subplot(gs[0,1]); ax2.imshow(final_segmentation); ax2.axis('off')
        fig.subplots_adjust(0,0,1,1,0.01,0)
        fig.savefig(fname, dpi=160, bbox_inches=None, pad_inches=0.05, facecolor='white')
        plt.close(fig)
        return str(fname)

    def _save_isnt_horizontal_bar(self, I, S, N, T):
        labels=["I","S","N","T"]; vals=[float(I),float(S),float(N),float(T)]
        y=np.arange(len(labels))
        fig,ax=plt.subplots(figsize=(7.2,3.4),dpi=160)
        bars=ax.barh(y,vals,edgecolor="black")
        ax.set_yticks(y); ax.set_yticklabels(labels)
        ax.set_xlabel("Grosor (px)")
        ax.grid(axis="x", alpha=0.25, linestyle="-")
        ax.invert_yaxis()
        xmax=max(vals) if vals else 1.0
        ax.set_xlim(0, xmax*1.18)
        for b,v in zip(bars,vals):
            ax.text(v + xmax*0.03, b.get_y()+b.get_height()/2, f"{v:.1f}", va="center", fontsize=10)
        plt.tight_layout(rect=[0.10,0.08,0.98,0.96])
        out=self.outputs_dir / f"isnt_bar_{datetime.now():%Y%m%d_%H%M%S}.png"
        fig.savefig(out, dpi=160, bbox_inches="tight", facecolor="white")
        plt.close(fig)
        return str(out)

    # ===================== PIPELINE PRINCIPAL =====================
    def run(self, image_path: str) -> dict:
        if self.segmentation_model is None:
            raise RuntimeError("Modelo YOLO no cargado.")
        resized,_ = self.resize_image_640x640(image_path)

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

        # === Vector de entrada alineado por NOMBRES ===
        X = self._vectorize_features_strict(feats)

        # === Predicción usando mapeo auto-detectado ===
        # Si por algún motivo no se pudo detectar, caemos a índice 1 por defecto binario.
        idx_glau = self.glaucoma_class_index if (self.glaucoma_class_index is not None) else 1

        # Predicción dura
        raw = self.classification_model.predict(X)[0] if (self.classification_model is not None) else 0
        classes = getattr(self.classification_model, "classes_", None)

        # Probabilidad de glaucoma si está disponible
        if (self.classification_model is not None) and hasattr(self.classification_model, "predict_proba"):
            try:
                proba = self.classification_model.predict_proba(X)[0]
                if classes is not None and len(classes) == len(proba):
                    # reubicar idx_glau si classes_ no es por posición natural
                    if isinstance(classes, (list, np.ndarray)):
                        try:
                            # buscamos la clase que ocupa idx_glau en classes_
                            # si idx_glau es índice ya en clases_, lo usamos tal cual
                            proba_g = float(proba[idx_glau])
                        except Exception:
                            proba_g = float(proba[0 if idx_glau >= len(proba) else idx_glau])
                    else:
                        proba_g = float(proba[0 if idx_glau >= len(proba) else idx_glau])
                else:
                    proba_g = float(proba[0 if idx_glau >= len(proba) else idx_glau])
            except Exception:
                proba_g = 0.5
        else:
            proba_g = 0.5

        # Mapear pred_num a etiqueta usando idx_glau
        try:
            # si classes existe, traducimos raw al índice en classes_
            if classes is not None:
                pred_index_in_classes = list(classes).index(raw)
                pred_num_is_glaucoma = (pred_index_in_classes == idx_glau)
            else:
                # sin classes_: comparamos numérico directo con la clase que ocupa idx_glau
                if (classes is not None) and (idx_glau < len(classes)):
                    pred_num_is_glaucoma = (raw == classes[idx_glau])
                else:
                    pred_num_is_glaucoma = (raw == 1 if idx_glau == 1 else raw == 0)
        except Exception:
            # último recurso: decidir por probabilidad
            pred_num_is_glaucoma = (proba_g >= 0.5)

        pred_label = "GLAUCOMA" if pred_num_is_glaucoma else "NORMAL"

        feats["_pred"]  = int(1 if pred_num_is_glaucoma else 0)
        feats["_proba"] = float(proba_g)

        # Visuales
        final_seg = self._create_segmentation_with_isnt(resized, cup_mask, disc_mask, [x1,y1,x2,y2], cup_center, eye, points, isnt)
        figure_path = self._panel_two_big_images(resized, final_seg, eye)
        barh_path = self._save_isnt_horizontal_bar(isnt['Inferior'],isnt['Superior'],isnt['Nasal'],isnt['Temporal'])

        # CSV
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        csv_path = self.outputs_dir / f"datos_glaucoma_{eye}_{ts}.csv"
        row = feats.copy()
        row["Imagen"] = Path(image_path).name
        row["Tipo_Ojo"] = eye
        row["Opinion_IA"] = pred_label
        pd.DataFrame([row]).to_csv(csv_path, index=False)

        return {
            "eye_type": eye,
            "diagnosis": pred_label,
            "isnt_measurements": isnt,
            "features": feats,
            "figure_path": str(figure_path),
            "isnt_bar_path": str(barh_path),
            "cumplimiento": float(feats.get("Cumplimiento_ISNT_%",0.0)),
            "csv_path": str(csv_path),
        }
