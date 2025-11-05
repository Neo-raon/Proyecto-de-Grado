from BackEnd.conexion_mysql import conectar
import hashlib
import mysql.connector

# ----------------- Helpers -----------------
def _hash_pwd(pwd: str) -> str:
    return hashlib.sha256((pwd or "").encode("utf-8")).hexdigest()

def _get_admin_pwd_column(cursor) -> str | None:
    """
    Detecta el nombre de la columna de contraseña en la tabla 'administrador'.
    Soporta 'contrasena' o 'contraseña' (y cualquier columna que empiece por 'contra').
    """
    try:
        cursor.execute("SHOW COLUMNS FROM administrador")
        cols = [row[0] for row in cursor.fetchall()]
        if "contrasena" in cols:
            return "contrasena"
        if "contraseña" in cols:
            return "contraseña"
        for c in cols:
            if c.lower().startswith("contra"):
                return c
    except Exception:
        pass
    return None

# ----------------- Inicio Admin  -----------------
def validar_Inicio_admin(usuario: str, password: str) -> bool:
    conn, cursor = conectar()
    if conn is None:
        return False
    try:
        pwd_col = _get_admin_pwd_column(cursor)
        if not pwd_col:
            print("No se encontró columna de contraseña en 'administrador'.")
            return False

        # Trae la contraseña almacenada del admin
        query = f"SELECT {pwd_col} FROM administrador WHERE usuario = %s LIMIT 1"
        cursor.execute(query, (usuario,))
        row = cursor.fetchone()
        if not row:
            return False

        stored = row[0]
        # Compatibilidad: acepta texto plano o SHA-256
        return stored == password or stored == _hash_pwd(password)

    except mysql.connector.Error as e:
        print("Error al validar login:", e)
        return False
    finally:
        try:
            cursor.close()
        except Exception:
            pass
        conn.close()

