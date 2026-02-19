import psycopg2
from psycopg2.extras import RealDictCursor
from datetime import datetime, timedelta
from contextlib import contextmanager

# URL de Railway - VERIFICA QUE SEA LA TUYA
DATABASE_URL = "postgresql://postgres:AnekWFqnpEjmvRMHtrzQoMCJbTMDqIdi@trolley.proxy.rlwy.net:21005/railway"

# ============================================================================
# GESTIÓN DE CONEXIONES
# ============================================================================

@contextmanager
def get_connection():
    """Context manager para conexiones eficientes"""
    conn = psycopg2.connect(DATABASE_URL)
    try:
        yield conn
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

# ============================================================================
# GESTIÓN DE SESIONES (En BD, no en memoria)
# ============================================================================

def obtener_sesion(telefono):
    """Obtiene el estado actual de la conversación desde BD"""
    with get_connection() as conn:
        cur = conn.cursor(cursor_factory=RealDictCursor)
        cur.execute("""
            SELECT estado, datos_temp, ultima_actividad
            FROM sesiones_whatsapp
            WHERE telefono = %s
        """, (telefono,))
        sesion = cur.fetchone()
        
        if sesion:
            # Verificar si está vigente (< 30 min inactividad)
            tiempo_inactivo = datetime.now() - sesion['ultima_actividad']
            if tiempo_inactivo.total_seconds() > 1800:
                actualizar_sesion(telefono, "inicio", None)
                return {"estado": "inicio", "datos_temp": None}
            return dict(sesion)
        else:
            actualizar_sesion(telefono, "inicio", None)
            return {"estado": "inicio", "datos_temp": None}

def actualizar_sesion(telefono, nuevo_estado, datos_temp=None):
    """Actualiza el estado de la sesión en BD"""
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO sesiones_whatsapp (telefono, estado, datos_temp, ultima_actividad)
            VALUES (%s, %s, %s, NOW())
            ON CONFLICT (telefono) 
            DO UPDATE SET 
                estado = EXCLUDED.estado,
                datos_temp = EXCLUDED.datos_temp,
                ultima_actividad = NOW()
        """, (telefono, nuevo_estado, psycopg2.extras.Json(datos_temp) if datos_temp else None))

# ============================================================================
# MÓDULO ADMIN (40)
# ============================================================================

def inyectar_disponibilidad(id_profesional, fechas, horas):
    """Carga masiva de disponibilidad"""
    try:
        with get_connection() as conn:
            cur = conn.cursor()
            total = 0
            for fecha in fechas:
                for hora in horas:
                    cur.execute("""
                        INSERT INTO disponibilidad (id_empresa, fecha, hora_inicio, estado, rut)
                        VALUES (%s, %s, %s, 'disponible', 
                                (SELECT rut FROM profesionales WHERE id_profesional = %s LIMIT 1))
                        ON CONFLICT DO NOTHING
                    """, (1, fecha, hora, id_profesional))
                    if cur.rowcount > 0: 
                        total += 1
            return f"✅ Se cargaron {total} cupos exitosamente."
    except Exception as e:
        return f"❌ Error al cargar disponibilidad: {e}"

def obtener_estadisticas():
    """Obtiene estadísticas generales del sistema"""
    try:
        with get_connection() as conn:
            cur = conn.cursor(cursor_factory=RealDictCursor)
            
            # Total pacientes
            cur.execute("SELECT COUNT(*) as total FROM pacientes")
            total_pacientes = cur.fetchone()['total']
            
            # Total citas
            cur.execute("SELECT COUNT(*) as total FROM citas")
            total_citas = cur.fetchone()['total']
            
            # Citas hoy
            cur.execute("""
                SELECT COUNT(*) as total 
                FROM citas c
                JOIN disponibilidad d ON c.id_disponibilidad = d.id_disponibilidad
                WHERE d.fecha = CURRENT_DATE
            """)
            citas_hoy = cur.fetchone()['total']
            
            # Disponibilidad
            cur.execute("SELECT COUNT(*) as total FROM disponibilidad WHERE estado = 'disponible'")
            cupos_disponibles = cur.fetchone()['total']
            
            # Lista de espera
            cur.execute("SELECT COUNT(*) as total FROM lista_espera WHERE estado = 'activo'")
            en_espera = cur.fetchone()['total']
            
            return (f"📊 *ESTADÍSTICAS SISTEMA ANITA*\n\n"
                   f"👥 Pacientes registrados: {total_pacientes}\n"
                   f"📅 Total citas: {total_citas}\n"
                   f"🕐 Citas hoy: {citas_hoy}\n"
                   f"📌 Cupos disponibles: {cupos_disponibles}\n"
                   f"⏳ En lista de espera: {en_espera}")
    except Exception as e:
        return f"❌ Error al obtener stats: {e}"

# ============================================================================
# MÓDULO PACIENTE (20) - Gestión de pacientes
# ============================================================================

def buscar_paciente_por_rut(rut):
    """Busca paciente por RUT (sin puntos, sin guión)"""
    rut_limpio = rut.replace(".", "").replace("-", "").strip()
    
    with get_connection() as conn:
        cur = conn.cursor(cursor_factory=RealDictCursor)
        cur.execute("""
            SELECT id_paciente, rut, nombre, telefono, email, direccion
            FROM pacientes
            WHERE REPLACE(REPLACE(rut, '.', ''), '-', '') = %s
            LIMIT 1
        """, (rut_limpio,))
        return cur.fetchone()

def registrar_paciente(rut, nombre, telefono, email=None, direccion=None, id_empresa=1):
    """Registra un nuevo paciente"""
    rut_limpio = rut.replace(".", "").replace("-", "").strip()
    
    try:
        with get_connection() as conn:
            cur = conn.cursor()
            cur.execute("""
                INSERT INTO pacientes (rut, nombre, telefono, email, direccion, id_empresa)
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING id_paciente
            """, (rut_limpio, nombre, telefono, email, direccion, id_empresa))
            id_paciente = cur.fetchone()[0]
            return {"success": True, "id_paciente": id_paciente, "mensaje": "✅ Paciente registrado"}
    except Exception as e:
        return {"success": False, "mensaje": f"❌ Error: {e}"}

# ============================================================================
# ESPECIALIDADES Y DISPONIBILIDAD
# ============================================================================

def obtener_especialidades():
    """Obtiene lista única de especialidades"""
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT DISTINCT especialidad
            FROM profesionales
            WHERE especialidad IS NOT NULL AND especialidad != ''
            ORDER BY especialidad
        """)
        return [row[0] for row in cur.fetchall()]

