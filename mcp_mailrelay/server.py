from mcp.server.fastmcp import FastMCP, Context
from mcp.server.session import ServerSession
from typing import Dict, List, Any, Optional
import asyncio
from mailrelay_api import MailrelayClient, SubscriberFilters, CampaignFilters, SubscriberStatus, SortField, SortDirection
from pydantic import BaseModel, Field
import json
from datetime import datetime

# Crear instancia de FastMCP
mcp = FastMCP("Mailrelay Server", instructions="Servidor MCP para interactuar con la API de Mailrelay")

# Inicializar cliente de Mailrelay
mailrelay = MailrelayClient()

# Modelos Pydantic para structured output
class Subscriber(BaseModel):
    id: int
    email: str
    name: Optional[str] = None
    status: str
    subscribed_at: Optional[str] = None
    groups: List[Dict] = Field(default_factory=list, description="Grupos a los que pertenece el suscriptor")

class Campaign(BaseModel):
    id: int
    subject: str
    status: str
    sender_id: int
    target: str
    created_at: str

class Group(BaseModel):
    id: int
    name: str
    subscribers_count: int

class SMTPEmail(BaseModel):
    id: int
    email: str
    status: str
    processed_at: Optional[str] = None
    delivered_at: Optional[str] = None

# Herramientas para suscriptores
@mcp.tool()
async def get_subscribers(
    page: Optional[int] = 1,
    per_page: Optional[int] = 100,
    include_groups: Optional[bool] = False,
    # Status filters
    q_by_status: Optional[str] = None,
    q_banned: Optional[bool] = None,
    q_bounced: Optional[bool] = None,
    q_reported_spam: Optional[bool] = None,
    q_unsubscribed: Optional[bool] = None,
    # Group filters
    q_groups_id_eq_any: Optional[List[int]] = None,
    # ID filters
    q_id_eq: Optional[int] = None,
    q_id_gteq: Optional[int] = None,
    q_id_lteq: Optional[int] = None,
    # Email filters
    q_email_eq: Optional[str] = None,
    q_email_cont: Optional[str] = None,
    # SMS phone filters
    q_sms_phone_eq: Optional[str] = None,
    q_sms_phone_cont: Optional[str] = None,
    # WhatsApp phone filters
    q_whatsapp_phone_eq: Optional[str] = None,
    q_whatsapp_phone_cont: Optional[str] = None,
    # Name filters
    q_name_eq: Optional[str] = None,
    q_name_cont: Optional[str] = None,
    # Score filters
    q_score_eq: Optional[int] = None,
    q_score_gteq: Optional[int] = None,
    q_score_lteq: Optional[int] = None,
    # Date filters (created_at)
    q_created_at_eq: Optional[str] = None,
    q_created_at_gteq: Optional[str] = None,
    q_created_at_lteq: Optional[str] = None,
    # Date filters (updated_at)
    q_updated_at_eq: Optional[str] = None,
    q_updated_at_gteq: Optional[str] = None,
    q_updated_at_lteq: Optional[str] = None,
    # Sorting
    q_s: Optional[str] = None
) -> dict:
    """
    Obtener lista de suscriptores de Mailrelay con filtros avanzados
    
    Parámetros de paginación:
        page: Número de página (inicia en 1, por defecto 1)
        per_page: Registros por página (máximo 10000, por defecto 100)
        include_groups: Incluir grupos del suscriptor (por defecto false)
    
    Filtros de estado:
        q_by_status: 'active', 'inactive', 'disabled'
        q_banned: true/false - Suscriptores baneados
        q_bounced: true/false - Suscriptores que rebotaron
        q_reported_spam: true/false - Suscriptores que reportaron spam
        q_unsubscribed: true/false - Suscriptores que se desuscribieron
    
    Filtros de grupo:
        q_groups_id_eq_any: Lista de IDs de grupos [1, 2, 3]
    
    Filtros de ID:
        q_id_eq: ID igual a (ejemplo: 123)
        q_id_gteq: ID mayor o igual a
        q_id_lteq: ID menor o igual a
    
    Filtros de email:
        q_email_eq: Email igual a (ejemplo: "test@example.com")
        q_email_cont: Email contiene (ejemplo: "gmail")
    
    Filtros de teléfono SMS:
        q_sms_phone_eq: Teléfono SMS igual a
        q_sms_phone_cont: Teléfono SMS contiene
    
    Filtros de WhatsApp:
        q_whatsapp_phone_eq: WhatsApp igual a
        q_whatsapp_phone_cont: WhatsApp contiene
    
    Filtros de nombre:
        q_name_eq: Nombre igual a
        q_name_cont: Nombre contiene
    
    Filtros de score:
        q_score_eq: Score igual a
        q_score_gteq: Score mayor o igual a
        q_score_lteq: Score menor o igual a
    
    Filtros de fecha de creación:
        q_created_at_eq: Creado en fecha exacta (ISO datetime)
        q_created_at_gteq: Creado desde fecha (ISO datetime)
        q_created_at_lteq: Creado hasta fecha (ISO datetime)
    
    Filtros de fecha de actualización:
        q_updated_at_eq: Actualizado en fecha exacta (ISO datetime)
        q_updated_at_gteq: Actualizado desde fecha (ISO datetime)
        q_updated_at_lteq: Actualizado hasta fecha (ISO datetime)
    
    Ordenamiento:
        q_s: Campo y dirección de ordenamiento (ejemplo: "id asc", "email desc", "created_at desc")
             Campos válidos: id, email, sms_phone, whatsapp_phone, name, score, created_at, updated_at
    """
    
    try:
        # Crear instancia de filtros
        filters = SubscriberFilters()
        
        # Aplicar filtros de estado
        if q_by_status:
            if q_by_status == "active":
                filters.by_status(SubscriberStatus.ACTIVE)
            elif q_by_status == "inactive":
                filters.by_status(SubscriberStatus.INACTIVE)
            elif q_by_status == "disabled":
                filters.by_status(SubscriberStatus.DISABLED)
        
        if q_banned is not None:
            filters.banned(q_banned)
        if q_bounced is not None:
            filters.bounced(q_bounced)
        if q_reported_spam is not None:
            filters.reported_spam(q_reported_spam)
        if q_unsubscribed is not None:
            filters.unsubscribed(q_unsubscribed)
        
        # Aplicar filtros de grupo
        if q_groups_id_eq_any:
            filters.in_groups(q_groups_id_eq_any)
        
        # Aplicar filtros de ID
        if q_id_eq is not None:
            filters.id_equals(q_id_eq)
        if q_id_gteq is not None or q_id_lteq is not None:
            filters.id_range(min_id=q_id_gteq, max_id=q_id_lteq)
        
        # Aplicar filtros de email
        if q_email_eq:
            filters.email_equals(q_email_eq)
        if q_email_cont:
            filters.email_contains(q_email_cont)
        
        # Aplicar filtros de teléfono SMS
        if q_sms_phone_eq:
            filters.sms_phone_equals(q_sms_phone_eq)
        if q_sms_phone_cont:
            filters.sms_phone_contains(q_sms_phone_cont)
        
        # Aplicar filtros de WhatsApp
        if q_whatsapp_phone_eq:
            filters.whatsapp_phone_equals(q_whatsapp_phone_eq)
        if q_whatsapp_phone_cont:
            filters.whatsapp_phone_contains(q_whatsapp_phone_cont)
        
        # Aplicar filtros de nombre
        if q_name_eq:
            filters.name_equals(q_name_eq)
        if q_name_cont:
            filters.name_contains(q_name_cont)
        
        # Aplicar filtros de score
        if q_score_eq is not None:
            filters.score_equals(q_score_eq)
        if q_score_gteq is not None or q_score_lteq is not None:
            filters.score_range(min_score=q_score_gteq, max_score=q_score_lteq)
        
        # Aplicar filtros de fecha de creación
        if q_created_at_eq:
            filters.created_at_equals(q_created_at_eq)
        if q_created_at_gteq or q_created_at_lteq:
            filters.created_at_range(from_date=q_created_at_gteq, to_date=q_created_at_lteq)
        
        # Aplicar filtros de fecha de actualización
        if q_updated_at_eq:
            filters.updated_at_equals(q_updated_at_eq)
        if q_updated_at_gteq or q_updated_at_lteq:
            filters.updated_at_range(from_date=q_updated_at_gteq, to_date=q_updated_at_lteq)
        
        # Aplicar ordenamiento
        if q_s:
            # Parsear el string de ordenamiento (ejemplo: "id asc", "email desc")
            parts = q_s.split()
            if len(parts) >= 1:
                field_str = parts[0]
                direction_str = parts[1] if len(parts) > 1 else "asc"
                
                # Mapear string a enum
                field_map = {
                    "id": SortField.ID,
                    "email": SortField.EMAIL,
                    "sms_phone": SortField.SMS_PHONE,
                    "whatsapp_phone": SortField.WHATSAPP_PHONE,
                    "name": SortField.NAME,
                    "score": SortField.SCORE,
                    "created_at": SortField.CREATED_AT,
                    "updated_at": SortField.UPDATED_AT
                }
                
                direction_map = {
                    "asc": SortDirection.ASC,
                    "desc": SortDirection.DESC
                }
                
                if field_str in field_map:
                    sort_field = field_map[field_str]
                    sort_direction = direction_map.get(direction_str, SortDirection.ASC)
                    filters.sort_by(sort_field, sort_direction)
        
        # Llamar a la función correctamente con los parámetros correctos
        response = await mailrelay.get_subscribers(
            page=page or 1,
            per_page=per_page or 100,
            include_groups=include_groups or False,
            filters=filters if filters.filters else None  # Solo pasar filters si tiene contenido
        )
        
        # Verificar el tipo de respuesta para manejar diferentes estructuras
        if isinstance(response, list):
            # Si la respuesta es una lista directa
            return {
                "success": True,
                "data": response,
                "pagination": {
                    "page": page or 1,
                    "per_page": per_page or 100,
                    "total_count": len(response),
                    "total_pages": 1
                },
                "filters_applied": filters.to_params() if filters.filters else {}
            }
        elif isinstance(response, dict):
            # Si la respuesta es un diccionario con metadata
            return {
                "success": True,
                "data": response.get('data', response.get('subscribers', [])),
                "pagination": {
                    "page": response.get('page', page or 1),
                    "per_page": response.get('per_page', per_page or 100),
                    "total_count": response.get('total_count', response.get('total', len(response.get('data', [])))),
                    "total_pages": response.get('total_pages', response.get('pages', 1))
                },
                "filters_applied": filters.to_params() if filters.filters else {},
                "raw_response_keys": list(response.keys()) if isinstance(response, dict) else []
            }
        else:
            # Respuesta inesperada
            return {
                "success": True,
                "data": response,
                "pagination": {
                    "page": page or 1,
                    "per_page": per_page or 100,
                    "total_count": 1,
                    "total_pages": 1
                },
                "filters_applied": filters.to_params() if filters.filters else {},
                "response_type": str(type(response))
            }
        
    except ValueError as ve:
        return {
            "success": False,
            "error": f"Error de validación: {str(ve)}",
            "error_type": "validation_error"
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Error en llamada a API: {str(e)}",
            "error_type": "api_error"
        }
    