# ----------------- Crear Usuarios -----------------
def crear_usuario_db(nombres, apellidos, email, documento, especialidad, password):
    """
    Inserta un usuario en tabla 'usuarios'. Crea la tabla si no existe.
    Guarda la contraseña como SHA-256 (hex).
    """
    conn, cursor = conectar()
    if conn is None:
        return False, "Sin conexión a base de datos"

    try:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS usuarios (
                id INT AUTO_INCREMENT PRIMARY KEY,
                nombres VARCHAR(100) NOT NULL,
                apellidos VARCHAR(100) NOT NULL,
                email VARCHAR(120) NOT NULL UNIQUE,
                documento VARCHAR(50) NOT NULL UNIQUE,
                especialidad VARCHAR(80) NOT NULL,
                contrasena VARCHAR(64) NOT NULL,
                creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        cursor.execute("""
            INSERT INTO usuarios (nombres, apellidos, email, documento, especialidad, contrasena)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (nombres, apellidos, email, documento, especialidad, _hash_pwd(password)))

        conn.commit()
        return True, None

    except mysql.connector.Error as e:
        msg = str(e)
        if "Duplicate entry" in msg and "email" in msg:
            return False, "El email ya existe"
        if "Duplicate entry" in msg and "documento" in msg:
            return False, "El documento ya existe"
        print("Error crear_usuario_db:", e)
        return False, "Error guardando el usuario"

    finally:
        try:
            cursor.close()
        except Exception:
            pass
        conn.close()

# ----------------- Ver Usuarios -----------------
def _asegurar_col_ultimo_ingreso(cursor):
    """Añade la columna 'ultimo_ingreso' si no existe."""
    try:
        cursor.execute("SHOW COLUMNS FROM usuarios LIKE 'ultimo_ingreso'")
        if cursor.fetchone() is None:
            cursor.execute("ALTER TABLE usuarios ADD COLUMN ultimo_ingreso DATETIME NULL AFTER contrasena")
    except mysql.connector.Error as e:
        print("[DB] No se pudo asegurar 'ultimo_ingreso':", e)

def listar_usuarios_tabla(limit: int = 200):
    """
    Devuelve lista de tuplas: (id, ultimo_ingreso_o_creado, nombre_completo, documento)
    """
    conn, cursor = conectar()
    if conn is None:
        return []

    try:
        # Asegura el esquema (si la app se ejecuta antes de que hayamos migrado)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS usuarios (
                id INT AUTO_INCREMENT PRIMARY KEY,
                nombres VARCHAR(100) NOT NULL,
                apellidos VARCHAR(100) NOT NULL,
                email VARCHAR(120) NOT NULL UNIQUE,
                documento VARCHAR(50) NOT NULL UNIQUE,
                especialidad VARCHAR(80) NOT NULL,
                contrasena VARCHAR(64) NOT NULL,
                creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        _asegurar_col_ultimo_ingreso(cursor)
        conn.commit()

        cursor.execute(f"""
            SELECT
                id,
                COALESCE(ultimo_ingreso, creado_en) AS entrada,
                CONCAT(nombres, ' ', apellidos) AS nombre_completo,
                documento
            FROM usuarios
            ORDER BY entrada DESC, id DESC
            LIMIT %s
        """, (limit,))
        rows = cursor.fetchall()
        return rows
    except mysql.connector.Error as e:
        print("[DB] Error listar_usuarios_tabla:", e)
        return []
    finally:
        try: cursor.close()
        except Exception: pass
        conn.close()

# --------------------- Inicio de Usuario --------------------------------------
def validar_inicio_usuario(documento: str, password: str):
    """
    Valida documento + password contra tabla usuarios.
    Acepta hash SHA-256 (preferido) y, por compatibilidad, texto plano.
    Si es correcto, actualiza ultimo_ingreso = NOW().
    Devuelve (True, {"id":..., "nombre":...}) o (False, None)
    """
    conn, cursor = conectar()
    if conn is None:
        return False, None
    try:
        # asegurar columna ultimo_ingreso si no existe
        try:
            cursor.execute("SHOW COLUMNS FROM usuarios LIKE 'ultimo_ingreso'")
            if cursor.fetchone() is None:
                cursor.execute("ALTER TABLE usuarios ADD COLUMN ultimo_ingreso DATETIME NULL AFTER contrasena")
                conn.commit()
        except mysql.connector.Error:
            pass

        cursor.execute(
            "SELECT id, nombres, apellidos, contrasena FROM usuarios WHERE documento=%s LIMIT 1",
            (documento,)
        )
        row = cursor.fetchone()
        if not row:
            return False, None

        uid, nombres, apellidos, contrasena = row
        ok = contrasena == _hash_pwd(password) or contrasena == password
        if not ok:
            return False, None

        cursor.execute("UPDATE usuarios SET ultimo_ingreso = NOW() WHERE id=%s", (uid,))
        conn.commit()

        return True, {"id": uid, "nombre": f"{nombres} {apellidos}"}
    except mysql.connector.Error as e:
        print("[DB] Error validar_inicio_usuario:", e)
        return False, None
    finally:
        try: cursor.close()
        except: pass
        conn.close()

# --------------------------- Pacientes ----------------------------------------
def _asegurar_tabla_pacientes(cursor):
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS pacientes (
            id INT AUTO_INCREMENT PRIMARY KEY,
            nombres VARCHAR(100) NOT NULL,
            apellidos VARCHAR(100) NOT NULL,
            email VARCHAR(120),
            telefono VARCHAR(30),
            documento VARCHAR(50) NOT NULL UNIQUE,
            edad INT,
            sexo VARCHAR(20) NOT NULL,
            nombre_familiar VARCHAR(120),
            usuario_id INT,
            creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT fk_paciente_usuario
                FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
                ON DELETE SET NULL ON UPDATE CASCADE
        )
    """)

def crear_paciente(data: dict, usuario_id: int):
    """
    data = {nombres, apellidos, email?, telefono?, documento, edad?, sexo, nombre_familiar?}
    Devuelve: (True, new_id, None) o (False, None, "msg")
    """
    conn, cursor = conectar()
    if conn is None:
        return False, None, "No hay conexión a base de datos"
    try:
        _asegurar_tabla_pacientes(cursor)

        q = ("""
            INSERT INTO pacientes
                (nombres, apellidos, email, telefono, documento, edad, sexo, nombre_familiar, usuario_id)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """)
        params = (
            data.get("nombres"),
            data.get("apellidos"),
            data.get("email"),
            data.get("telefono"),
            data.get("documento"),
            data.get("edad"),
            data.get("sexo"),
            data.get("nombre_familiar"),
            usuario_id,
        )
        cursor.execute(q, params)
        conn.commit()
        return True, cursor.lastrowid, None

    except mysql.connector.IntegrityError as e:
        if "Duplicate entry" in str(e):
            return False, None, "Ya existe un paciente con ese documento."
        return False, None, "Error de integridad."
    except mysql.connector.Error as e:
        print("[DB] crear_paciente:", e)
        return False, None, "Error en la base de datos."
    finally:
        try: cursor.close()
        except: pass
        conn.close()

def obtener_paciente_por_id(paciente_id: int):
    """
    Devuelve dict con datos del paciente o None si no existe (por si más adelante quieres cargar detalles).
    """
    conn, cursor = conectar()
    if conn is None:
        return None
    try:
        _asegurar_tabla_pacientes(cursor)
        cursor.execute("""
            SELECT id, nombres, apellidos, documento, email, telefono, edad, sexo, nombre_familiar, creado_en
            FROM pacientes WHERE id=%s
        """, (paciente_id,))
        row = cursor.fetchone()
        if not row:
            return None
        keys = ["id","nombres","apellidos","documento","email","telefono","edad","sexo","nombre_familiar","creado_en"]
        return dict(zip(keys, row))
    except mysql.connector.Error as e:
        print("[DB] obtener_paciente_por_id:", e)
        return None
    finally:
        try: cursor.close()
        except: pass
        conn.close()

#------------------ Buscar Paciente-----------------------------
def buscar_pacientes(query: str, limit: int = 50):
    """
    Devuelve filas (id, nombre_completo, documento) filtrando por:
    - documento LIKE %q%
    - nombres LIKE %q%
    - apellidos LIKE %q%
    - CONCAT(nombres, ' ', apellidos) LIKE %q%
    """
    conn, cursor = conectar()
    if conn is None:
        return []

    try:
        _asegurar_tabla_pacientes(cursor)
        q = (query or "").strip()
        like = f"%{q}%"

        cursor.execute(
            """
            SELECT
                id,
                CONCAT(nombres, ' ', apellidos) AS nombre,
                documento
            FROM pacientes
            WHERE documento LIKE %s
               OR nombres LIKE %s
               OR apellidos LIKE %s
               OR CONCAT(nombres, ' ', apellidos) LIKE %s
            ORDER BY creado_en DESC, id DESC
            LIMIT %s
            """,
            (like, like, like, like, limit),
        )
        return cursor.fetchall()

    except mysql.connector.Error as e:
        print("[DB] buscar_pacientes:", e)
        return []
    finally:
        try:
            cursor.close()
        except Exception:
            pass
        conn.close()

# ------------------ Listar pacientes por usuario -----------------------------
def listar_pacientes_de_usuario(user_id: int, limit: int = 200):
    """
    Retorna una lista de tuplas (id_paciente, nombre_completo, documento) de los
    pacientes asociados al usuario (FK) indicado por `user_id`.
    Si no hay pacientes, devuelve [].
    """
    if not user_id:
        return []

    conn, cursor = conectar()
    if conn is None:
        return []

    try:
        _asegurar_tabla_pacientes(cursor)
        cursor.execute(
            """
            SELECT
                p.id,
                CONCAT(p.nombres, ' ', p.apellidos) AS nombre,
                p.documento
            FROM pacientes p
            WHERE p.usuario_id = %s
            ORDER BY p.creado_en DESC, p.id DESC
            LIMIT %s
            """,
            (user_id, limit),
        )
        filas = cursor.fetchall()
        # Normaliza tipos por si vienen None/Decimal
        out = []
        for pid, nombre, doc in filas:
            out.append((int(pid), str(nombre or ""), str(doc or "")))
        return out

    except mysql.connector.Error as e:
        print("[DB] listar_pacientes_de_usuario:", e)
        return []
    finally:
        try:
            cursor.close()
        except Exception:
            pass
        conn.close()