def obtener_disponibilidad_especialidad(especialidad, fecha_inicio=None, limite=30):
    """Obtiene disponibilidad por especialidad"""
    if fecha_inicio is None:
        fecha_inicio = datetime.now().date()
    
    with get_connection() as conn:
        cur = conn.cursor(cursor_factory=RealDictCursor)
        cur.execute("""
            SELECT 
                d.id_disponibilidad,
                d.fecha,
                d.hora_inicio,
                p.id_profesional,
                p.nombre as profesional,
                p.especialidad
            FROM disponibilidad d
            INNER JOIN profesionales p ON d.rut = p.rut
            WHERE d.estado = 'disponible'
              AND p.especialidad = %s
              AND d.fecha >= %s
            ORDER BY d.fecha, d.hora_inicio
            LIMIT %s
        """, (especialidad, fecha_inicio, limite))
        return cur.fetchall()

# ============================================================================
# GESTIÓN DE CITAS
# ============================================================================

def crear_cita(id_paciente, id_disponibilidad):
    """Crea una cita (transacción segura)"""
    try:
        with get_connection() as conn:
            cur = conn.cursor(cursor_factory=RealDictCursor)
            
            # Verificar disponibilidad
            cur.execute("""
                SELECT id_disponibilidad, fecha, hora_inicio, estado
                FROM disponibilidad
                WHERE id_disponibilidad = %s AND estado = 'disponible'
                FOR UPDATE
            """, (id_disponibilidad,))
            
            disp = cur.fetchone()
            if not disp:
                return {"success": False, "mensaje": "❌ Este horario ya no está disponible"}
            
            # Crear cita
            cur.execute("""
                INSERT INTO citas (id_paciente, id_disponibilidad, id_empresa, fecha_reserva)
                VALUES (%s, %s, 1, NOW())
                RETURNING id_cita
            """, (id_paciente, id_disponibilidad))
            
            id_cita = cur.fetchone()['id_cita']
            
            # Marcar como reservado
            cur.execute("""
                UPDATE disponibilidad
                SET estado = 'reservado'
                WHERE id_disponibilidad = %s
            """, (id_disponibilidad,))
            
            return {
                "success": True,
                "id_cita": id_cita,
                "fecha": disp['fecha'],
                "hora": disp['hora_inicio'],
                "mensaje": "✅ Cita agendada"
            }
            
    except Exception as e:
        return {"success": False, "mensaje": f"❌ Error: {e}"}

def obtener_citas_paciente(id_paciente):
    """Obtiene citas de un paciente"""
    with get_connection() as conn:
        cur = conn.cursor(cursor_factory=RealDictCursor)
        cur.execute("""
            SELECT 
                c.id_cita,
                c.fecha_reserva,
                d.fecha,
                d.hora_inicio,
                p.nombre as profesional,
                p.especialidad,
                c.id_disponibilidad
            FROM citas c
            INNER JOIN disponibilidad d ON c.id_disponibilidad = d.id_disponibilidad
            INNER JOIN profesionales p ON d.rut = p.rut
            WHERE c.id_paciente = %s
            ORDER BY d.fecha DESC, d.hora_inicio DESC
            LIMIT 10
        """, (id_paciente,))
        return cur.fetchall()