@mcp.tool()
async def get_subscriber_by_id(subscriber_id: int) -> dict:
    """
    Obtener un suscriptor específico por ID de Mailrelay
    
    Args:
        subscriber_id: ID del suscriptor a obtener
        
    Returns:
        dict: Información del suscriptor o error
    """
    try:
        # Llamar al método correcto del cliente
        response = await mailrelay.get_subscriber_by_id(subscriber_id)
        
        # Verificar el tipo de respuesta para manejar diferentes estructuras
        if isinstance(response, dict):
            # Si la respuesta contiene 'data', extraerlo
            if 'data' in response:
                subscriber_data = response['data']
            else:
                # Si no tiene 'data', la respuesta completa es el suscriptor
                subscriber_data = response
            
            return {
                "success": True,
                "data": subscriber_data,
                "subscriber_id": subscriber_id
            }
        else:
            # Respuesta inesperada
            return {
                "success": True,
                "data": response,
                "subscriber_id": subscriber_id,
                "response_type": str(type(response))
            }
        
    except ValueError as ve:
        return {
            "success": False,
            "error": f"Error de validación: {str(ve)}",
            "error_type": "validation_error",
            "subscriber_id": subscriber_id
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Error en llamada a API: {str(e)}",
            "error_type": "api_error",
            "subscriber_id": subscriber_id
        }

@mcp.tool()
async def create_subscriber(
    email: str,
    status: str = "inactive",  # por defecto inactivo, para requerir confirmación
    name: Optional[str] = None,
    sms_phone: Optional[str] = None,
    whatsapp_phone: Optional[str] = None,
    address: Optional[str] = None,
    city: Optional[str] = None,
    state: Optional[str] = None,
    country: Optional[str] = None,
    birthday: Optional[str] = None,  # formato "YYYY-MM-DD"
    website: Optional[str] = None,
    locale: Optional[str] = "es",
    time_zone: Optional[str] = "UTC",
    group_ids: Optional[List[int]] = None
) -> dict:
    """
    Crear un nuevo suscriptor en Mailrelay y enviar correo de confirmación si está inactivo.

    Args:
        email: Correo electrónico del suscriptor (obligatorio).
        status: Estado del suscriptor ('active' o 'inactive'). Por defecto 'inactive'.
        name: Nombre del suscriptor.
        sms_phone: Teléfono SMS del suscriptor.
        whatsapp_phone: Teléfono WhatsApp del suscriptor.
        address, city, state, country: Datos de dirección.
        birthday: Fecha de cumpleaños (YYYY-MM-DD).
        website: Sitio web del suscriptor.
        locale: Idioma preferido (ej. 'es', 'en').
        time_zone: Zona horaria.
        group_ids: Lista de IDs de grupos donde asignar al suscriptor.

    Returns:
        dict con información del suscriptor creado y estado del envío de confirmación.
    """
    try:
        # Construcción dinámica del payload
        data = {
            "email": email,
            "status": status,
        }
        if name: data["name"] = name
        if sms_phone: data["sms_phone"] = sms_phone
        if whatsapp_phone: data["whatsapp_phone"] = whatsapp_phone
        if address: data["address"] = address
        if city: data["city"] = city
        if state: data["state"] = state
        if country: data["country"] = country
        if birthday: data["birthday"] = birthday
        if website: data["website"] = website
        if locale: data["locale"] = locale
        if time_zone: data["time_zone"] = time_zone
        if group_ids: data["group_ids"] = group_ids

        # 1) Crear el suscriptor
        response = await mailrelay.create_subscriber(data)

        result = {
            "success": True,
            "subscriber": response,
            "confirmation_email_sent": False
        }

        # 2) Si está inactivo, reenviar correo de confirmación
        if response.get("status") == "inactive" and "id" in response:
            subscriber_id = response["id"]
            try:
                confirm_resp = await mailrelay._make_request(
                    f"subscribers/{subscriber_id}/resend_confirmation_email",
                    method="POST"
                )
                result["confirmation_email_sent"] = True
                result["confirmation_response"] = confirm_resp
            except Exception as e:
                result["confirmation_error"] = f"No se pudo enviar el correo: {str(e)}"

        return result

    except ValueError as ve:
        return {
            "success": False,
            "error": f"Error de validación: {str(ve)}",
            "error_type": "validation_error"
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Error en llamada a API: {str(e)}",
            "error_type": "api_error"
        }

@mcp.tool()
async def remove_subscriber(subscriber_id: int, permanent_delete: bool = False) -> dict:
    """
    Eliminar un suscriptor de Mailrelay.

    Args:
        subscriber_id: ID del suscriptor a eliminar.
        permanent_delete: 
            - False (por defecto): Borrado lógico (soft delete), permite restauración posterior.
            - True: Eliminación permanente de datos (cumple con GDPR).

    Returns:
        dict: Información del resultado de la operación.
    """
    try:
        response = await mailrelay.remove_subscriber(subscriber_id, permanent_delete)

        return {
            "success": True,
            "subscriber_id": subscriber_id,
            "permanent_delete": permanent_delete,
            "response": response
        }
    except ValueError as ve:
        return {
            "success": False,
            "error": f"Error de validación: {str(ve)}",
            "error_type": "validation_error",
            "subscriber_id": subscriber_id
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Error en llamada a API: {str(e)}",
            "error_type": "api_error",
            "subscriber_id": subscriber_id
        }


@mcp.tool()
async def update_subscriber(
    subscriber_id: int,
    name: Optional[str] = None,
    sms_phone: Optional[str] = None,
    whatsapp_phone: Optional[str] = None,
    address: Optional[str] = None,
    city: Optional[str] = None,
    state: Optional[str] = None,
    country: Optional[str] = None,
    birthday: Optional[str] = None,
    website: Optional[str] = None,
    locale: Optional[str] = None,
    time_zone: Optional[str] = None,
    group_ids: Optional[List[int]] = None
) -> dict:
    """
    Actualizar un suscriptor existente en Mailrelay.

    Args:
        subscriber_id: ID del suscriptor.
        name: Nombre del suscriptor.
        sms_phone: Teléfono SMS.
        whatsapp_phone: Teléfono WhatsApp.
        address, city, state, country: Datos de dirección.
        birthday: Fecha de cumpleaños (YYYY-MM-DD).
        website: Sitio web del suscriptor.
        locale: Idioma preferido (ej. 'en', 'es').
        time_zone: Zona horaria.
        group_ids: Lista de IDs de grupos donde asignar al suscriptor.

    Returns:
        dict con información del suscriptor actualizado o error.
    """
    try:
        data = {}
        if name: data["name"] = name
        if sms_phone: data["sms_phone"] = sms_phone
        if whatsapp_phone: data["whatsapp_phone"] = whatsapp_phone
        if address: data["address"] = address
        if city: data["city"] = city
        if state: data["state"] = state
        if country: data["country"] = country
        if birthday: data["birthday"] = birthday
        if website: data["website"] = website
        if locale: data["locale"] = locale
        if time_zone: data["time_zone"] = time_zone
        if group_ids: data["group_ids"] = group_ids

        response = await mailrelay.update_subscriber(subscriber_id, data)

        return {
            "success": True,
            "data": response
        }

    except ValueError as ve:
        return {
            "success": False,
            "error": f"Error de validación: {str(ve)}",
            "error_type": "validation_error"
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Error en llamada a API: {str(e)}",
            "error_type": "api_error"
        }

@mcp.tool()
async def ban_subscriber(subscriber_id: int) -> dict:
    """
    Banear a un suscriptor existente en Mailrelay.

    Args:
        subscriber_id: ID del suscriptor a banear.

    Returns:
        dict con el resultado de la operación.
    """
    try:
        response = await mailrelay.ban_subscriber(subscriber_id)
        return {
            "success": True,
            "data": response
        }
    except ValueError as ve:
        return {
            "success": False,
            "error": f"Error de validación: {str(ve)}",
            "error_type": "validation_error"
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Error en llamada a API: {str(e)}",
            "error_type": "api_error"
        }

