import mysql.connector

def conectar():
    try:
        conn = mysql.connector.connect(
            host="localhost",
            user="root",
            password="12345678",  
            database="bd_Proyecto"
        )
        cursor = conn.cursor()
        return conn, cursor
    except mysql.connector.Error as err:
        print("Error al conectar:", err)
        return None, None
