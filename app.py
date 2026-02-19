import os
from flask import Flask, request
from twilio.twiml.messaging_response import MessagingResponse

# IMPORTACIÓN DE MÓDULOS
import cerebro_ia
import brazo_ejecutor as bd

app = Flask(__name__)

@app.route("/whatsapp", methods=['POST'])
def bot():
    telefono = request.values.get('From', '')
    mensaje = request.values.get('Body', '').strip()
    resp = MessagingResponse()
    
    # Obtener sesión desde BD (no desde memoria)
    sesion = bd.obtener_sesion(telefono)
    estado = sesion['estado']
    datos_temp = sesion.get('datos_temp') or {}
    
    # ========================================================================
    # ÁRBOL DE DECISIONES - SISTEMA ANITA
    # ========================================================================
    
    # ------------------------------------------------------------------------
    # MÓDULO 40: ADMINISTRADOR
    # ------------------------------------------------------------------------
    if mensaje == "40":
        bd.actualizar_sesion(telefono, "admin_mode")
        resp.message("⚙️ *PANEL ADMIN ACTIVADO*\n"
                    "Bienvenido Nelson.\n\n"
                    "Comandos disponibles:\n"
                    "• 'carga hoy' - Disponibilidad de hoy\n"
                    "• 'carga mañana' - Mañana\n"
                    "• 'carga semana' - Próxima semana\n"
                    "• 'carga mes' - Todo el mes\n"
                    "• 'stats' - Ver estadísticas\n"
                    "• 'salir' - Volver al menú")
    
    elif estado == "admin_mode":
        if mensaje.lower() == "salir":
            bd.actualizar_sesion(telefono, "inicio")
            resp.message("👋 Saliendo del Panel Admin...\n\n"
                        "🤖 *SISTEMA ANITA*\n"
                        "20 - Módulo Paciente\n"
                        "30 - Módulo Médico\n"
                        "40 - Panel Admin")
        
        elif "stats" in mensaje.lower():
            stats = bd.obtener_estadisticas()
            resp.message(stats)
        
        elif "carga" in mensaje.lower():
            # El cerebro procesa la orden
            instruccion = cerebro_ia.procesar_orden_admin(mensaje)
            if instruccion:
                # El brazo ejecuta
                confirmacion = bd.inyectar_disponibilidad(
                    instruccion["id_profesional"],
                    instruccion["fechas"],
                    instruccion["horas"]
                )
                resp.message(f"🤖 {confirmacion}")
            else:
                resp.message("❌ No entendí la orden.\n"
                           "Prueba: 'carga hoy', 'carga mañana', 'carga semana' o 'carga mes'")
        else:
            resp.message("🧐 Estás en modo Admin.\n"
                        "Escribe 'carga...', 'stats' o 'salir'")
    
    # ------------------------------------------------------------------------
    # MÓDULO 30: MÉDICO (EN DESARROLLO)
    # ------------------------------------------------------------------------
    elif mensaje == "30":
        resp.message("👨‍⚕️ *MODULO MÉDICO*\n"
                    "Estado: EN DESARROLLO\n\n"
                    "Próximamente:\n"
                    "• Ver mi agenda diaria\n"
                    "• Marcar asistencia\n"
                    "• Bloquear horarios")
    
    # ------------------------------------------------------------------------
    # MÓDULO 20: PACIENTE (MEJORADO)
    # ------------------------------------------------------------------------
    elif mensaje == "20" or estado.startswith("paciente_"):
        respuesta_texto = procesar_modulo_paciente(telefono, mensaje, estado, datos_temp)
        resp.message(respuesta_texto)
    
    # ------------------------------------------------------------------------
    # MENÚ RAÍZ
    # ------------------------------------------------------------------------
    else:
        bd.actualizar_sesion(telefono, "inicio")
        resp.message("🤖 *SISTEMA ANITA*\n"
                    "Seleccione módulo:\n\n"
                    "20 - Paciente\n"
                    "30 - Médico\n"
                    "40 - Admin")
    
    return str(resp)