@mcp.tool()
async def resend_confirmation_email(subscriber_id: int) -> dict:
    """
    Reenviar el correo de confirmación a un suscriptor inactivo en Mailrelay.

    Args:
        subscriber_id: ID del suscriptor al que se le reenviará el correo de confirmación.

    Returns:
        dict con el resultado de la operación, indicando éxito o error.
    """
    try:
        response = await mailrelay.resend_confirmation_email(subscriber_id)
        return {"success": True, "data": response}
    except ValueError as ve:
        return {
            "success": False,
            "error": f"Error de validación: {str(ve)}",
            "error_type": "validation_error"
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Error en llamada a API: {str(e)}",
            "error_type": "api_error"
        }

@mcp.tool()
async def restore_subscriber(subscriber_id: int) -> dict:
    """
    Restaurar un suscriptor eliminado en Mailrelay.

    Args:
        subscriber_id: ID del suscriptor que se desea restaurar.

    Returns:
        dict con el resultado de la operación, indicando éxito o error.
    """
    try:
        response = await mailrelay.restore_subscriber(subscriber_id)
        return {"success": True, "data": response}
    except ValueError as ve:
        return {
            "success": False,
            "error": f"Error de validación: {str(ve)}",
            "error_type": "validation_error"
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Error en llamada a API: {str(e)}",
            "error_type": "api_error"
        }

@mcp.tool()
async def unban_subscriber(subscriber_id: int) -> dict:
    """
    Levantar la suspensión de un suscriptor en Mailrelay.

    Args:
        subscriber_id: ID del suscriptor al que se desea levantar la suspensión.

    Returns:
        dict con el resultado de la operación, indicando éxito o error.
    """
    try:
        response = await mailrelay.unban_subscriber(subscriber_id)
        return {"success": True, "data": response}
    except ValueError as ve:
        return {
            "success": False,
            "error": f"Error de validación: {str(ve)}",
            "error_type": "validation_error"
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Error en llamada a API: {str(e)}",
            "error_type": "api_error"
        }

from typing import List, Optional

@mcp.tool()
async def bulk_update_subscribers(
    bulk_action: str,
    group_id: int,
    all_subscribers: bool = False,
    subscriber_ids: Optional[List[int]] = None,
    callback_url: Optional[str] = None
) -> dict:
    """
    Actualizar múltiples suscriptores en Mailrelay de manera masiva.

    Esta función permite realizar acciones masivas sobre los suscriptores, como
    removerlos de un grupo. Es un método asincrónico: la operación se procesa en 
    segundo plano y puede tardar varios minutos según la cantidad de suscriptores.
    Se puede especificar un callback_url para recibir notificación cuando la tarea 
    finalice.

    Args:
        bulk_action: Acción a realizar (por ejemplo, 'remove_from_group').
        group_id: ID del grupo asociado a la acción.
        all_subscribers: Si es True, la acción se aplica a todos los suscriptores.
        subscriber_ids: Lista de IDs de suscriptores a actualizar (opcional si all_subscribers=True).
        callback_url: URL para recibir un POST cuando la tarea haya finalizado (opcional).

    Returns:
        dict con el resultado de la operación, indicando éxito o error.
    """
    try:
        response = await mailrelay.bulk_update_subscribers(
            bulk_action, group_id, all_subscribers, subscriber_ids, callback_url
        )
        return {"success": True, "data": response}
    except ValueError as ve:
        return {
            "success": False,
            "error": f"Error de validación: {str(ve)}",
            "error_type": "validation_error"
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Error en llamada a API: {str(e)}",
            "error_type": "api_error"
        }

@mcp.tool()
async def get_deleted_subscribers(
    page: Optional[int] = 1,
    per_page: Optional[int] = 100,
    # Filtros de ID
    q_id_eq: Optional[int] = None,
    q_id_gteq: Optional[int] = None,
    q_id_lteq: Optional[int] = None,
    # Filtros de email
    q_email_eq: Optional[str] = None,
    q_email_cont: Optional[str] = None,
    # Filtros de teléfono SMS
    q_sms_phone_eq: Optional[str] = None,
    q_sms_phone_cont: Optional[str] = None,
    # Filtros de WhatsApp
    q_whatsapp_phone_eq: Optional[str] = None,
    q_whatsapp_phone_cont: Optional[str] = None,
    # Filtros de fecha de eliminación
    q_deleted_at_eq: Optional[str] = None,
    q_deleted_at_gteq: Optional[str] = None,
    q_deleted_at_lteq: Optional[str] = None,
    # Filtros de fecha de creación
    q_created_at_eq: Optional[str] = None,
    q_created_at_gteq: Optional[str] = None,
    q_created_at_lteq: Optional[str] = None,
    # Filtros de fecha de actualización
    q_updated_at_eq: Optional[str] = None,
    q_updated_at_gteq: Optional[str] = None,
    q_updated_at_lteq: Optional[str] = None,
    # Ordenamiento
    q_s: Optional[str] = None
) -> dict:
    """
    Obtener suscriptores eliminados de Mailrelay con filtros avanzados.
    Maneja respuestas tipo lista o diccionario.
    """
    try:
        # Crear filtros
        filters = SubscriberFilters()

        # Filtros de ID
        if q_id_eq is not None:
            filters.id_equals(q_id_eq)
        if q_id_gteq is not None or q_id_lteq is not None:
            filters.id_range(min_id=q_id_gteq, max_id=q_id_lteq)

        # Filtros de email
        if q_email_eq:
            filters.email_equals(q_email_eq)
        if q_email_cont:
            filters.email_contains(q_email_cont)

        # Filtros de SMS
        if q_sms_phone_eq:
            filters.sms_phone_equals(q_sms_phone_eq)
        if q_sms_phone_cont:
            filters.sms_phone_contains(q_sms_phone_cont)

        # Filtros de WhatsApp
        if q_whatsapp_phone_eq:
            filters.whatsapp_phone_equals(q_whatsapp_phone_eq)
        if q_whatsapp_phone_cont:
            filters.whatsapp_phone_contains(q_whatsapp_phone_cont)

        # Fechas de eliminación
        if q_deleted_at_eq:
            filters.filters['q[deleted_at_eq]'] = q_deleted_at_eq
        if q_deleted_at_gteq:
            filters.filters['q[deleted_at_gteq]'] = q_deleted_at_gteq
        if q_deleted_at_lteq:
            filters.filters['q[deleted_at_lteq]'] = q_deleted_at_lteq

        # Fechas de creación
        if q_created_at_eq:
            filters.created_at_equals(q_created_at_eq)
        if q_created_at_gteq or q_created_at_lteq:
            filters.created_at_range(from_date=q_created_at_gteq, to_date=q_created_at_lteq)

        # Fechas de actualización
        if q_updated_at_eq:
            filters.updated_at_equals(q_updated_at_eq)
        if q_updated_at_gteq or q_updated_at_lteq:
            filters.updated_at_range(from_date=q_updated_at_gteq, to_date=q_updated_at_lteq)

        # Ordenamiento
        if q_s:
            parts = q_s.split()
            if len(parts) >= 1:
                field_str = parts[0]
                direction_str = parts[1] if len(parts) > 1 else "asc"
                field_map = {
                    "id": SortField.ID,
                    "email": SortField.EMAIL,
                    "sms_phone": SortField.SMS_PHONE,
                    "whatsapp_phone": SortField.WHATSAPP_PHONE,
                    "name": SortField.NAME,
                    "score": SortField.SCORE,
                    "created_at": SortField.CREATED_AT,
                    "updated_at": SortField.UPDATED_AT,
                    "deleted_at": SortField.UPDATED_AT  # Mapear deleted_at al enum temporal
                }
                direction_map = {"asc": SortDirection.ASC, "desc": SortDirection.DESC}
                if field_str in field_map:
                    filters.sort_by(field_map[field_str], direction_map.get(direction_str, SortDirection.ASC))

        # Llamar a Mailrelay
        response = await mailrelay.get_deleted_subscribers(
            page=page or 1,
            per_page=per_page or 100,
            filters=filters if filters.filters else None
        )

        # Manejo de respuesta: lista o dict
        if isinstance(response, list):
            # Si la respuesta es una lista, devolverla directamente con paginación calculada
            return {
                "success": True,
                "data": response,
                "pagination": {
                    "page": page or 1,
                    "per_page": per_page or 100,
                    "total_count": len(response),
                    "total_pages": 1
                },
                "filters_applied": filters.to_params(),
                "raw_response_type": "list"
            }
        elif isinstance(response, dict):
            # Si la respuesta es un dict, intentar extraer los datos
            return {
                "success": True,
                "data": response.get('data', response.get('subscribers', [])),
                "pagination": {
                    "page": response.get('page', page or 1),
                    "per_page": response.get('per_page', per_page or 100),
                    "total_count": response.get('total_count', response.get('total', len(response.get('data', [])))),
                    "total_pages": response.get('total_pages', response.get('pages', 1))
                },
                "filters_applied": filters.to_params(),
                "raw_response_keys": list(response.keys())
            }
        else:
            # Si la respuesta es de otro tipo, devolverla como está
            return {
                "success": True,
                "data": response,
                "pagination": {
                    "page": page or 1,
                    "per_page": per_page or 100,
                    "total_count": 1,
                    "total_pages": 1
                },
                "filters_applied": filters.to_params(),
                "raw_response_type": str(type(response))
            }

    except ValueError as ve:
        return {"success": False, "error": f"Error de validación: {str(ve)}", "error_type": "validation_error"}
    except Exception as e:
        return {"success": False, "error": f"Error en llamada a API: {str(e)}", "error_type": "api_error"}

