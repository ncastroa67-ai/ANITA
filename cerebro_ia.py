from datetime import datetime, timedelta

# ============================================================================
# CEREBRO IA - Procesamiento de órdenes admin
# ============================================================================

def procesar_orden_admin(texto):
    """
    Transforma lenguaje natural en instrucciones para el brazo ejecutor
    """
    texto = texto.lower().strip()
    hoy = datetime.now().date()
    
    # Configuración de negocio
    ID_PROFESIONAL_DEFECTO = 1
    
    # Bloques horarios (30 min cada uno)
    BLOQUES_MANANA = [
        "09:00", "09:30", "10:00", "10:30", 
        "11:00", "11:30", "12:00", "12:30"
    ]
    BLOQUES_TARDE = [
        "14:00", "14:30", "15:00", "15:30", 
        "16:00", "16:30", "17:00", "17:30", "18:00"
    ]
    
    instruccion = {
        "id_profesional": ID_PROFESIONAL_DEFECTO,
        "fechas": [],
        "horas": []
    }
    
    # DECISIÓN 1: ¿Qué horarios?
    if "tarde" in texto:
        instruccion["horas"] = BLOQUES_TARDE
    elif "mañana" in texto and "mañana jueves" not in texto and "dia mañana" not in texto:
        instruccion["horas"] = BLOQUES_MANANA
    else:
        # Jornada completa por defecto
        instruccion["horas"] = BLOQUES_MANANA + BLOQUES_TARDE
    
    # DECISIÓN 2: ¿Qué días?
    if "mes" in texto or "mensual" in texto:
        # Próximas 4 semanas (días hábiles)
        fecha_cursor = hoy + timedelta(days=(7 - hoy.weekday()) % 7 or 7)
        while len(instruccion["fechas"]) < 20:
            if fecha_cursor.weekday() < 5:  # Lun-Vie
                instruccion["fechas"].append(fecha_cursor.strftime("%Y-%m-%d"))
            fecha_cursor += timedelta(days=1)
    
    elif "semana" in texto:
        # Próximos 5 días hábiles
        fecha_cursor = hoy
        while len(instruccion["fechas"]) < 5:
            if fecha_cursor.weekday() < 5:
                instruccion["fechas"].append(fecha_cursor.strftime("%Y-%m-%d"))
            fecha_cursor += timedelta(days=1)
    
    elif "mañana" in texto or "manana" in texto:
        # El día siguiente
        manana = hoy + timedelta(days=1)
        instruccion["fechas"] = [manana.strftime("%Y-%m-%d")]
    
    elif "hoy" in texto:
        # El día actual
        instruccion["fechas"] = [hoy.strftime("%Y-%m-%d")]
    
    else:
        return None
    
    return instruccion