# ============================================================================
# MÓDULO PACIENTE - LÓGICA COMPLETA MEJORADA
# ============================================================================

def procesar_modulo_paciente(telefono, mensaje, estado, datos_temp):
    """
    FLUJO MEJORADO:
    1. Elegir especialidad
    2. Ver disponibilidad
    3. Elegir fecha
    4. Elegir hora
    5. RECIÉN AHÍ pedir RUT (solo si hay cupo)
    6. Si no hay cupo → Lista de espera
    """
    
    # ENTRADA AL MÓDULO
    if mensaje == "20":
        bd.actualizar_sesion(telefono, "paciente_menu")
        return ("👤 *MÓDULO PACIENTE*\n\n"
                "¿Qué necesitas?\n\n"
                "1️⃣ Agendar hora\n"
                "2️⃣ Ver mis citas\n"
                "3️⃣ Cancelar cita\n"
                "0️⃣ Volver al menú")
    
    # MENÚ PRINCIPAL PACIENTE
    elif estado == "paciente_menu":
        if mensaje == "1":
            # Opción: Agendar hora - IR DIRECTO A ESPECIALIDADES
            especialidades = bd.obtener_especialidades()
            
            if not especialidades:
                bd.actualizar_sesion(telefono, "paciente_menu")
                return "❌ No hay especialidades disponibles en este momento.\n\nEscribe '20' para volver"
            
            datos_temp['especialidades'] = especialidades
            bd.actualizar_sesion(telefono, "paciente_elegir_especialidad", datos_temp)
            
            mensaje_resp = "🏥 ¿Qué especialidad necesitas?\n\n"
            for idx, esp in enumerate(especialidades, 1):
                mensaje_resp += f"{idx}. {esp}\n"
            mensaje_resp += "\nEscribe el número"
            
            return mensaje_resp
        
        elif mensaje == "2":
            # Opción: Ver mis citas
            bd.actualizar_sesion(telefono, "paciente_pedir_rut_consulta")
            return "📋 Escribe tu RUT para ver tus citas:"
        
        elif mensaje == "3":
            # Opción: Cancelar cita
            bd.actualizar_sesion(telefono, "paciente_pedir_rut_cancelar")
            return "📋 Escribe tu RUT para cancelar una cita:"
        
        elif mensaje == "0":
            bd.actualizar_sesion(telefono, "inicio")
            return ("🤖 *SISTEMA ANITA*\n"
                   "20 - Módulo Paciente\n"
                   "30 - Módulo Médico\n"
                   "40 - Panel Admin")
        else:
            return ("❌ Opción no válida.\n\n"
                   "Escribe:\n"
                   "1 - Agendar\n"
                   "2 - Ver citas\n"
                   "3 - Cancelar\n"
                   "0 - Salir")
    
    # ------------------------------------------------------------------------
    # FLUJO MEJORADO: ESPECIALIDAD → FECHA → HORA → RUT
    # ------------------------------------------------------------------------
    
    # Paso 1: Elegir especialidad
    elif estado == "paciente_elegir_especialidad":
        try:
            opcion = int(mensaje.strip())
            especialidades = datos_temp.get('especialidades', [])
            
            if 1 <= opcion <= len(especialidades):
                especialidad_elegida = especialidades[opcion - 1]
                datos_temp['especialidad'] = especialidad_elegida
                
                # Obtener disponibilidad
                disponibilidad = bd.obtener_disponibilidad_especialidad(especialidad_elegida, limite=30)
                
                if not disponibilidad:
                    # ❌ NO HAY DISPONIBILIDAD → LISTA DE ESPERA
                    bd.actualizar_sesion(telefono, "paciente_sin_disponibilidad", datos_temp)
                    
                    return (f"😔 Lo siento, no hay disponibilidad para "
                           f"{especialidad_elegida} en los próximos días.\n\n"
                           f"¿Qué quieres hacer?\n\n"
                           f"1️⃣ Avisar cuando haya cupo\n"
                           f"2️⃣ Ver otras especialidades\n"
                           f"0️⃣ Volver al menú")
                
                # ✅ SÍ HAY DISPONIBILIDAD
                # Agrupar por fecha
                fechas_disponibles = {}
                for slot in disponibilidad:
                    fecha = slot['fecha']
                    if fecha not in fechas_disponibles:
                        fechas_disponibles[fecha] = []
                    fechas_disponibles[fecha].append(slot)
                
                datos_temp['disponibilidad'] = disponibilidad
                datos_temp['fechas_disponibles'] = list(fechas_disponibles.keys())
                bd.actualizar_sesion(telefono, "paciente_elegir_fecha", datos_temp)
                
                # Mostrar fechas disponibles
                mensaje_resp = f"📅 Disponibilidad {especialidad_elegida}:\n\n"
                for idx, fecha in enumerate(list(fechas_disponibles.keys())[:5], 1):
                    fecha_formateada = bd.formatear_fecha(fecha)
                    cantidad_horas = len(fechas_disponibles[fecha])
                    mensaje_resp += f"{idx}. {fecha_formateada} ({cantidad_horas} horarios)\n"
                
                mensaje_resp += "\nEscribe el número de la fecha"
                return mensaje_resp
            else:
                return f"❌ Opción inválida. Escribe un número entre 1 y {len(especialidades)}"
        except ValueError:
            return "❌ Por favor escribe solo el número de la especialidad"
    
    # ESTADO: Sin disponibilidad (NUEVO)
    elif estado == "paciente_sin_disponibilidad":
        if mensaje == "1":
            # Opción: Lista de espera
            bd.actualizar_sesion(telefono, "paciente_pedir_rut_lista_espera", datos_temp)
            return ("📋 Perfecto! Para avisarte cuando haya cupo,\n"
                   "escribe tu RUT (sin puntos):")
        
        elif mensaje == "2":
            # Ver otras especialidades
            especialidades = bd.obtener_especialidades()
            datos_temp['especialidades'] = especialidades
            bd.actualizar_sesion(telefono, "paciente_elegir_especialidad", datos_temp)
            
            mensaje_resp = "🏥 Otras especialidades disponibles:\n\n"
            for idx, esp in enumerate(especialidades, 1):
                mensaje_resp += f"{idx}. {esp}\n"
            return mensaje_resp
        
        elif mensaje == "0":
            bd.actualizar_sesion(telefono, "paciente_menu")
            return "👤 *MÓDULO PACIENTE*\n\n1️⃣ Agendar hora\n2️⃣ Ver mis citas\n3️⃣ Cancelar cita"
        
        else:
            return "❌ Opción inválida. Escribe 1, 2 o 0"
    
    # ESTADO: Pedir RUT para lista de espera
    elif estado == "paciente_pedir_rut_lista_espera":
        rut = mensaje.strip()
        paciente = bd.buscar_paciente_por_rut(rut)
        
        if paciente:
            # Paciente existe, agregar a lista
            bd.agregar_a_lista_espera(
                id_paciente=paciente['id_paciente'],
                telefono=telefono,
                especialidad=datos_temp['especialidad']
            )
            bd.actualizar_sesion(telefono, "paciente_menu")
            
            return (f"✅ Listo {paciente['nombre']}!\n\n"
                   f"Te avisaremos por WhatsApp cuando haya cupo de "
                   f"{datos_temp['especialidad']}.\n\n"
                   f"Escribe '20' para volver al menú")
        else:
            # Paciente NO existe
            datos_temp['rut_lista'] = rut
            bd.actualizar_sesion(telefono, "paciente_pedir_nombre_lista_espera", datos_temp)
            return "¿Cuál es tu nombre completo?"
    
    # ESTADO: Pedir nombre para lista de espera
    elif estado == "paciente_pedir_nombre_lista_espera":
        nombre = mensaje.strip()
        if len(nombre) < 3:
            return "❌ El nombre es muy corto. Intenta nuevamente:"
        
        # Agregar a lista de espera
        bd.agregar_a_lista_espera(
            id_paciente=None,
            telefono=telefono,
            nombre=nombre,
            rut=datos_temp.get('rut_lista'),
            especialidad=datos_temp['especialidad']
        )
        
        bd.actualizar_sesion(telefono, "paciente_menu")
        
        return (f"✅ Listo {nombre}!\n\n"
               f"Te avisaremos cuando haya cupo de {datos_temp['especialidad']}.\n\n"
               f"Escribe '20' para volver al menú")
    
    # Paso 2: Elegir fecha
    elif estado == "paciente_elegir_fecha":
        try:
            opcion = int(mensaje.strip())
            fechas_disponibles = datos_temp.get('fechas_disponibles', [])
            
            if 1 <= opcion <= len(fechas_disponibles):
                fecha_elegida = fechas_disponibles[opcion - 1]
                datos_temp['fecha_elegida'] = str(fecha_elegida)
                
                # Filtrar horarios de esa fecha
                disponibilidad = datos_temp.get('disponibilidad', [])
                horarios_fecha = [slot for slot in disponibilidad if slot['fecha'] == fecha_elegida]
                
                datos_temp['horarios_fecha'] = horarios_fecha
                bd.actualizar_sesion(telefono, "paciente_elegir_hora", datos_temp)
                
                # Mostrar horarios disponibles
                fecha_formateada = bd.formatear_fecha(fecha_elegida)
                mensaje_resp = f"🕐 Horarios disponibles {fecha_formateada}:\n\n"
                
                for idx, slot in enumerate(horarios_fecha, 1):
                    hora_formateada = bd.formatear_hora(slot['hora_inicio'])
                    mensaje_resp += f"{idx}. {hora_formateada} - Dr. {slot['profesional']}\n"
                
                mensaje_resp += "\nEscribe el número del horario"
                return mensaje_resp
            else:
                return f"❌ Opción inválida. Escribe un número entre 1 y {len(fechas_disponibles)}"
        except ValueError:
            return "❌ Por favor escribe solo el número de la fecha"
    
    # Paso 3: Elegir hora (RECIÉN AQUÍ PEDIR RUT)
    elif estado == "paciente_elegir_hora":
        try:
            opcion = int(mensaje.strip())
            horarios_fecha = datos_temp.get('horarios_fecha', [])
            
            if 1 <= opcion <= len(horarios_fecha):
                slot_elegido = horarios_fecha[opcion - 1]
                datos_temp['slot_elegido'] = slot_elegido
                
                # PEDIR RUT RECIÉN AHORA
                bd.actualizar_sesion(telefono, "paciente_pedir_rut_confirmar", datos_temp)
                
                fecha_formateada = bd.formatear_fecha(slot_elegido['fecha'])
                hora_formateada = bd.formatear_hora(slot_elegido['hora_inicio'])
                
                return (f"✅ Perfecto! Elegiste:\n\n"
                       f"📅 {fecha_formateada}\n"
                       f"🕐 {hora_formateada}\n"
                       f"👨‍⚕️ Dr. {slot_elegido['profesional']}\n\n"
                       f"Para confirmar tu hora, escribe tu RUT\n"
                       f"(sin puntos, ejemplo: 19234567)")
            else:
                return f"❌ Opción inválida. Escribe un número entre 1 y {len(horarios_fecha)}"
        except ValueError:
            return "❌ Por favor escribe solo el número del horario"
    
    # Paso 4: Confirmar con RUT
    elif estado == "paciente_pedir_rut_confirmar":
        rut = mensaje.strip()
        paciente = bd.buscar_paciente_por_rut(rut)
        
        if paciente:
            # Paciente existe - CREAR CITA
            slot_elegido = datos_temp['slot_elegido']
            resultado = bd.crear_cita(
                id_paciente=paciente['id_paciente'],
                id_disponibilidad=slot_elegido['id_disponibilidad']
            )
            
            bd.actualizar_sesion(telefono, "paciente_menu")
            
            if resultado['success']:
                fecha_formateada = bd.formatear_fecha(resultado['fecha'])
                hora_formateada = bd.formatear_hora(resultado['hora'])
                
                return (f"✅ *CITA AGENDADA EXITOSAMENTE*\n\n"
                       f"👤 {paciente['nombre']}\n"
                       f"🏥 {datos_temp['especialidad']}\n"
                       f"👨‍⚕️ Dr. {slot_elegido['profesional']}\n"
                       f"📅 {fecha_formateada}\n"
                       f"🕐 {hora_formateada}\n\n"
                       f"Te enviaremos recordatorio 24hrs antes.\n\n"
                       f"Escribe '20' para volver al menú")
            else:
                return f"{resultado['mensaje']}\n\nEscribe '20' para intentar nuevamente"
        
        else:
            # Paciente NO existe - REGISTRAR
            datos_temp['rut_nuevo'] = rut
            bd.actualizar_sesion(telefono, "paciente_pedir_nombre_nuevo", datos_temp)
            return "🆕 No te encontré en el sistema.\n\nPara registrarte, escribe tu nombre completo:"
    
    # Paso 5: Registrar paciente nuevo
    elif estado == "paciente_pedir_nombre_nuevo":
        nombre = mensaje.strip()
        if len(nombre) < 3:
            return "❌ El nombre es muy corto. Intenta nuevamente:"
        
        # Registrar paciente
        resultado = bd.registrar_paciente(
            rut=datos_temp['rut_nuevo'],
            nombre=nombre,
            telefono=telefono
        )
        
        if resultado['success']:
            # Crear cita
            slot_elegido = datos_temp['slot_elegido']
            resultado_cita = bd.crear_cita(
                id_paciente=resultado['id_paciente'],
                id_disponibilidad=slot_elegido['id_disponibilidad']
            )
            
            bd.actualizar_sesion(telefono, "paciente_menu")
            
            if resultado_cita['success']:
                fecha_formateada = bd.formatear_fecha(resultado_cita['fecha'])
                hora_formateada = bd.formatear_hora(resultado_cita['hora'])
                
                return (f"✅ *CITA AGENDADA EXITOSAMENTE*\n\n"
                       f"👤 {nombre}\n"
                       f"🏥 {datos_temp['especialidad']}\n"
                       f"👨‍⚕️ Dr. {slot_elegido['profesional']}\n"
                       f"📅 {fecha_formateada}\n"
                       f"🕐 {hora_formateada}\n\n"
                       f"¡Bienvenido a nuestra clínica!\n"
                       f"Te enviaremos recordatorio 24hrs antes.\n\n"
                       f"Escribe '20' para volver al menú")
            else:
                return f"{resultado_cita['mensaje']}\n\nEscribe '20' para volver"
        else:
            bd.actualizar_sesion(telefono, "paciente_menu")
            return f"{resultado['mensaje']}\n\nEscribe '20' para volver"
    
    # ------------------------------------------------------------------------
    # FLUJO: VER MIS CITAS
    # ------------------------------------------------------------------------
    
    elif estado == "paciente_pedir_rut_consulta":
        rut = mensaje.strip()
        paciente = bd.buscar_paciente_por_rut(rut)
        
        if paciente:
            citas = bd.obtener_citas_paciente(paciente['id_paciente'])
            
            bd.actualizar_sesion(telefono, "paciente_menu")
            
            if not citas:
                return (f"📋 Hola {paciente['nombre']}\n\n"
                       "No tienes citas agendadas.\n\n"
                       "Escribe '20' para agendar una hora")
            
            mensaje_resp = f"📋 *TUS CITAS* - {paciente['nombre']}\n\n"
            for idx, cita in enumerate(citas[:5], 1):  # Max 5 citas
                fecha_formateada = bd.formatear_fecha(cita['fecha'])
                hora_formateada = bd.formatear_hora(cita['hora_inicio'])
                mensaje_resp += (f"{idx}. {fecha_formateada} - {hora_formateada}\n"
                               f"   Dr. {cita['profesional']} ({cita['especialidad']})\n\n")
            
            mensaje_resp += "Escribe '20' para volver al menú"
            return mensaje_resp
        else:
            bd.actualizar_sesion(telefono, "paciente_menu")
            return f"❌ No encontré el RUT {rut}\n\nEscribe '20' para volver"
    
    # ------------------------------------------------------------------------
    # FLUJO: CANCELAR CITA
    # ------------------------------------------------------------------------
    
    elif estado == "paciente_pedir_rut_cancelar":
        from datetime import datetime
        rut = mensaje.strip()
        paciente = bd.buscar_paciente_por_rut(rut)
        
        if paciente:
            citas = bd.obtener_citas_paciente(paciente['id_paciente'])
            
            # Filtrar solo citas futuras
            hoy = datetime.now().date()
            citas_futuras = [c for c in citas if c['fecha'] >= hoy]
            
            if not citas_futuras:
                bd.actualizar_sesion(telefono, "paciente_menu")
                return "No tienes citas futuras para cancelar.\n\nEscribe '20' para volver"
            
            datos_temp['id_paciente'] = paciente['id_paciente']
            datos_temp['citas_cancelables'] = citas_futuras
            bd.actualizar_sesion(telefono, "paciente_confirmar_cancelacion", datos_temp)
            
            mensaje_resp = "📋 Selecciona la cita a cancelar:\n\n"
            for idx, cita in enumerate(citas_futuras, 1):
                fecha_formateada = bd.formatear_fecha(cita['fecha'])
                hora_formateada = bd.formatear_hora(cita['hora_inicio'])
                mensaje_resp += f"{idx}. {fecha_formateada} - {hora_formateada}\n"
                mensaje_resp += f"   Dr. {cita['profesional']}\n\n"
            
            mensaje_resp += "Escribe el número de la cita"
            return mensaje_resp
        else:
            bd.actualizar_sesion(telefono, "paciente_menu")
            return f"❌ No encontré el RUT {rut}\n\nEscribe '20' para volver"
    
    elif estado == "paciente_confirmar_cancelacion":
        try:
            opcion = int(mensaje.strip())
            citas_cancelables = datos_temp.get('citas_cancelables', [])
            
            if 1 <= opcion <= len(citas_cancelables):
                cita = citas_cancelables[opcion - 1]
                
                resultado = bd.cancelar_cita(
                    id_cita=cita['id_cita'],
                    id_paciente=datos_temp['id_paciente']
                )
                
                bd.actualizar_sesion(telefono, "paciente_menu")
                
                if resultado['success']:
                    fecha_formateada = bd.formatear_fecha(cita['fecha'])
                    hora_formateada = bd.formatear_hora(cita['hora_inicio'])
                    
                    # Notificar lista de espera
                    bd.notificar_lista_espera(cita['especialidad'], cita['fecha'])
                    
                    return (f"✅ Cita cancelada:\n\n"
                           f"📅 {fecha_formateada} - {hora_formateada}\n"
                           f"👨‍⚕️ Dr. {cita['profesional']}\n\n"
                           f"Escribe '20' para volver al menú")
                else:
                    return f"{resultado['mensaje']}\n\nEscribe '20' para volver"
            else:
                return f"❌ Opción inválida. Escribe un número entre 1 y {len(citas_cancelables)}"
        except ValueError:
            return "❌ Por favor escribe solo el número de la cita"
    
    # Estado desconocido
    else:
        bd.actualizar_sesion(telefono, "inicio")
        return ("❌ Sesión perdida.\n\n"
               "🤖 *SISTEMA ANITA*\n"
               "20 - Módulo Paciente\n"
               "30 - Módico\n"
               "40 - Panel Admin")

# ============================================================================
# MAIN
# ============================================================================

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