# Herramientas para campañas
@mcp.tool()
async def get_campaigns(
    page: Optional[int] = 1,
    per_page: Optional[int] = 50,
    q_id_eq: Optional[int] = None,
    q_id_gteq: Optional[int] = None,
    q_id_lteq: Optional[int] = None,
    q_subject_eq: Optional[str] = None,
    q_subject_cont: Optional[str] = None,
    q_sender_id_eq: Optional[int] = None,
    q_campaign_folder_id_eq: Optional[int] = None,
    q_segment_id_eq: Optional[int] = None,
    q_html_cont: Optional[str] = None,
    q_target_eq: Optional[str] = None,
    q_created_at_gteq: Optional[str] = None,
    q_created_at_lteq: Optional[str] = None,
    q_updated_at_gteq: Optional[str] = None,
    q_updated_at_lteq: Optional[str] = None,
    q_s: Optional[str] = None
) -> dict:
    """
    Obtener campañas de Mailrelay con filtros avanzados y paginación.
    
    Parámetros de paginación:
        page: Número de página (inicia en 1, por defecto 1)
        per_page: Registros por página (máximo 1000, por defecto 50)
    
    Filtros de ID:
        q_id_eq: ID igual a (ejemplo: 123)
        q_id_gteq: ID mayor o igual a
        q_id_lteq: ID menor o igual a
    
    Filtros de asunto:
        q_subject_eq: Asunto exacto de la campaña
        q_subject_cont: Asunto contiene (ejemplo: "promoción")
    
    Filtros por remitente:
        q_sender_id_eq: ID del remitente
    
    Filtros por carpeta:
        q_campaign_folder_id_eq: ID de la carpeta de campañas
    
    Filtros por segmento:
        q_segment_id_eq: ID del segmento de destino
    
    Filtros por contenido:
        q_html_cont: Contenido HTML contiene una cadena de texto
        q_target_eq: Target exacto de la campaña
    
    Filtros de fecha de creación:
        q_created_at_gteq: Campañas creadas desde fecha (ISO datetime)
        q_created_at_lteq: Campañas creadas hasta fecha (ISO datetime)
    
    Filtros de fecha de actualización:
        q_updated_at_gteq: Campañas actualizadas desde fecha (ISO datetime)
        q_updated_at_lteq: Campañas actualizadas hasta fecha (ISO datetime)
    
    Ordenamiento:
        q_s: Campo y dirección de ordenamiento (ejemplo: "id asc", "subject desc", "created_at desc")
             Campos válidos: id, subject, sender_id, campaign_folder_id, segment_id, created_at, updated_at
    """

    try:
        filters = CampaignFilters()

        if q_id_eq: filters.id_equals(q_id_eq)
        if q_id_gteq or q_id_lteq: filters.id_range(q_id_gteq, q_id_lteq)
        if q_subject_eq: filters.subject_equals(q_subject_eq)
        if q_subject_cont: filters.subject_contains(q_subject_cont)
        if q_sender_id_eq: filters.sender_equals(q_sender_id_eq)
        if q_campaign_folder_id_eq: filters.folder_equals(q_campaign_folder_id_eq)
        if q_segment_id_eq: filters.segment_equals(q_segment_id_eq)
        if q_html_cont: filters.html_contains(q_html_cont)
        if q_target_eq: filters.target_equals(q_target_eq)
        if q_created_at_gteq or q_created_at_lteq: filters.created_at_range(q_created_at_gteq, q_created_at_lteq)
        if q_updated_at_gteq or q_updated_at_lteq: filters.updated_at_range(q_updated_at_gteq, q_updated_at_lteq)
        if q_s: 
            parts = q_s.split()
            filters.sort_by(parts[0], parts[1] if len(parts) > 1 else "asc")

        response = await mailrelay.get_campaigns(page=page, per_page=per_page, filters=filters)

        return {
            "success": True,
            "data": response,
            "filters_applied": filters.to_params() if filters.filters else {}
        }
    except Exception as e:
        return {"success": False, "error": str(e)}

@mcp.tool()
async def get_campaign_by_id(campaign_id: int) -> dict:
    """
    Obtener una campaña específica por ID desde Mailrelay.
    
    Args:
        campaign_id: ID de la campaña a obtener.
        
    Returns:
        dict: Información detallada de la campaña.
    """
    try:
        response = await mailrelay.get_campaign_by_id(campaign_id)

        if isinstance(response, dict):
            return {
                "success": True,
                "data": response.get("data", response),
                "campaign_id": campaign_id
            }
        else:
            return {
                "success": True,
                "data": response,
                "campaign_id": campaign_id,
                "response_type": str(type(response))
            }
    
    except ValueError as ve:
        return {
            "success": False,
            "error": f"Error de validación: {str(ve)}",
            "error_type": "validation_error",
            "campaign_id": campaign_id
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Error en llamada a API: {str(e)}",
            "error_type": "api_error",
            "campaign_id": campaign_id
        }

@mcp.tool()
async def add_campaign(
    sender_id: int,
    subject: str,
    html: str,
    target: str,
    preview_text: Optional[str] = None,
    segment_id: Optional[int] = None,
    group_ids: Optional[List[int]] = None,
    campaign_folder_id: Optional[int] = None,
    url_token: Optional[bool] = False,
    analytics_utm_campaign: Optional[str] = None,
    use_premailer: Optional[bool] = False,
    reply_to: Optional[str] = None
) -> dict:
    """
    Crear una nueva campaña en Mailrelay.
    
    Campos obligatorios:
        sender_id (int): ID del remitente de la campaña.
        subject (str): Asunto del correo.
        html (str): Contenido HTML de la campaña.
        target (str): Público objetivo. Valores permitidos: "groups" o "segment".
    
    Campos opcionales:
        preview_text (str): Texto de vista previa que aparece en clientes de correo.
        segment_id (int): ID del segmento (obligatorio si target="segment").
        group_ids (list[int]): Lista de IDs de grupos (obligatorio si target="groups").
                               Ejemplo: [1, 4, 5]
        campaign_folder_id (int): ID de la carpeta donde se almacenará la campaña.
        url_token (bool): Si es True, agrega tokens heredados en URLs.
        analytics_utm_campaign (str): Etiqueta UTM para seguimiento en Google Analytics™.
        use_premailer (bool): Si es True, aplica correcciones comunes de HTML para compatibilidad
                              en clientes de correo electrónico.
        reply_to (str): Dirección de correo para responder.
    """
    try:
        # Validaciones básicas
        if not sender_id or sender_id <= 0:
            raise ValueError("sender_id debe ser un entero positivo")
        if not subject or not subject.strip():
            raise ValueError("subject es obligatorio")
        if not html or not html.strip():
            raise ValueError("html es obligatorio")
        if target not in ["groups", "segment"]:
            raise ValueError("target debe ser 'groups' o 'segment'")
        
        # Validaciones específicas por target
        if target == "segment" and not segment_id:
            raise ValueError("segment_id es obligatorio cuando target='segment'")
        if target == "groups" and not group_ids:
            raise ValueError("group_ids es obligatorio cuando target='groups'")

        # Llamar al método de la API con todos los parámetros individualmente
        response = await mailrelay.add_campaign(
            sender_id=sender_id,
            subject=subject.strip(),
            html=html.strip(),
            target=target,
            preview_text=preview_text.strip() if preview_text else None,
            segment_id=segment_id,
            group_ids=group_ids,
            campaign_folder_id=campaign_folder_id,
            url_token=url_token,
            analytics_utm_campaign=analytics_utm_campaign.strip() if analytics_utm_campaign else None,
            use_premailer=use_premailer,
            reply_to=reply_to.strip() if reply_to else None
        )

        return {
            "success": True,
            "data": response,
            "input": {
                "sender_id": sender_id,
                "subject": subject,
                "target": target,
                "preview_text": preview_text,
                "segment_id": segment_id,
                "group_ids": group_ids,
                "campaign_folder_id": campaign_folder_id,
                "url_token": url_token,
                "analytics_utm_campaign": analytics_utm_campaign,
                "use_premailer": use_premailer,
                "reply_to": reply_to
            }
        }
    except ValueError as ve:
        return {
            "success": False,
            "error": f"Error de validación: {str(ve)}",
            "error_type": "validation_error"
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Error en llamada a API: {str(e)}",
            "error_type": "api_error"
        }

@mcp.tool()
async def remove_campaign(campaign_id: int) -> dict:
    """
    Eliminar una campaña de Mailrelay por ID.
    
    Args:
        campaign_id: ID de la campaña a eliminar.

    Returns:
        dict: Resultado de la eliminación.
    """
    try:
        response = await mailrelay.remove_campaign(campaign_id)

        if isinstance(response, dict):
            return {
                "success": True,
                "message": f"Campaña con ID {campaign_id} eliminada correctamente.",
                "data": response
            }
        else:
            return {
                "success": True,
                "message": f"Campaña con ID {campaign_id} eliminada.",
                "response_type": str(type(response))
            }

    except ValueError as ve:
        return {
            "success": False,
            "error": f"Error de validación: {str(ve)}",
            "error_type": "validation_error",
            "campaign_id": campaign_id
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Error en llamada a API: {str(e)}",
            "error_type": "api_error",
            "campaign_id": campaign_id
        }
    
