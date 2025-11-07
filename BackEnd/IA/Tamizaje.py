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
            base_dir = Path(__file__).resolve().parents[1]  # .../BackEnd
        self.base_dir = Path(base_dir).resolve()
        self.models_dir = self.base_dir / "IA" / "Modelos"
        self.outputs_dir = self.base_dir.parent / "assets" / "outputs"
        self.outputs_dir.mkdir(parents=True, exist_ok=True)

        self.segmentation_model = None
        self.classification_model = None
        self.scaler = None
        self.model_is_pipeline = False

        # índice fijo según tu entrenamiento: 1 = GLAUCOMA
        self.glaucoma_class_index = 1

        self._load_models()

    # ================= CARGA =================
    def _load_models(self):
        print("=== CARGA STRICT ===")

        # YOLO
        if YOLO is not None:
            best = self.models_dir / "best.pt"
            if best.exists():
                self.segmentation_model = YOLO(str(best))
                print("✅ YOLO:", best.name)
            else:
                print("⚠️ Falta best.pt en", self.models_dir)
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

        if self.classification_model is None:
            print("⚠️ No hay modelo de clasificación .pkl")
            return

        self.model_is_pipeline = hasattr(self.classification_model, "steps") or hasattr(
            self.classification_model, "named_steps"
        )
        if self.model_is_pipeline:
            print("ℹ️ Modelo es Pipeline: el scaler está dentro.")
        else:
            # Scaler externo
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
                print("⚠️ Sin scaler externo: usaré z-score simple de respaldo")

        print("🎯 Índice 'glaucoma' FIJO = 1; clases del modelo =",
              getattr(self.classification_model, "classes_", None))

    # ============== UTILIDADES ==============
    def resize_image_640x640(self, path):
        img = cv2.imread(path)
        if img is None:
            raise RuntimeError(f"No se pudo leer: {path}")
        return cv2.resize(img, (640, 640), interpolation=cv2.INTER_LANCZOS4), img.shape[:2][::-1]

    def detect_eye_side_automatically(self, disc_roi):
        w = disc_roi.shape[1]
        left_red = np.sum(disc_roi[:, : w//2, 2])
        right_red = np.sum(disc_roi[:, w//2 :, 2])
        return "izquierdo" if left_red > right_red else "derecho"

    def detect_cup_convex_hull(self, disc_roi):
        hsv = cv2.cvtColor(disc_roi, cv2.COLOR_BGR2HSV)
        gray = cv2.cvtColor(disc_roi, cv2.COLOR_BGR2GRAY)
        lower = np.array([0, 0, 180]); upper = np.array([180, 30, 255])
        mask_hsv = cv2.inRange(hsv, lower, upper)
        _, mask_gray = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        mask = cv2.bitwise_or(mask_hsv, mask_gray)
        kE = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7,7))
        kS = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3,3))
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kS)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kE)
        h, w = mask.shape
        center_mask = np.zeros_like(mask)
        cv2.ellipse(center_mask, (w//2,h//2), (w//3,h//3), 0, 0, 360, 255, -1)
        mask = cv2.bitwise_and(mask, center_mask)
        cnts,_ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if cnts:
            hull = cv2.convexHull(max(cnts, key=cv2.contourArea))
            mask[:] = 0
            cv2.drawContours(mask, [hull], -1, 255, -1)
        return mask

    def create_disc_mask(self, disc_roi):
        h, w = disc_roi.shape[:2]
        m = np.zeros((h,w), np.uint8)
        cv2.ellipse(m, (w//2,h//2), (int(w*0.45), int(h*0.45)), 0,0,360,255, -1)
        return m

    def calculate_cup_center(self, cup_mask):
        cnts,_ = cv2.findContours(cup_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if cnts:
            c = max(cnts, key=cv2.contourArea)
            M = cv2.moments(c)
            if M["m00"] != 0:
                return (int(M["m10"]/M["m00"]), int(M["m01"]/M["m00"]))
        y, x = np.where(cup_mask > 0)
        if len(x):
            return (int(np.mean(x)), int(np.mean(y)))
        h,w = cup_mask.shape
        return (w//2, h//2)

    def find_border_distance(self, mask, cx, cy, dx, dy):
        maxd = max(mask.shape)
        for d in range(1, maxd):
            x = cx + int(dx*d); y = cy + int(dy*d)
            if x < 0 or x >= mask.shape[1] or y < 0 or y >= mask.shape[0] or mask[y,x] == 0:
                return d - 1
        return maxd - 1

    def calculate_isnt_measurements(self, cup_mask, disc_mask, cup_center, eye_type):
        if eye_type == "derecho":
            dirs = {'Inferior':(0,1), 'Superior':(0,-1), 'Nasal':(-1,0), 'Temporal':(1,0)}
        else:
            dirs = {'Inferior':(0,1), 'Superior':(0,-1), 'Nasal':(1,0),  'Temporal':(-1,0)}
        cx, cy = cup_center
        out, pts = {}, {}
        for name,(dx,dy) in dirs.items():
            dd = self.find_border_distance(disc_mask, cx, cy, dx, dy)
            cd = self.find_border_distance(cup_mask,  cx, cy, dx, dy)
            rim = max(0, dd - cd)
            out[name] = rim
            pts[name] = {
                "disc_point": (cx + int(dx*dd), cy + int(dy*dd)),
                "cup_point":  (cx + int(dx*cd), cy + int(dy*cd)),
                "rim_thickness": rim
            }
        return out, pts

    # ====== FEATURES ======
    def _extract_color_features(self, roi):
        b,g,r = cv2.split(roi)
        feats = {}
        for ch, name in [(b,'B'),(g,'G'),(r,'R')]:
            feats[f'Color_{name}_Mean'] = float(np.mean(ch))
            feats[f'Color_{name}_Std']  = float(np.std(ch))
            feats[f'Color_{name}_Min']  = float(np.min(ch))
            feats[f'Color_{name}_Max']  = float(np.max(ch))
        return feats

    def _extract_gray_features(self, roi):
        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        return {
            'Gray_Mean': float(np.mean(gray)),
            'Gray_Std':  float(np.std(gray)),
            'Gray_Min':  float(np.min(gray)),
            'Gray_Max':  float(np.max(gray)),
        }

    def _calculate_hu_moments(self, mask):
        hu = cv2.HuMoments(cv2.moments(mask)).flatten()
        return (-np.sign(hu) * np.log10(np.abs(hu) + 1e-10)).astype(float)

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
        f['ISNT_Mean']=float(np.mean(vals)); f['ISNT_Std']=float(np.std(vals)); f['ISNT_Sum']=float(np.sum(vals))
        f['ISNT_Range']=float(np.max(vals)-np.min(vals))
        f.update(self._extract_color_features(disc_roi))
        f.update(self._extract_gray_features(disc_roi))
        hu = self._calculate_hu_moments(cup_mask)
        for i,v in enumerate(hu[:4],1): f[f'Hu_Moment_{i}']=float(v)
        total = I+S+N+T+1e-8
        f['ISNT_dominancia_I']=I/total; f['ISNT_dominancia_S']=S/total
        f['ISNT_simetria_vertical']=abs(I-S)/(I+S+1e-8)
        f['ISNT_simetria_horizontal']=abs(N-T)/(N+T+1e-8)
        f['ISNT_asimetria_total']=(abs(I-S)+abs(N-T))/total
        arr=np.array([I,S,N,T], dtype=float)
        f['ISNT_coef_variacion']=float(np.std(arr)/(np.mean(arr)+1e-8))
        p=arr/(np.sum(arr)+1e-8)
        f['ISNT_entropia']=float(-np.sum(p*np.log(p+1e-8)))
        f['ISNT_momento_3']=float(np.mean(arr**3))
        f['ISNT_indice_glaucoma']=float((I+S)/(N+T+1e-8))
        f['ISNT_regla_violacion']=float((I<=S)+(S<=N)+(N<=T))
        comp=0.0
        if I>S: comp+=33.33
        if S>N: comp+=33.33
        if N>=T: comp+=33.33
        f['Cumplimiento_ISNT_%']=float(comp)
        if 'Gray_Mean' in f and 'Gray_Std' in f:
            f['Gray_contraste'] = float(f['Gray_Std'] / (f['Gray_Mean'] + 1e-8))
            f['Gray_homogeneidad'] = float(1.0 / (1.0 + f['Gray_Std']))
        if all(k in f for k in ['Color_R_Mean','Color_G_Mean','Color_B_Mean']):
            f['Color_RG_ratio'] = float(f['Color_R_Mean'] / (f['Color_G_Mean'] + 1e-8))
            f['Color_GB_ratio'] = float(f['Color_G_Mean'] / (f['Color_B_Mean'] + 1e-8))
            f['Color_saturacion'] = float((f['Color_R_Mean'] + f['Color_G_Mean'] + f['Color_B_Mean']) / 3.0)
        for k,v in list(f.items()):
            if not np.isfinite(v):
                f[k] = 0.0
        return f

    # ====== VECTORIZACIÓN ======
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

        df = df.replace([np.inf,-np.inf], 0.0).fillna(0.0)

        if self.model_is_pipeline:
            X = df.values.astype(float)
        else:
            if self.scaler is not None:
                X = self.scaler.transform(df)
            else:
                vals = df.values.astype(float)
                X = (vals - vals.mean(axis=0, keepdims=True)) / (vals.std(axis=0, keepdims=True) + 1e-8)

        X = np.nan_to_num(X, nan=0.0, posinf=1e6, neginf=-1e6)
        return X

    # ============== VISUAL ==============
    def _create_segmentation_with_isnt(self, original_image, cup_mask, disc_mask, disc_coords,
                                       cup_center, eye_type, measurement_points, isnt_measurements):
        x1, y1, x2, y2 = disc_coords
        img = original_image.copy()
        GREEN=(0,255,0); RED=(255,0,0); BLUE=(0,0,255); YEL=(255,255,0); CYAN=(0,255,255); WHITE=(255,255,255)

        # caja
        cv2.rectangle(img, (x1,y1), (x2,y2), GREEN, 3)

        # contornos en canvas global
        disc_full = np.zeros((640,640), np.uint8)
        cup_full  = np.zeros((640,640), np.uint8)
        disc_full[y1:y2, x1:x2] = disc_mask
        cup_full [y1:y2, x1:x2] = cup_mask
        dc,_ = cv2.findContours(disc_full, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if dc: cv2.drawContours(img, dc, -1, GREEN, 3)
        cc,_ = cv2.findContours(cup_full,  cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if cc: cv2.drawContours(img, cc, -1, RED,   4)

        # centro
        cx, cy = cup_center[0]+x1, cup_center[1]+y1
        cv2.circle(img, (cx,cy), 6, BLUE, -1)

        # offsets para texto
        text_offsets = {"Superior":(0,-14), "Inferior":(0,22), "Nasal":(-48,6), "Temporal":(10,6)}

        # líneas + etiquetas por dirección
        for dirn, p in measurement_points.items():
            dpt = (p['disc_point'][0]+x1, p['disc_point'][1]+y1)
            cpt = (p['cup_point' ][0]+x1, p['cup_point' ][1]+y1)
            cv2.line(img, cpt, dpt, YEL, 4)
            cv2.circle(img, dpt, 5, CYAN, -1)
            cv2.circle(img, cpt, 5, CYAN, -1)
            v = max(0, float(p.get('rim_thickness', 0)))
            t = f"{dirn[0].upper()}: {int(round(v))}"
            ox, oy = text_offsets.get(dirn, (8,-8))
            cv2.putText(img, t, (dpt[0]+ox, dpt[1]+oy), cv2.FONT_HERSHEY_SIMPLEX, 0.7, WHITE, 2, cv2.LINE_AA)

        return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

    def _panel_two_big_images(self, original_image, final_segmentation, eye_type) -> str:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        fname = self.outputs_dir / f"panel_2imgs_{eye_type}_{ts}.png"
        fig = plt.figure(figsize=(14,7), dpi=160)
        gs = gridspec.GridSpec(1,2, wspace=0.01)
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
        out=self.outputs_dir / f"isnt_bar_{datetime.now():%Y%m%d_%H%M%S}.png"
        fig.savefig(out, dpi=160, bbox_inches="tight", facecolor="white")
        plt.close(fig)
        return str(out)

    # ============== API PRINCIPAL ==============
    def run(self, image_path: str) -> dict:
        if self.segmentation_model is None:
            raise RuntimeError("Modelo YOLO no cargado. Coloca best.pt.")

        resized,_ = self.resize_image_640x640(image_path)
        r = self.segmentation_model(resized)[0]
        if len(r.boxes) == 0:
            raise RuntimeError("No se detectó disco óptico.")

        x1,y1,x2,y2 = r.boxes.xyxy.cpu().numpy()[0].astype(int)
        disc_roi = resized[y1:y2, x1:x2]

        eye = self.detect_eye_side_automatically(disc_roi)
        cup_mask  = self.detect_cup_convex_hull(disc_roi)
        disc_mask = self.create_disc_mask(disc_roi)
        cup_center = self.calculate_cup_center(cup_mask)

        isnt, points = self.calculate_isnt_measurements(cup_mask, disc_mask, cup_center, eye)

        feats = self.extract_all_70_features(resized, disc_roi, cup_mask, disc_mask, isnt, cup_center, [x1,y1,x2,y2])
        X = self._vectorize_features_strict(feats)

        # ---------- CLASIFICACIÓN: FIJA Y SEGURA ----------
        model = self.classification_model
        classes_attr = getattr(model, "classes_", None)

        # Predicción dura
        pred = model.predict(X)[0]

        # Probabilidades
        proba_vec = None
        class_order = None
        try:
            if hasattr(model, "predict_proba"):
                proba_vec = model.predict_proba(X)[0]
                class_order = list(classes_attr) if classes_attr is not None else list(range(len(proba_vec)))
        except Exception:
            proba_vec = None

        # Fallback si no hay predict_proba: decision_function -> sigmoide (binario) o softmax (multiclase)
        if proba_vec is None:
            try:
                if hasattr(model, "decision_function"):
                    df = model.decision_function(X)
                    df = np.array(df)
                    if df.ndim == 0:
                        df = df.reshape(1)
                    if df.ndim == 1:
                        p1 = float(1.0 / (1.0 + np.exp(-float(df[0]))))
                        proba_vec = np.array([1.0 - p1, p1], dtype=float)
                        class_order = list(classes_attr) if classes_attr is not None else [0, 1]
                    else:
                        z = df.astype(float)
                        z -= np.max(z)
                        ez = np.exp(z)
                        s = ez / (np.sum(ez) + 1e-12)
                        proba_vec = s
                        class_order = list(classes_attr) if classes_attr is not None else list(range(len(s)))
            except Exception:
                proba_vec = None

        # Mapeo etiqueta -> índice respetando classes_
        def _to_idx(lbl):
            try:
                if class_order is not None and lbl in class_order:
                    return int(list(class_order).index(lbl))
                return int(lbl)
            except Exception:
                return int(lbl)

        pred_idx = _to_idx(pred)
        glaucoma_idx = _to_idx(1)  # por tu entrenamiento, 1 = GLAUCOMA
        is_glaucoma = (pred_idx == glaucoma_idx)
        pred_label = "GLAUCOMA" if is_glaucoma else "NORMAL"

        # Probabilidades por clase y confianza de la clase elegida
        proba_normal = None
        proba_glaucoma = None
        confidence = None  # prob. de la clase elegida

        if proba_vec is not None and class_order is not None and len(proba_vec) == len(class_order):
            try:
                normal_idx = _to_idx(0)
            except Exception:
                normal_idx = None

            if normal_idx is not None and 0 <= normal_idx < len(proba_vec):
                proba_normal = float(proba_vec[normal_idx])

            if glaucoma_idx is not None and 0 <= glaucoma_idx < len(proba_vec):
                proba_glaucoma = float(proba_vec[glaucoma_idx])

            if 0 <= pred_idx < len(proba_vec):
                confidence = float(proba_vec[pred_idx])

        # Guarda en features (para CSV)
        feats["_pred"] = int(1 if is_glaucoma else 0)
        feats["_proba_glaucoma"] = proba_glaucoma if proba_glaucoma is not None else None
        feats["_proba_normal"]   = proba_normal   if proba_normal   is not None else None
        feats["_confidence"]     = confidence     if confidence     is not None else None

        # -------- Visuales (deja exactamente como ya lo tenías) --------
        final_seg = self._create_segmentation_with_isnt(resized, cup_mask, disc_mask, [x1,y1,x2,y2],
                                                        cup_center, eye, points, isnt)
        figure_path = self._panel_two_big_images(resized, final_seg, eye)
        barh_path   = self._save_isnt_horizontal_bar(isnt['Inferior'],isnt['Superior'],isnt['Nasal'],isnt['Temporal'])

        # CSV
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        csv_path = self.outputs_dir / f"datos_glaucoma_{eye}_{ts}.csv"
        row = feats.copy()
        row["Imagen"] = Path(image_path).name
        row["Tipo_Ojo"] = eye
        row["Opinion_IA"] = pred_label
        pd.DataFrame([row]).to_csv(csv_path, index=False)

        # -------- RETURN (añadimos confidence y probabilities) --------
        return {
            "eye_type": eye,
            "diagnosis": pred_label,
            "isnt_measurements": isnt,
            "features": feats,
            "figure_path": str(figure_path),
            "isnt_bar_path": str(barh_path),
            "cumplimiento": float(feats.get("Cumplimiento_ISNT_%",0.0)),
            "csv_path": str(csv_path),

            # NUEVO: probabilidades por clase
            "probabilities": {
                "NORMAL":   proba_normal,
                "GLAUCOMA": proba_glaucoma,
            },
            # NUEVO: confianza de la clase ELEGIDA (0..1)
            "confidence": confidence,

            # (Opcional: compatibilidad con código viejo que lee 'proba' como prob. de glaucoma)
            "proba": proba_glaucoma,
        }