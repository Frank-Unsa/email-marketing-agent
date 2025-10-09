# 🎯 Sistema de Grupos Individuales para Estrategias Personalizadas

## 📝 Descripción

Este módulo detecta automáticamente grupos de Mailrelay con un patrón específico y crea grupos individuales para cada suscriptor, permitiendo estrategias de email marketing completamente personalizadas.

## 🔍 ¿Qué hace?

1. **Detecta grupos de Masterclass** con patrón: `grupo-{nombre}-id{X}-S{Y}`
   - Ejemplo: `grupo-Masterclass-id13-S1`
   - `id13`: ID del grupo en Mailrelay
   - `S1`: ID de la estrategia en la base de datos

2. **Para cada suscriptor del grupo**:
   - ✅ Crea un grupo individual en Mailrelay: `User_{subscriber_id}_Individual`
   - ✅ Registra el grupo en `grupos_mailrelay` (tipo: 'individual')
   - ✅ Crea la relación `grupo_estrategias` (vincula grupo con estrategia)
   - ✅ Agrega al suscriptor a su grupo individual
   - ✅ Inicializa al suscriptor en la estrategia (estado: 'nuevo', paso: 0)

3. **Resultado final**: Cada suscriptor tiene:
   - Su propio grupo individual en Mailrelay
   - Vinculación completa en la BD interna
   - Estrategia lista para comenzar a enviar emails automáticamente

## 🚀 Integración al Sistema

### **Ejecución Automática**

El sistema ejecuta esta tarea automáticamente cada **10 minutos** (configurable en `.env`):

```env
PROCESS_INDIVIDUAL_GROUPS_INTERVAL=600  # 10 minutos
```

### **Ejecución Manual**

Puedes ejecutar el script manualmente cuando necesites:

```bash
# Ver qué grupos se procesarían (sin crear nada)
python scripts/process_individual_groups.py --dry-run

# Ejecutar procesamiento real
python scripts/process_individual_groups.py

# Ver ayuda
python scripts/process_individual_groups.py --help
```

## 📋 Requisitos Previos

Para que un grupo sea procesado, debe:

1. ✅ Tener el patrón de nombre correcto: `grupo-{nombre}-id{X}-S{Y}`
2. ✅ La estrategia (S{Y}) debe existir en la tabla `estrategias`
3. ✅ Los suscriptores deben estar en estado `active` en Mailrelay
4. ✅ Los suscriptores deben existir en la tabla `subscribers`

## 🔄 Flujo Completo

```
┌─────────────────────────────────────────────┐
│ 1. Scheduler detecta grupos cada 10 min    │
└──────────────────┬──────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────┐
│ 2. IndividualGroupsManager busca grupos    │
│    con patrón: grupo-Masterclass-idX-SY    │
└──────────────────┬──────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────┐
│ 3. Para cada grupo encontrado:             │
│    - Obtiene suscriptores activos          │
│    - Valida que estrategia exista          │
└──────────────────┬──────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────┐
│ 4. Para cada suscriptor:                   │
│    a) Crea grupo en Mailrelay              │
│    b) Registra en grupos_mailrelay         │
│    c) Vincula con estrategia               │
│    d) Agrega suscriptor al grupo           │
│    e) Inicia en subscriber_estrategias     │
└──────────────────┬──────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────┐
│ 5. Scheduler de envíos comienza a          │
│    procesar la estrategia individual       │
└─────────────────────────────────────────────┘
```

## 📊 Tablas Afectadas

### `grupos_mailrelay`
```sql
- mailrelay_group_id: ID del grupo en Mailrelay
- tipo: 'individual'
- nombre: 'User_{subscriber_id}_Individual'
- descripcion: Info del grupo origen y estrategia
```

### `grupo_estrategias`
```sql
- grupo_id: ID del grupo individual
- estrategia_id: ID de la estrategia extraída del patrón
- activo: 1
```

### `subscriber_grupos`
```sql
- subscriber_id: ID del suscriptor
- grupo_id: ID del grupo individual
```

### `subscriber_estrategias`
```sql
- subscriber_id: ID del suscriptor
- estrategia_id: ID de la estrategia
- estado_estrategia_id: Estado 'nuevo'
- paso_actual: 0
```

## 🎯 Casos de Uso

### **Caso 1: Nuevo grupo de Masterclass**

```
1. Creas grupo en Mailrelay: "grupo-Masterclass-id20-S2"
2. Agregas 50 suscriptores al grupo
3. El sistema detecta el grupo automáticamente
4. Crea 50 grupos individuales:
   - User_101_Individual
   - User_102_Individual
   - ...
   - User_150_Individual
5. Cada suscriptor comienza su estrategia S2 individualmente
```

### **Caso 2: Agregar suscriptores a grupo existente**