@mcp.tool()
async def update_campaign(
    campaign_id: int,
    sender_id: Optional[int] = None,
    subject: Optional[str] = None,
    preview_text: Optional[str] = None,
    html: Optional[str] = None,
    target: Optional[str] = None,
    segment_id: Optional[int] = None,
    group_ids: Optional[List[int]] = None,
    campaign_folder_id: Optional[int] = None,
    url_token: Optional[bool] = None,
    analytics_utm_campaign: Optional[str] = None,
    use_premailer: Optional[bool] = None,
    reply_to: Optional[str] = None
) -> dict:
    """
    Actualizar una campaña existente en Mailrelay.

    Args:
        campaign_id: ID de la campaña a actualizar.
        sender_id: ID del remitente.
        subject: Asunto de la campaña.
        preview_text: Texto de previsualización.
        html: Contenido HTML del correo.
        target: Destinatarios (groups o segment).
        segment_id: ID del segmento (si target = segment).
        group_ids: Lista de IDs de grupos (si target = groups).
        campaign_folder_id: Carpeta de la campaña.
        url_token: Añadir tokens a las URLs.
        analytics_utm_campaign: Nombre de campaña para Google Analytics.
        use_premailer: Aplicar fixes para clientes de correo.
        reply_to: Dirección de respuesta.

    Returns:
        dict: Respuesta de la API de Mailrelay.
    """
    try:
        payload = {}

        if sender_id is not None: payload["sender_id"] = sender_id
        if subject is not None: payload["subject"] = subject
        if preview_text is not None: payload["preview_text"] = preview_text
        if html is not None: payload["html"] = html
        if target is not None: payload["target"] = target
        if segment_id is not None: payload["segment_id"] = segment_id
        if group_ids is not None: payload["group_ids"] = group_ids
        if campaign_folder_id is not None: payload["campaign_folder_id"] = campaign_folder_id
        if url_token is not None: payload["url_token"] = url_token
        if analytics_utm_campaign is not None: payload["analytics_utm_campaign"] = analytics_utm_campaign
        if use_premailer is not None: payload["use_premailer"] = use_premailer
        if reply_to is not None: payload["reply_to"] = reply_to

        response = await mailrelay.update_campaign(campaign_id, payload)

        return {
            "success": True,
            "message": f"Campaña con ID {campaign_id} actualizada correctamente.",
            "data": response
        }

    except ValueError as ve:
        return {
            "success": False,
            "error": f"Error de validación: {str(ve)}",
            "error_type": "validation_error",
            "campaign_id": campaign_id
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Error en llamada a API: {str(e)}",
            "error_type": "api_error",
            "campaign_id": campaign_id
        }

@mcp.tool()
async def send_campaign(
    campaign_id: int,
    target: str,
    group_ids: Optional[List[int]] = None,
    segment_id: Optional[int] = None,
    scheduled_at: Optional[str] = None,
    callback_url: Optional[str] = None
) -> dict:
    """
    Enviar una campaña a grupos o a un segmento específico en Mailrelay.

    Args:
        campaign_id: ID de la campaña.
        target: 'groups' o 'segment'.
        group_ids: Lista de IDs de grupos (requerido si target='groups').
        segment_id: ID del segmento (requerido si target='segment').
        scheduled_at: Fecha/hora UTC programada (YYYY-MM-DD HH:MM:SS).
        callback_url: URL para recibir notificación tras el envío.

    Returns:
        dict con el resultado del envío o error.
    """
    try:
        response = await mailrelay.send_campaign(
            campaign_id=campaign_id,
            target=target,
            group_ids=group_ids,
            segment_id=segment_id,
            scheduled_at=scheduled_at,
            callback_url=callback_url
        )

        return {
            "success": True,
            "data": response,
            "input": {
                "campaign_id": campaign_id,
                "target": target,
                "group_ids": group_ids,
                "segment_id": segment_id,
                "scheduled_at": scheduled_at,
                "callback_url": callback_url
            }
        }

    except ValueError as ve:
        return {
            "success": False,
            "error": f"Error de validación: {str(ve)}",
            "error_type": "validation_error"
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Error en llamada a API: {str(e)}",
            "error_type": "api_error"
        }

@mcp.tool()
async def send_test_campaign(
    campaign_id: int,
    test_emails: str
) -> dict:
    """
    Enviar una campaña de prueba a correos electrónicos de test.

    Args:
        campaign_id: ID de la campaña.
        test_emails: Correos de prueba separados por comas. 
                     Ejemplo: "john@example.org,lisa@example.org".

    Returns:
        dict con el resultado del envío o error.
    """
    try:
        response = await mailrelay.send_test_campaign(
            campaign_id=campaign_id,
            test_emails=test_emails.strip()
        )

        return {
            "success": True,
            "data": response,
            "input": {
                "campaign_id": campaign_id,
                "test_emails": test_emails
            }
        }

    except ValueError as ve:
        return {
            "success": False,
            "error": f"Error de validación: {str(ve)}",
            "error_type": "validation_error"
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Error en llamada a API: {str(e)}",
            "error_type": "api_error"
        }

# Herramientas para campañas enviadas

@mcp.tool()
async def get_sent_campaigns(
    page: Optional[int] = 1,
    per_page: Optional[int] = 100,
    # Filtros de ID
    q_id_eq: Optional[int] = None,
    q_id_gteq: Optional[int] = None,
    q_id_lteq: Optional[int] = None,
    # Filtros de subject
    q_subject_eq: Optional[str] = None,
    q_subject_cont: Optional[str] = None,
    # Filtros de sender_id
    q_sender_id_eq: Optional[int] = None,
    q_sender_id_gteq: Optional[int] = None,
    q_sender_id_lteq: Optional[int] = None,
    # Filtros de status
    q_status_eq: Optional[str] = None,
    q_status_cont: Optional[str] = None,
    # Filtros de fecha de creación
    q_created_at_eq: Optional[str] = None,
    q_created_at_gteq: Optional[str] = None,
    q_created_at_lteq: Optional[str] = None,
    # Ordenamiento
    q_s: Optional[str] = None
) -> dict:
    """
    Obtener campañas enviadas de Mailrelay con filtros avanzados.
    Maneja respuestas tipo lista o diccionario.
    """
    try:
        # Crear filtros
        filters = SubscriberFilters()

        # Filtros de ID
        if q_id_eq is not None:
            filters.filters["q[id_eq]"] = q_id_eq
        if q_id_gteq is not None:
            filters.filters["q[id_gteq]"] = q_id_gteq
        if q_id_lteq is not None:
            filters.filters["q[id_lteq]"] = q_id_lteq

        # Filtros de subject
        if q_subject_eq:
            filters.filters["q[subject_eq]"] = q_subject_eq
        if q_subject_cont:
            filters.filters["q[subject_cont]"] = q_subject_cont

        # Filtros de sender_id
        if q_sender_id_eq is not None:
            filters.filters["q[sender_id_eq]"] = q_sender_id_eq
        if q_sender_id_gteq is not None:
            filters.filters["q[sender_id_gteq]"] = q_sender_id_gteq
        if q_sender_id_lteq is not None:
            filters.filters["q[sender_id_lteq]"] = q_sender_id_lteq

        # Filtros de status
        if q_status_eq:
            filters.filters["q[status_eq]"] = q_status_eq
        if q_status_cont:
            filters.filters["q[status_cont]"] = q_status_cont

        # Filtros de fechas de creación
        if q_created_at_eq:
            filters.filters["q[created_at_eq]"] = q_created_at_eq
        if q_created_at_gteq:
            filters.filters["q[created_at_gteq]"] = q_created_at_gteq
        if q_created_at_lteq:
            filters.filters["q[created_at_lteq]"] = q_created_at_lteq

        # Ordenamiento
        if q_s:
            filters.filters["q[s]"] = q_s

        # Llamar a Mailrelay
        response = await mailrelay.get_sent_campaigns(
            page=page or 1,
            per_page=per_page or 100,
            filters=filters if filters.filters else None
        )

        # Manejo de respuesta: lista o dict
        if isinstance(response, list):
            return {
                "success": True,
                "data": response,
                "pagination": {
                    "page": page or 1,
                    "per_page": per_page or 100,
                    "total_count": len(response),
                    "total_pages": 1
                },
                "filters_applied": filters.to_params(),
                "raw_response_type": "list"
            }
        elif isinstance(response, dict):
            return {
                "success": True,
                "data": response.get('data', response.get('campaigns', [])),
                "pagination": {
                    "page": response.get('page', page or 1),
                    "per_page": response.get('per_page', per_page or 100),
                    "total_count": response.get('total_count', len(response.get('data', []))),
                    "total_pages": response.get('total_pages', 1)
                },
                "filters_applied": filters.to_params(),
                "raw_response_keys": list(response.keys())
            }
        else:
            return {
                "success": True,
                "data": response,
                "pagination": {
                    "page": page or 1,
                    "per_page": per_page or 100,
                    "total_count": 1,
                    "total_pages": 1
                },
                "filters_applied": filters.to_params(),
                "raw_response_type": str(type(response))
            }

    except ValueError as ve:
        return {"success": False, "error": f"Error de validación: {str(ve)}", "error_type": "validation_error"}
    except Exception as e:
        return {"success": False, "error": f"Error en llamada a API: {str(e)}", "error_type": "api_error"}

@mcp.tool()
async def get_sent_campaign_by_id(campaign_id: int) -> dict:
    """
    Obtener una campaña enviada específica desde Mailrelay.
    """
    try:
        response = await mailrelay.get_sent_campaign_by_id(campaign_id)

        if isinstance(response, dict):
            return {
                "success": True,
                "data": response,
                "raw_response_keys": list(response.keys())
            }
        elif isinstance(response, list):
            # En caso de que la API devuelva lista (no debería, pero prevenimos)
            return {
                "success": True,
                "data": response,
                "raw_response_type": "list",
                "total_count": len(response)
            }
        else:
            return {
                "success": True,
                "data": response,
                "raw_response_type": str(type(response))
            }

    except ValueError as ve:
        return {
            "success": False,
            "error": f"Error de validación: {str(ve)}",
            "error_type": "validation_error"
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Error en llamada a API: {str(e)}",
            "error_type": "api_error"
        }