def cancelar_cita(id_cita, id_paciente):
    """Cancela una cita y libera disponibilidad"""
    try:
        with get_connection() as conn:
            cur = conn.cursor(cursor_factory=RealDictCursor)
            
            # Verificar que pertenece al paciente
            cur.execute("""
                SELECT c.id_cita, c.id_disponibilidad, c.id_paciente,
                       p.especialidad, d.fecha
                FROM citas c
                JOIN disponibilidad d ON c.id_disponibilidad = d.id_disponibilidad
                JOIN profesionales p ON d.rut = p.rut
                WHERE c.id_cita = %s AND c.id_paciente = %s
            """, (id_cita, id_paciente))
            
            cita = cur.fetchone()
            if not cita:
                return {"success": False, "mensaje": "❌ Cita no encontrada"}
            
            # Eliminar cita
            cur.execute("DELETE FROM citas WHERE id_cita = %s", (id_cita,))
            
            # Liberar disponibilidad
            cur.execute("""
                UPDATE disponibilidad
                SET estado = 'disponible'
                WHERE id_disponibilidad = %s
            """, (cita['id_disponibilidad'],))
            
            return {
                "success": True, 
                "mensaje": "✅ Cita cancelada",
                "especialidad": cita.get('especialidad'),
                "fecha": cita.get('fecha')
            }
            
    except Exception as e:
        return {"success": False, "mensaje": f"❌ Error: {e}"}

# ============================================================================
# LISTA DE ESPERA (NUEVO)
# ============================================================================

def agregar_a_lista_espera(id_paciente, telefono, especialidad, nombre=None, rut=None):
    """Agrega paciente a lista de espera"""
    try:
        with get_connection() as conn:
            cur = conn.cursor()
            cur.execute("""
                INSERT INTO lista_espera 
                (id_paciente, telefono, nombre, rut, especialidad, estado)
                VALUES (%s, %s, %s, %s, %s, 'activo')
            """, (id_paciente, telefono, nombre, rut, especialidad))
            return True
    except Exception as e:
        print(f"Error al agregar a lista: {e}")
        return False

def notificar_lista_espera(especialidad, fecha_disponible):
    """
    Notifica a primeros 3 en lista cuando se libera un cupo
    NOTA: Aquí solo marca como notificado, el envío de WhatsApp 
    se debe hacer desde otro módulo con Twilio
    """
    try:
        with get_connection() as conn:
            cur = conn.cursor(cursor_factory=RealDictCursor)
            
            # Buscar primeros 3 en espera
            cur.execute("""
                SELECT id_lista_espera, telefono, nombre, especialidad,
                       COALESCE(nombre, (SELECT nombre FROM pacientes WHERE id_paciente = lista_espera.id_paciente)) as nombre_completo
                FROM lista_espera
                WHERE especialidad = %s 
                  AND estado = 'activo'
                  AND notificado = FALSE
                ORDER BY fecha_solicitud ASC
                LIMIT 3
            """, (especialidad,))
            
            en_espera = cur.fetchall()
            
            # Marcar como notificados
            for persona in en_espera:
                cur.execute("""
                    UPDATE lista_espera
                    SET notificado = TRUE, 
                        fecha_notificacion = NOW()
                    WHERE id_lista_espera = %s
                """, (persona['id_lista_espera'],))
                
                # TODO: Aquí integrar envío de WhatsApp con Twilio
                # Por ahora solo marca como notificado
                print(f"📬 Notificar a {persona['nombre_completo']}: {persona['telefono']}")
            
            return len(en_espera)
    except Exception as e:
        print(f"Error al notificar: {e}")
        return 0

# ============================================================================
# UTILIDADES
# ============================================================================

def formatear_fecha(fecha):
    """Convierte fecha a formato: Lun 19 Feb"""
    dias = ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom']
    meses = ['Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun', 'Jul', 'Ago', 'Sep', 'Oct', 'Nov', 'Dic']
    
    if isinstance(fecha, str):
        fecha = datetime.strptime(fecha, '%Y-%m-%d').date()
    
    dia_semana = dias[fecha.weekday()]
    mes = meses[fecha.month - 1]
    return f"{dia_semana} {fecha.day} {mes}"

def formatear_hora(hora):
    """Convierte hora a formato 12h: 14:30 -> 02:30 PM"""
    if isinstance(hora, str):
        hora = datetime.strptime(hora, '%H:%M:%S').time()
    
    hora_int = hora.hour
    minuto = hora.minute
    
    if hora_int == 0:
        return f"12:{minuto:02d} AM"
    elif hora_int < 12:
        return f"{hora_int}:{minuto:02d} AM"
    elif hora_int == 12:
        return f"12:{minuto:02d} PM"
    else:
        return f"{hora_int-12}:{minuto:02d} PM"