```
1. Ya existe: "grupo-Masterclass-id20-S2"
2. Agregas 10 nuevos suscriptores
3. El sistema detecta los nuevos en la próxima ejecución
4. Crea 10 grupos individuales adicionales
5. Inicia sus estrategias automáticamente
```

## ⚙️ Configuración

### **Variables de Entorno (.env)**

```env
# Intervalo de procesamiento (en segundos)
PROCESS_INDIVIDUAL_GROUPS_INTERVAL=600  # 10 minutos

# Intervalo recomendado: 300-1800 (5-30 minutos)
# - Valores bajos: Mayor frecuencia, más carga
# - Valores altos: Menor frecuencia, suscriptores esperan más
```

### **Patrón de Nombres (personalizable)**

En `agent/individual_groups_manager.py`:

```python
# Patrón actual
GROUP_PATTERN = r"grupo-(?P<nombre>\w+)-id(?P<grupo_id>\d+)-S(?P<estrategia>\d+)"

# Puedes modificarlo para otros patrones, ejemplos:
# "MC-id{X}-S{Y}" → r"MC-id(?P<grupo_id>\d+)-S(?P<estrategia>\d+)"
# "{nombre}-G{X}-E{Y}" → r"(?P<nombre>\w+)-G(?P<grupo_id>\d+)-E(?P<estrategia>\d+)"
```

## 📈 Monitoreo

### **Logs**

Los logs se guardan en `logs/agent.log`:

```
[INFO] 🚀 PROCESANDO GRUPOS INDIVIDUALES
[INFO] 📊 Total de grupos en Mailrelay: 25
[INFO] 🎯 Grupos de Masterclass encontrados: 3
[INFO] 📋 Procesando: grupo-Masterclass-id13-S1
[INFO] ✅ Grupo creado en Mailrelay: User_207_Individual (ID: 123)
[INFO] ✅ Suscriptor 207 configurado completamente
...
[INFO] 📊 RESUMEN
[INFO] ✅ Grupos procesados: 3
[INFO] ✅ Grupos individuales creados: 45
[INFO] ✅ Suscriptores configurados: 45
```

### **Base de Datos**

Monitorear tabla `agente_logs`:

```sql
SELECT * FROM agente_logs 
WHERE accion = 'procesar_grupos_individuales'
ORDER BY timestamp DESC
LIMIT 10;
```

## ⚠️ Consideraciones Importantes

### **Límites de Mailrelay**

- ⚠️ **Creación de grupos**: Ten en cuenta los límites de tu plan
- ⚠️ **Rate limits**: El sistema respeta los límites de la API
- ⚠️ Si tienes 1000 suscriptores → 1000 grupos individuales

### **Rendimiento**

- ✅ Procesamiento asíncrono (no bloquea otras tareas)
- ✅ Manejo de errores robusto
- ✅ Evita duplicados automáticamente
- ⚠️ Con muchos suscriptores, el primer procesamiento puede tardar

### **Mantenimiento**

- Los grupos individuales se mantienen automáticamente
- Si un suscriptor se desuscribe, se marca como inactivo
- Los grupos vacíos pueden limpiarse manualmente si lo deseas

## 🐛 Troubleshooting

### **Problema**: No se crean grupos

**Soluciones**:
1. Verifica el patrón del nombre
2. Confirma que la estrategia existe en BD
3. Revisa que los suscriptores estén activos
4. Consulta logs: `logs/agent.log`

### **Problema**: Grupos duplicados

**Solución**: El sistema previene duplicados automáticamente, pero si ocurre:
```bash
# Ejecutar en modo dry-run primero
python scripts/process_individual_groups.py --dry-run
```

### **Problema**: Suscriptores no reciben emails

**Verificar**:
1. `subscriber_estrategias`: ¿Estado = 'nuevo' o 'activo'?
2. `grupo_estrategias`: ¿activo = 1?
3. `boletines`: ¿Existen boletines para la estrategia?

## 📚 Referencias

- **Archivo principal**: `agent/individual_groups_manager.py`
- **Integración**: `agent/campaign_agent.py` (método `process_individual_groups`)
- **Scheduler**: `agent/scheduler.py` (tarea periódica)
- **Script manual**: `scripts/process_individual_groups.py`
- **MCP Client**: `client/mcp_client.py` (método `mailrelay_update_subscriber`)

## 💡 Mejoras Futuras

- [ ] Dashboard para visualizar grupos individuales
- [ ] Limpieza automática de grupos vacíos
- [ ] Notificaciones cuando se crean muchos grupos
- [ ] Reportes de uso de grupos individuales
- [ ] Migración de suscriptores entre estrategias

---

**Documentación actualizada**: Octubre 2025  
**Versión**: 1.0.0