@mcp.tool()
async def cancel_sent_campaign(campaign_id: int) -> dict:
    """
    Cancelar una campaña enviada en Mailrelay.

    Args:
        campaign_id: ID de la campaña a cancelar.

    Returns:
        dict: Resultado de la cancelación.
    """
    try:
        response = await mailrelay.cancel_sent_campaign(campaign_id)

        if isinstance(response, dict):
            return {
                "success": True,
                "data": response.get("data", response),
                "campaign_id": campaign_id
            }
        else:
            return {
                "success": True,
                "data": response,
                "campaign_id": campaign_id,
                "response_type": str(type(response))
            }

    except ValueError as ve:
        return {
            "success": False,
            "error": f"Error de validación: {str(ve)}",
            "error_type": "validation_error",
            "campaign_id": campaign_id
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Error en llamada a API: {str(e)}",
            "error_type": "api_error",
            "campaign_id": campaign_id
        }

@mcp.tool()
async def get_sent_campaign_clicks(
    campaign_id: int,
    unique: Optional[bool] = None,
    page: Optional[int] = 1,
    per_page: Optional[int] = 100,
    browser_eq: Optional[str] = None,
    browser_cont: Optional[str] = None,
    city_eq: Optional[str] = None,
    city_cont: Optional[str] = None,
    state_eq: Optional[str] = None,
    state_cont: Optional[str] = None,
    country_eq: Optional[str] = None,
    country_cont: Optional[str] = None,
    ip_eq: Optional[str] = None,
    ip_cont: Optional[str] = None,
    sort: Optional[str] = None
) -> dict:
    """
    Obtener los clics de una campaña enviada en Mailrelay.

    Args:
        campaign_id: ID de la campaña enviada.
        unique: Si se desea agrupar clics únicos por correo enviado.
        page: Número de página.
        per_page: Número de registros por página (máx. 10000).
        browser_eq, browser_cont, city_eq, city_cont, state_eq, state_cont, 
        country_eq, country_cont, ip_eq, ip_cont: filtros opcionales.
        sort: Ordenar por 'browser', 'city', 'state', 'country' o 'ip'.

    Returns:
        dict: Información de los clics de la campaña.
    """
    try:
        response = await mailrelay.get_sent_campaign_clicks(
            campaign_id=campaign_id,
            unique=unique,
            page=page,
            per_page=per_page,
            browser_eq=browser_eq,
            browser_cont=browser_cont,
            city_eq=city_eq,
            city_cont=city_cont,
            state_eq=state_eq,
            state_cont=state_cont,
            country_eq=country_eq,
            country_cont=country_cont,
            ip_eq=ip_eq,
            ip_cont=ip_cont,
            sort=sort
        )

        return {
            "success": True,
            "data": response,
            "campaign_id": campaign_id
        }

    except ValueError as ve:
        return {
            "success": False,
            "error": f"Error de validación: {str(ve)}",
            "error_type": "validation_error",
            "campaign_id": campaign_id
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Error en llamada a API: {str(e)}",
            "error_type": "api_error",
            "campaign_id": campaign_id
        }

@mcp.tool()
async def get_sent_campaign_impressions(
    campaign_id: int,
    unique: Optional[bool] = None,
    page: Optional[int] = 1,
    per_page: Optional[int] = 100,
    browser_eq: Optional[str] = None,
    browser_cont: Optional[str] = None,
    city_eq: Optional[str] = None,
    city_cont: Optional[str] = None,
    state_eq: Optional[str] = None,
    state_cont: Optional[str] = None,
    country_eq: Optional[str] = None,
    country_cont: Optional[str] = None,
    ip_eq: Optional[str] = None,
    ip_cont: Optional[str] = None,
    sort: Optional[str] = None
) -> dict:
    """
    Obtener las impresiones de una campaña enviada en Mailrelay.

    Args:
        campaign_id: ID de la campaña enviada.
        unique: Si se desea agrupar impresiones únicas por correo enviado.
        page: Número de página.
        per_page: Número de registros por página (máx. 10000).
        browser_eq, browser_cont, city_eq, city_cont, state_eq, state_cont, 
        country_eq, country_cont, ip_eq, ip_cont: filtros opcionales.
        sort: Ordenar por 'browser', 'city', 'state', 'country' o 'ip'.

    Returns:
        dict: Información de las impresiones de la campaña.
    """
    try:
        response = await mailrelay.get_sent_campaign_impressions(
            campaign_id=campaign_id,
            unique=unique,
            page=page,
            per_page=per_page,
            browser_eq=browser_eq,
            browser_cont=browser_cont,
            city_eq=city_eq,
            city_cont=city_cont,
            state_eq=state_eq,
            state_cont=state_cont,
            country_eq=country_eq,
            country_cont=country_cont,
            ip_eq=ip_eq,
            ip_cont=ip_cont,
            sort=sort
        )

        return {
            "success": True,
            "data": response,
            "campaign_id": campaign_id
        }

    except ValueError as ve:
        return {
            "success": False,
            "error": f"Error de validación: {str(ve)}",
            "error_type": "validation_error",
            "campaign_id": campaign_id
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Error en llamada a API: {str(e)}",
            "error_type": "api_error",
            "campaign_id": campaign_id
        }

@mcp.tool()
async def pause_sent_campaign(campaign_id: int) -> dict:
    """
    Pausar una campaña en envío en Mailrelay por ID.

    Args:
        campaign_id: ID de la campaña enviada que se desea pausar.

    Returns:
        dict: Resultado de la operación de pausa.
    """
    try:
        response = await mailrelay.pause_sent_campaign(campaign_id)

        if isinstance(response, dict):
            return {
                "success": True,
                "message": f"Campaña enviada con ID {campaign_id} pausada correctamente.",
                "data": response
            }
        else:
            return {
                "success": True,
                "message": f"Campaña enviada con ID {campaign_id} pausada.",
                "response_type": str(type(response))
            }

    except ValueError as ve:
        return {
            "success": False,
            "error": f"Error de validación: {str(ve)}",
            "error_type": "validation_error",
            "campaign_id": campaign_id
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Error en llamada a API: {str(e)}",
            "error_type": "api_error",
            "campaign_id": campaign_id
        }

@mcp.tool()
async def resume_sent_campaign(campaign_id: int) -> dict:
    """
    Reanudar una campaña pausada en Mailrelay por ID.

    Args:
        campaign_id: ID de la campaña enviada que se desea reanudar.

    Returns:
        dict: Resultado de la operación de reanudación.
    """
    try:
        response = await mailrelay.resume_sent_campaign(campaign_id)

        if isinstance(response, dict):
            return {
                "success": True,
                "message": f"Campaña enviada con ID {campaign_id} reanudada correctamente.",
                "data": response
            }
        else:
            return {
                "success": True,
                "message": f"Campaña enviada con ID {campaign_id} reanudada.",
                "response_type": str(type(response))
            }

    except ValueError as ve:
        return {
            "success": False,
            "error": f"Error de validación: {str(ve)}",
            "error_type": "validation_error",
            "campaign_id": campaign_id
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Error en llamada a API: {str(e)}",
            "error_type": "api_error",
            "campaign_id": campaign_id
        }

@mcp.tool()
async def get_sent_campaign_emails(
    campaign_id: int,
    page: Optional[int] = 1,
    per_page: Optional[int] = 100   ,
    include_impressions: Optional[bool] = False,
    include_clicks: Optional[bool] = False,
    include_unsubscribe_events: Optional[bool] = False,
    q_email_eq: Optional[str] = None,
    q_email_cont: Optional[str] = None,
    q_status_eq: Optional[str] = None,
    q_status_cont: Optional[str] = None,
    q_processed_at_eq: Optional[str] = None,
    q_processed_at_gteq: Optional[str] = None,
    q_processed_at_lteq: Optional[str] = None,
    q_delivered_at_eq: Optional[str] = None,
    q_delivered_at_gteq: Optional[str] = None,
    q_delivered_at_lteq: Optional[str] = None,
    q_bounced_at_eq: Optional[str] = None,
    q_bounced_at_gteq: Optional[str] = None,
    q_bounced_at_lteq: Optional[str] = None,
    q_bounce_category_eq: Optional[str] = None,
    q_bounce_category_cont: Optional[str] = None,
    q_soft_bounced_at_eq: Optional[str] = None,
    q_soft_bounced_at_gteq: Optional[str] = None,
    q_soft_bounced_at_lteq: Optional[str] = None,
    q_s: Optional[str] = None
) -> dict:
    """
    Recibir correos electrónicos enviados de la campaña
    El comportamiento predeterminado es enumerar únicamente los correos electrónicos enviados sin información adicional como clics, impresiones o eventos de cancelación de suscripción.

    Opcionalmente, puede utilizar parámetros como include_clicks o include_impressions para incluirlos, pero tenga en cuenta que puede ralentizar los tiempos de respuesta, así que utilícelos solo si los necesita.

    Si solo necesita obtener clics, impresiones o eventos de cancelación de suscripción, entonces debe utilizar los métodos que solo devuelvan los datos que necesita.

    Args:
        campaign_id: ID de la campaña enviada.
        page: Número de página (default = 1).
        per_page: Número de registros por página (default = 100).
        include_impressions: Incluir impresiones.
        include_clicks: Incluir clics.
        include_unsubscribe_events: Incluir eventos de desuscripción.
        q_*: Parámetros de búsqueda (ej. email_eq, status_cont, fechas, etc.).

    Returns:
        dict: Lista de correos enviados con metadatos.
    """
    try:
        params = {
                "page": page,
                "per_page": per_page,
                "include_impressions": int(include_impressions) if include_impressions is not None else 0,
                "include_clicks": int(include_clicks) if include_clicks is not None else 0,
                "include_unsubscribe_events": int(include_unsubscribe_events) if include_unsubscribe_events is not None else 0,
            }
            
        # Agregar dinámicamente los filtros si se pasan
        if q_email_eq: params["q[email_eq]"] = q_email_eq
        if q_email_cont: params["q[email_cont]"] = q_email_cont
        if q_status_eq: params["q[status_eq]"] = q_status_eq
        if q_status_cont: params["q[status_cont]"] = q_status_cont
        if q_processed_at_eq: params["q[processed_at_eq]"] = q_processed_at_eq
        if q_processed_at_gteq: params["q[processed_at_gteq]"] = q_processed_at_gteq
        if q_processed_at_lteq: params["q[processed_at_lteq]"] = q_processed_at_lteq
        if q_delivered_at_eq: params["q[delivered_at_eq]"] = q_delivered_at_eq
        if q_delivered_at_gteq: params["q[delivered_at_gteq]"] = q_delivered_at_gteq
        if q_delivered_at_lteq: params["q[delivered_at_lteq]"] = q_delivered_at_lteq
        if q_bounced_at_eq: params["q[bounced_at_eq]"] = q_bounced_at_eq
        if q_bounced_at_gteq: params["q[bounced_at_gteq]"] = q_bounced_at_gteq
        if q_bounced_at_lteq: params["q[bounced_at_lteq]"] = q_bounced_at_lteq
        if q_bounce_category_eq: params["q[bounce_category_eq]"] = q_bounce_category_eq
        if q_bounce_category_cont: params["q[bounce_category_cont]"] = q_bounce_category_cont
        if q_soft_bounced_at_eq: params["q[soft_bounced_at_eq]"] = q_soft_bounced_at_eq
        if q_soft_bounced_at_gteq: params["q[soft_bounced_at_gteq]"] = q_soft_bounced_at_gteq
        if q_soft_bounced_at_lteq: params["q[soft_bounced_at_lteq]"] = q_soft_bounced_at_lteq
        if q_s: params["q[s]"] = q_s

        response = await mailrelay.get_sent_campaign_emails(campaign_id, params)

        return {
            "success": True,
            "campaign_id": campaign_id,
            "data": response
        }

    except ValueError as ve:
        return {
            "success": False,
            "error": f"Error de validación: {str(ve)}",
            "error_type": "validation_error",
            "campaign_id": campaign_id
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Error en llamada a API: {str(e)}",
            "error_type": "api_error",
            "campaign_id": campaign_id
        }

@mcp.tool()
async def get_sent_campaign_unsubscribe_events(
    campaign_id: int,
    page: Optional[int] = 1,
    per_page: Optional[int] = 100,
    q_email_eq: Optional[str] = None,
    q_email_cont: Optional[str] = None,
    q_sent_email_id_eq: Optional[int] = None,
    q_sent_email_id_gteq: Optional[int] = None,
    q_sent_email_id_lteq: Optional[int] = None,
    q_source_eq: Optional[str] = None,
    q_source_cont: Optional[str] = None,
    q_s: Optional[str] = None
) -> dict:
    """
    Obtener los eventos de desuscripción de una campaña enviada.

    Args:
        campaign_id: ID de la campaña enviada.
        page: Número de página (default = 1).
        per_page: Número de registros por página (default = 100).
        q_*: Parámetros de búsqueda (email, sent_email_id, source, etc.).
        q_s: Ordenar resultados (ej. "email desc").

    Returns:
        dict: Lista de eventos de desuscripción con metadatos.
    """
    try:
        params = {
            "page": page,
            "per_page": per_page,
        }

        # Filtros opcionales
        if q_email_eq: params["q[email_eq]"] = q_email_eq
        if q_email_cont: params["q[email_cont]"] = q_email_cont
        if q_sent_email_id_eq: params["q[sent_email_id_eq]"] = q_sent_email_id_eq
        if q_sent_email_id_gteq: params["q[sent_email_id_gteq]"] = q_sent_email_id_gteq
        if q_sent_email_id_lteq: params["q[sent_email_id_lteq]"] = q_sent_email_id_lteq
        if q_source_eq: params["q[source_eq]"] = q_source_eq
        if q_source_cont: params["q[source_cont]"] = q_source_cont
        if q_s: params["q[s]"] = q_s

        response = await mailrelay.get_sent_campaign_unsubscribe_events(campaign_id, params)

        return {
            "success": True,
            "campaign_id": campaign_id,
            "data": response
        }

    except ValueError as ve:
        return {
            "success": False,
            "error": f"Error de validación: {str(ve)}",
            "error_type": "validation_error",
            "campaign_id": campaign_id
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Error en llamada a API: {str(e)}",
            "error_type": "api_error",
            "campaign_id": campaign_id
        }


# Herramienta para la api Grupos
@mcp.tool()
async def get_groups(
    page: Optional[int] = 1,
    per_page: Optional[int] = 100,
    # Filtros de ID
    q_id_eq: Optional[int] = None,
    q_id_gteq: Optional[int] = None,
    q_id_lteq: Optional[int] = None,
    # Filtros de nombre
    q_name_eq: Optional[str] = None,
    q_name_cont: Optional[str] = None,
    # Ordenamiento
    q_s: Optional[str] = None
) -> dict:
    """
    Obtener grupos de Mailrelay con filtros avanzados.
    Maneja respuestas tipo lista o diccionario.
    """
    try:
        # Crear filtros
        filters = SubscriberFilters()

        # Filtros de ID
        if q_id_eq is not None:
            filters.filters["q[id_eq]"] = q_id_eq
        if q_id_gteq is not None:
            filters.filters["q[id_gteq]"] = q_id_gteq
        if q_id_lteq is not None:
            filters.filters["q[id_lteq]"] = q_id_lteq

        # Filtros de nombre
        if q_name_eq:
            filters.filters["q[name_eq]"] = q_name_eq
        if q_name_cont:
            filters.filters["q[name_cont]"] = q_name_cont

        # Ordenamiento
        if q_s:
            filters.filters["q[s]"] = q_s

        # Llamar a Mailrelay
        response = await mailrelay.get_groups(
            page=page or 1,
            per_page=per_page or 100,
            filters=filters if filters.filters else None
        )

        # Manejo de respuesta
        if isinstance(response, list):
            return {
                "success": True,
                "data": response,
                "pagination": {
                    "page": page or 1,
                    "per_page": per_page or 100,
                    "total_count": len(response),
                    "total_pages": 1
                },
                "filters_applied": filters.to_params(),
                "raw_response_type": "list"
            }
        elif isinstance(response, dict):
            return {
                "success": True,
                "data": response.get('data', response.get('groups', [])),
                "pagination": {
                    "page": response.get('page', page or 1),
                    "per_page": response.get('per_page', per_page or 100),
                    "total_count": response.get('total_count', len(response.get('data', []))),
                    "total_pages": response.get('total_pages', 1)
                },
                "filters_applied": filters.to_params(),
                "raw_response_keys": list(response.keys())
            }
        else:
            return {
                "success": True,
                "data": response,
                "pagination": {
                    "page": page or 1,
                    "per_page": per_page or 100,
                    "total_count": 1,
                    "total_pages": 1
                },
                "filters_applied": filters.to_params(),
                "raw_response_type": str(type(response))
            }

    except ValueError as ve:
        return {"success": False, "error": f"Error de validación: {str(ve)}", "error_type": "validation_error"}
    except Exception as e:
        return {"success": False, "error": f"Error en llamada a API: {str(e)}", "error_type": "api_error"}

@mcp.tool()
async def create_group(
    name: str,
    description: Optional[str] = None
) -> dict:
    """
    Crear un nuevo grupo en Mailrelay.
    Requiere al menos el campo 'name'.
    """
    try:
        # Validaciones mínimas
        if not name or not name.strip():
            raise ValueError("El campo 'name' es obligatorio para crear un grupo")

        # Llamar a Mailrelay
        response = await mailrelay.create_group(
            name=name.strip(),
            description=description.strip() if description else None
        )

        return {
            "success": True,
            "data": response,
            "input": {
                "name": name,
                "description": description
            }
        }

    except ValueError as ve:
        return {"success": False, "error": f"Error de validación: {str(ve)}", "error_type": "validation_error"}
    except Exception as e:
        return {"success": False, "error": f"Error en llamada a API: {str(e)}", "error_type": "api_error"}

@mcp.tool()
async def get_group_by_id(
    id: int
) -> dict:
    """
    Obtener un grupo de Mailrelay por su ID.
    """
    try:
        if not isinstance(id, int) or id <= 0:
            raise ValueError("El parámetro 'id' debe ser un número entero positivo")

        # Llamar a Mailrelay
        response = await mailrelay.get_group_by_id(id=id)

        return {
            "success": True,
            "data": response,
            "requested_id": id
        }

    except ValueError as ve:
        return {"success": False, "error": f"Error de validación: {str(ve)}", "error_type": "validation_error"}
    except Exception as e:
        return {"success": False, "error": f"Error en llamada a API: {str(e)}", "error_type": "api_error"}

@mcp.tool()
async def delete_group(
    id: int
) -> dict:
    """
    Eliminar un grupo en Mailrelay por su ID.
    """
    try:
        if not isinstance(id, int) or id <= 0:
            raise ValueError("El parámetro 'id' debe ser un número entero positivo")

        # Llamar a Mailrelay
        response = await mailrelay.delete_group(id=id)

        return {
            "success": True,
            "message": f"Grupo con ID {id} eliminado exitosamente.",
            "data": response,
            "deleted_id": id
        }

    except ValueError as ve:
        return {
            "success": False,
            "error": f"Error de validación: {str(ve)}",
            "error_type": "validation_error",
            "group_id": id
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Error en llamada a API: {str(e)}",
            "error_type": "api_error",
            "group_id": id
        }

@mcp.tool()
async def update_group(
    id: int,
    name: Optional[str] = None,
    description: Optional[str] = None
) -> dict:
    """
    Actualizar un grupo en Mailrelay por su ID.
    
    Args:
        id: ID del grupo a actualizar.
        name: Nuevo nombre del grupo (opcional).
        description: Nueva descripción del grupo (opcional).
    """
    try:
        if not isinstance(id, int) or id <= 0:
            raise ValueError("El parámetro 'id' debe ser un número entero positivo")

        if not name and not description:
            raise ValueError("Debe proporcionarse al menos un campo a actualizar: 'name' o 'description'")

        # Llamar a Mailrelay
        response = await mailrelay.update_group(
            id=id,
            name=name,
            description=description
        )

        return {
            "success": True,
            "message": f"Grupo con ID {id} actualizado exitosamente.",
            "data": response,
            "updated_id": id
        }

    except ValueError as ve:
        return {
            "success": False,
            "error": f"Error de validación: {str(ve)}",
            "error_type": "validation_error",
            "group_id": id
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Error en llamada a API: {str(e)}",
            "error_type": "api_error",
            "group_id": id
        }

# Herramienta las carpetas de campañas
@mcp.tool()
async def get_campaign_folders(
    page: Optional[int] = 1,
    per_page: Optional[int] = 100,
    # Filtros de ID
    q_id_eq: Optional[int] = None,
    q_id_gteq: Optional[int] = None,
    q_id_lteq: Optional[int] = None,
    # Filtros de nombre
    q_name_eq: Optional[str] = None,
    q_name_cont: Optional[str] = None,
    # Ordenamiento
    q_s: Optional[str] = None
) -> dict:
    """
    Obtener carpetas de campañas desde Mailrelay con filtros, paginación y ordenamiento.
    Maneja respuestas en formato lista o diccionario.
    """
    try:
        filters = SubscriberFilters()

        # Filtros de ID
        if q_id_eq is not None:
            filters.filters["q[id_eq]"] = q_id_eq
        if q_id_gteq is not None:
            filters.filters["q[id_gteq]"] = q_id_gteq
        if q_id_lteq is not None:
            filters.filters["q[id_lteq]"] = q_id_lteq

        # Filtros de nombre
        if q_name_eq:
            filters.filters["q[name_eq]"] = q_name_eq
        if q_name_cont:
            filters.filters["q[name_cont]"] = q_name_cont

        # Ordenamiento
        if q_s:
            filters.filters["q[s]"] = q_s

        # Llamada a la API
        response = await mailrelay.get_campaign_folders(
            page=page or 1,
            per_page=per_page or 100,
            filters=filters if filters.filters else None
        )

        # Normalizar respuesta
        if isinstance(response, list):
            return {
                "success": True,
                "data": response,
                "pagination": {
                    "page": page,
                    "per_page": per_page,
                    "total_count": len(response),
                    "total_pages": 1
                },
                "filters_applied": filters.to_params(),
                "raw_response_type": "list"
            }
        elif isinstance(response, dict):
            return {
                "success": True,
                "data": response.get('data', response.get('folders', [])),
                "pagination": {
                    "page": response.get('page', page),
                    "per_page": response.get('per_page', per_page),
                    "total_count": response.get('total_count', len(response.get('data', []))),
                    "total_pages": response.get('total_pages', 1)
                },
                "filters_applied": filters.to_params(),
                "raw_response_keys": list(response.keys())
            }
        else:
            return {
                "success": True,
                "data": response,
                "pagination": {
                    "page": page,
                    "per_page": per_page,
                    "total_count": 1,
                    "total_pages": 1
                },
                "filters_applied": filters.to_params(),
                "raw_response_type": str(type(response))
            }

    except ValueError as ve:
        return {"success": False, "error": f"Error de validación: {str(ve)}", "error_type": "validation_error"}
    except Exception as e:
        return {"success": False, "error": f"Error en llamada a API: {str(e)}", "error_type": "api_error"}

@mcp.tool()
async def create_campaign_folder(
    name: str
) -> dict:
    """
    Crear una nueva carpeta de campañas en Mailrelay.
    Requiere el campo obligatorio 'name'.
    """
    try:
        # Validación mínima
        if not name or not name.strip():
            raise ValueError("El campo 'name' es obligatorio para crear una carpeta de campañas")

        # Llamar a Mailrelay
        response = await mailrelay.create_campaign_folder(
            name=name.strip()
        )

        return {
            "success": True,
            "data": response,
            "input": {"name": name}
        }

    except ValueError as ve:
        return {"success": False, "error": f"Error de validación: {str(ve)}", "error_type": "validation_error"}
    except Exception as e:
        return {"success": False, "error": f"Error en llamada a API: {str(e)}", "error_type": "api_error"}

@mcp.tool()
async def get_campaign_folder_by_id(
    id: int
) -> dict:
    """
    Obtener una carpeta de campaña en Mailrelay por su ID.
    """
    try:
        if not id or id <= 0:
            raise ValueError("El parámetro 'id' debe ser un entero positivo")

        # Llamar a Mailrelay
        response = await mailrelay.get_campaign_folder_by_id(id=id)

        return {
            "success": True,
            "data": response,
            "input": {"id": id}
        }

    except ValueError as ve:
        return {"success": False, "error": f"Error de validación: {str(ve)}", "error_type": "validation_error"}
    except Exception as e:
        return {"success": False, "error": f"Error en llamada a API: {str(e)}", "error_type": "api_error"}

@mcp.tool()
async def delete_campaign_folder(
    id: int
) -> dict:
    """
    Eliminar una carpeta de campaña en Mailrelay por su ID.
    """
    try:
        if not id or id <= 0:
            raise ValueError("El parámetro 'id' debe ser un entero positivo")

        # Llamar a Mailrelay
        response = await mailrelay.delete_campaign_folder(id=id)

        return {
            "success": True,
            "data": response,
            "input": {"id": id},
            "message": f"Carpeta de campaña con ID {id} eliminada correctamente"
        }

    except ValueError as ve:
        return {
            "success": False,
            "error": f"Error de validación: {str(ve)}",
            "error_type": "validation_error",
            "input": {"id": id}
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Error en llamada a API: {str(e)}",
            "error_type": "api_error",
            "input": {"id": id}
        }

@mcp.tool()
async def update_campaign_folder(
    id: int,
    name: Optional[str] = None
) -> dict:
    """
    Actualizar una carpeta de campaña en Mailrelay.
    Requiere al menos un campo para modificar (por ahora solo 'name').
    """
    try:
        if not id or id <= 0:
            raise ValueError("El parámetro 'id' debe ser un entero positivo")
        if not name or not name.strip():
            raise ValueError("Debe especificar un nuevo nombre para actualizar la carpeta")

        # Llamar a Mailrelay
        response = await mailrelay.update_campaign_folder(
            id=id,
            name=name.strip()
        )

        return {
            "success": True,
            "data": response,
            "input": {"id": id, "name": name},
            "message": f"Carpeta de campaña con ID {id} actualizada correctamente"
        }

    except ValueError as ve:
        return {
            "success": False,
            "error": f"Error de validación: {str(ve)}",
            "error_type": "validation_error",
            "input": {"id": id, "name": name}
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Error en llamada a API: {str(e)}",
            "error_type": "api_error",
            "input": {"id": id, "name": name}
        }

# Remitentes
@mcp.tool()
async def list_senders(
    page: Optional[int] = None,
    per_page: Optional[int] = None,
    email_contains: Optional[str] = None,
    name_contains: Optional[str] = None,
    confirmed: Optional[bool] = None,
    is_default: Optional[bool] = None
) -> dict:
    """
    Listar remitentes en Mailrelay con soporte de paginación y filtros.

    Args:
        page: Número de página (opcional).
        per_page: Cantidad de registros por página (máx. 1000).
        email_contains: Filtrar remitentes cuyo email contenga este texto.
        name_contains: Filtrar remitentes cuyo nombre contenga este texto.
        confirmed: Filtrar remitentes confirmados (True) o no confirmados (False).
        is_default: Filtrar remitentes predeterminados (True) o no predeterminados (False).

    Returns:
        dict con la lista de remitentes o error.
    """
    try:
        filters = {}
        if email_contains:
            filters["q[email_cont]"] = email_contains
        if name_contains:
            filters["q[name_cont]"] = name_contains
        if confirmed is True:
            filters["q[confirmed_true]"] = True
        elif confirmed is False:
            filters["q[confirmed_not_true]"] = True
        if is_default is True:
            filters["q[default_true]"] = True
        elif is_default is False:
            filters["q[default_not_true]"] = True

        response = await mailrelay.list_senders(
            page=page,
            per_page=per_page,
            filters=filters
        )

        return {
            "success": True,
            "data": response,
            "input": {
                "page": page,
                "per_page": per_page,
                "filters": filters
            }
        }

    except Exception as e:
        return {
            "success": False,
            "error": f"Error en llamada a API: {str(e)}",
            "error_type": "api_error"
        }


if __name__ == "__main__":
    mcp.run()