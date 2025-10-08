import os
import aiohttp
import json
from typing import Dict, List, Any, Optional, Union
from datetime import datetime
from enum import Enum
from dotenv import load_dotenv

load_dotenv()
class SubscriberStatus(Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    DISABLED = "disabled"

class SortField(Enum):
    ID = "id"
    EMAIL = "email"
    SMS_PHONE = "sms_phone"
    WHATSAPP_PHONE = "whatsapp_phone"
    NAME = "name"
    SCORE = "score"
    CREATED_AT = "created_at"
    UPDATED_AT = "updated_at"

class SortDirection(Enum):
    ASC = "asc"
    DESC = "desc"


class SubscriberFilters:
    """Clase para manejar filtros de búsqueda de suscriptores de manera más limpia"""
    
    def __init__(self):
        self.filters = {}
    
    def by_status(self, status: SubscriberStatus) -> 'SubscriberFilters':
        self.filters['q[by_status]'] = status.value
        return self
    
    def banned(self, is_banned: bool) -> 'SubscriberFilters':
        self.filters['q[banned]'] = str(is_banned).lower()
        return self
    
    def bounced(self, has_bounced: bool) -> 'SubscriberFilters':
        self.filters['q[bounced]'] = str(has_bounced).lower()
        return self
    
    def reported_spam(self, has_reported: bool) -> 'SubscriberFilters':
        self.filters['q[reported_spam]'] = str(has_reported).lower()
        return self
    
    def unsubscribed(self, is_unsubscribed: bool) -> 'SubscriberFilters':
        self.filters['q[unsubscribed]'] = str(is_unsubscribed).lower()
        return self
    
    def in_groups(self, group_ids: List[int]) -> 'SubscriberFilters':
        self.filters['q[groups_id_eq_any]'] = group_ids
        return self
    
    # Filtros de ID
    def id_equals(self, id_value: int) -> 'SubscriberFilters':
        self.filters['q[id_eq]'] = id_value
        return self
    
    def id_range(self, min_id: Optional[int] = None, max_id: Optional[int] = None) -> 'SubscriberFilters':
        if min_id is not None:
            self.filters['q[id_gteq]'] = min_id
        if max_id is not None:
            self.filters['q[id_lteq]'] = max_id
        return self
    
    # Filtros de email
    def email_equals(self, email: str) -> 'SubscriberFilters':
        self.filters['q[email_eq]'] = email
        return self
    
    def email_contains(self, email_part: str) -> 'SubscriberFilters':
        self.filters['q[email_cont]'] = email_part
        return self
    
    # Filtros de teléfono SMS
    def sms_phone_equals(self, phone: str) -> 'SubscriberFilters':
        self.filters['q[sms_phone_eq]'] = phone
        return self
    
    def sms_phone_contains(self, phone_part: str) -> 'SubscriberFilters':
        self.filters['q[sms_phone_cont]'] = phone_part
        return self
    
    # Filtros de WhatsApp
    def whatsapp_phone_equals(self, phone: str) -> 'SubscriberFilters':
        self.filters['q[whatsapp_phone_eq]'] = phone
        return self
    
    def whatsapp_phone_contains(self, phone_part: str) -> 'SubscriberFilters':
        self.filters['q[whatsapp_phone_cont]'] = phone_part
        return self
    
    # Filtros de nombre
    def name_equals(self, name: str) -> 'SubscriberFilters':
        self.filters['q[name_eq]'] = name
        return self
    
    def name_contains(self, name_part: str) -> 'SubscriberFilters':
        self.filters['q[name_cont]'] = name_part
        return self
    
    # Filtros de score
    def score_equals(self, score: int) -> 'SubscriberFilters':
        self.filters['q[score_eq]'] = score
        return self
    
    def score_range(self, min_score: Optional[int] = None, max_score: Optional[int] = None) -> 'SubscriberFilters':
        if min_score is not None:
            self.filters['q[score_gteq]'] = min_score
        if max_score is not None:
            self.filters['q[score_lteq]'] = max_score
        return self
    
    # Filtros de fecha de creación
    def created_at_equals(self, date: Union[str, datetime]) -> 'SubscriberFilters':
        date_str = date.isoformat() if isinstance(date, datetime) else date
        self.filters['q[created_at_eq]'] = date_str
        return self
    
    def created_at_range(self, from_date: Optional[Union[str, datetime]] = None, 
                        to_date: Optional[Union[str, datetime]] = None) -> 'SubscriberFilters':
        if from_date:
            date_str = from_date.isoformat() if isinstance(from_date, datetime) else from_date
            self.filters['q[created_at_gteq]'] = date_str
        if to_date:
            date_str = to_date.isoformat() if isinstance(to_date, datetime) else to_date
            self.filters['q[created_at_lteq]'] = date_str
        return self
    
    # Filtros de fecha de actualización
    def updated_at_equals(self, date: Union[str, datetime]) -> 'SubscriberFilters':
        date_str = date.isoformat() if isinstance(date, datetime) else date
        self.filters['q[updated_at_eq]'] = date_str
        return self
    
    def updated_at_range(self, from_date: Optional[Union[str, datetime]] = None, 
                        to_date: Optional[Union[str, datetime]] = None) -> 'SubscriberFilters':
        if from_date:
            date_str = from_date.isoformat() if isinstance(from_date, datetime) else from_date
            self.filters['q[updated_at_gteq]'] = date_str
        if to_date:
            date_str = to_date.isoformat() if isinstance(to_date, datetime) else to_date
            self.filters['q[updated_at_lteq]'] = date_str
        return self
    
    def sort_by(self, field: SortField, direction: SortDirection = SortDirection.ASC) -> 'SubscriberFilters':
        self.filters['q[s]'] = f"{field.value} {direction.value}"
        return self
    
    def to_params(self) -> Dict[str, Any]:
        """Convierte los filtros a parámetros de query string"""
        return self.filters.copy()
class CampaignFilters:
    """Clase para manejar filtros de búsqueda de campañas"""

    def __init__(self):
        self.filters = {}

    # Filtros por ID
    def id_equals(self, value: int) -> 'CampaignFilters':
        self.filters["q[id_eq]"] = value
        return self
    
    def id_range(self, min_id: int = None, max_id: int = None) -> 'CampaignFilters':
        if min_id is not None:
            self.filters["q[id_gteq]"] = min_id
        if max_id is not None:
            self.filters["q[id_lteq]"] = max_id
        return self
    
    # Filtros por subject
    def subject_equals(self, subject: str) -> 'CampaignFilters':
        self.filters["q[subject_eq]"] = subject
        return self

    def subject_contains(self, subject: str) -> 'CampaignFilters':
        self.filters["q[subject_cont]"] = subject
        return self
    
    # Filtros por sender_id
    def sender_equals(self, sender_id: int) -> 'CampaignFilters':
        self.filters["q[sender_id_eq]"] = sender_id
        return self
    
    def sender_range(self, min_id: int = None, max_id: int = None) -> 'CampaignFilters':
        if min_id is not None:
            self.filters["q[sender_id_gteq]"] = min_id
        if max_id is not None:
            self.filters["q[sender_id_lteq]"] = max_id
        return self

    # Filtros por carpeta
    def folder_equals(self, folder_id: int) -> 'CampaignFilters':
        self.filters["q[campaign_folder_id_eq]"] = folder_id
        return self
    
    # Filtros por segmento
    def segment_equals(self, segment_id: int) -> 'CampaignFilters':
        self.filters["q[segment_id_eq]"] = segment_id
        return self

    # Filtros por HTML
    def html_contains(self, html_part: str) -> 'CampaignFilters':
        self.filters["q[html_cont]"] = html_part
        return self
    
    # Filtros por target
    def target_equals(self, target: str) -> 'CampaignFilters':
        self.filters["q[target_eq]"] = target
        return self
    
    # Fechas
    def created_at_range(self, from_date: str = None, to_date: str = None) -> 'CampaignFilters':
        if from_date:
            self.filters["q[created_at_gteq]"] = from_date
        if to_date:
            self.filters["q[created_at_lteq]"] = to_date
        return self
    
    def updated_at_range(self, from_date: str = None, to_date: str = None) -> 'CampaignFilters':
        if from_date:
            self.filters["q[updated_at_gteq]"] = from_date
        if to_date:
            self.filters["q[updated_at_lteq]"] = to_date
        return self
    
    # Ordenamiento
    def sort_by(self, field: str, direction: str = "asc") -> 'CampaignFilters':
        self.filters["q[s]"] = f"{field} {direction}"
        return self

    def to_params(self) -> Dict[str, Any]:
        return self.filters.copy()


class MailrelayClient:
    def __init__(self):
        self.api_key = os.getenv("MAILRELAY_API_KEY")
        self.subdomain = os.getenv("MAILRELAY_SUBDOMAIN")
        if not self.api_key or not self.subdomain:
            raise ValueError("MAILRELAY_API_KEY y MAILRELAY_SUBDOMAIN son requeridos en las variables de entorno")
        
        self.base_url = f"https://{self.subdomain}.ipzmarketing.com/api/v1"
        self.headers = {
            "Content-Type": "application/json",
            "X-AUTH-TOKEN": self.api_key
        }
    
    # async def _make_request(self, endpoint: str, method: str = "GET", data: Dict = None, params: Dict = None) -> Dict:
    #     url = f"{self.base_url}/{endpoint}"
    #     async with aiohttp.ClientSession() as session:
    #         async with session.request(method, url, headers=self.headers, json=data, params=params) as response:
    #             try:
    #                 response.raise_for_status()
    #                 return await response.json()
    #             except aiohttp.ClientError as e:
    #                 raise Exception(f"Error en la solicitud: {str(e)}")
    
    # async def _make_request(self, endpoint: str, method: str = "GET", data: Dict = None, params: Dict = None) -> Dict:
    #     url = f"{self.base_url}/{endpoint}"
    #     try:
    #         async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as session:
    #             async with session.request(
    #                 method,
    #                 url,
    #                 headers=self.headers,
    #                 json=data if method in ["POST", "PUT", "PATCH"] and data else None,
    #                 params=params
    #             ) as response:
                    
    #                 # Si la respuesta es exitosa
    #                 response.raise_for_status()
                    
    #                 try:
    #                     return await response.json()
    #                 except aiohttp.ContentTypeError:
    #                     # No es JSON → devolver como texto
    #                     return {"raw_response": await response.text()}
        
    #     except aiohttp.ClientResponseError as e:
    #         raise Exception(f"Error HTTP {e.status} en {url}: {e.message}")
    #     except aiohttp.ClientError as e:
    #         raise Exception(f"Error de conexión en {url}: {str(e)}")
    #     except Exception as e:
    #         raise Exception(f"Error inesperado en {url}: {str(e)}")
    async def _make_request(self, endpoint: str, method: str = "GET", data: Dict = None, params: Dict = None) -> Dict:
        url = f"{self.base_url}/{endpoint}"
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as session:
                # Preparar los datos según el método
                request_kwargs = {
                    "method": method,
                    "url": url,
                    "headers": self.headers,
                    "params": params
                }
                
                # Si es un método que acepta body y tenemos datos, usar data en lugar de json
                if method in ["POST", "PUT", "PATCH"] and data:
                    # Convertir a JSON string y ajustar headers
                    import json
                    request_kwargs["data"] = json.dumps(data)
                    # Asegurar que el Content-Type esté correcto
                    if "Content-Type" not in self.headers:
                        request_kwargs["headers"] = {**self.headers, "Content-Type": "application/json"}
                
                async with session.request(**request_kwargs) as response:
                    # Si la respuesta es exitosa
                    response.raise_for_status()
                    
                    try:
                        return await response.json()
                    except aiohttp.ContentTypeError:
                        # No es JSON → devolver como texto
                        return {"raw_response": await response.text()}
        
        except aiohttp.ClientResponseError as e:
            raise Exception(f"Error HTTP {e.status} en {url}: {e.message}")
        except aiohttp.ClientError as e:
            raise Exception(f"Error de conexión en {url}: {str(e)}")
        except Exception as e:
            raise Exception(f"Error inesperado en {url}: {str(e)}")


    # Suscriptores
    async def get_subscribers(self, 
                            page: int = 1, 
                            per_page: int = 100, 
                            include_groups: bool = False,
                            filters: Optional[SubscriberFilters] = None) -> Dict:
        """
        Obtener suscriptores con filtros avanzados
        
        Args:
            page: Número de página (empieza en 1)
            per_page: Registros por página (máximo 10000)
            include_groups: Incluir grupos del suscriptor
            filters: Filtros de búsqueda avanzados
        """
        
        # Validaciones
        if per_page > 10000:
            raise ValueError("per_page no puede ser mayor a 10000")
        if page < 1:
            raise ValueError("page debe ser mayor a 0")
        
        params = {
            "page": page,
            "per_page": per_page,
            "include_groups": str(include_groups).lower()
        }
        
        # Agregar filtros si se proporcionan
        if filters:
            filter_params = filters.to_params()
            params.update(filter_params)
        
        return await self._make_request("subscribers", params=params)
    
    async def get_subscriber_by_id(self, subscriber_id: int) -> Dict:
        """Obtener un suscriptor específico por ID"""
        return await self._make_request(f"subscribers/{subscriber_id}")
    
    
    async def create_subscriber(self, subscriber_data: Dict) -> Dict:
        """
        Crear un nuevo suscriptor en Mailrelay

        Args:
            subscriber_data (dict): Datos del suscriptor según la API de Mailrelay.
                Ejemplo mínimo:
                {
                    "status": "active",
                    "email": "user@example.com",
                    "name": "Nombre Usuario",
                    "group_ids": [1, 2]
                }

        Returns:
            dict: Respuesta de la API con datos del suscriptor creado
        """
        if "email" not in subscriber_data or "status" not in subscriber_data:
            raise ValueError("El campo 'email' y 'status' son requeridos")

        return await self._make_request("subscribers", method="POST", data=subscriber_data)
    
    async def remove_subscriber(self, subscriber_id: int, permanent_delete: bool = False) -> Dict:
        """
        Eliminar un suscriptor de Mailrelay (soft delete por defecto).

        Args:
            subscriber_id (int): ID del suscriptor a eliminar.
            permanent_delete (bool): Si es True, elimina completamente los datos (cumpliendo GDPR).
                                     Si es False (por defecto), solo hace soft delete.

        Returns:
            dict: Respuesta de la API indicando el resultado de la operación.
        """
        if not isinstance(subscriber_id, int) or subscriber_id <= 0:
            raise ValueError("subscriber_id debe ser un entero positivo")

        data = {"permanent_delete": permanent_delete}

        return await self._make_request(
            f"subscribers/{subscriber_id}",
            method="DELETE",
            data=data
        )

    async def update_subscriber(self, subscriber_id: int, update_data: Dict) -> Dict:
        """
        Actualizar un suscriptor en Mailrelay.

        Args:
            subscriber_id (int): ID del suscriptor a actualizar.
            update_data (dict): Campos a modificar, por ejemplo:
                {
                    "name": "Nuevo Nombre",
                    "city": "Madrid",
                    "country": "ES",
                    "group_ids": [1, 2]
                }

        Returns:
            dict: Respuesta de la API con los datos actualizados.
        """
        if not subscriber_id:
            raise ValueError("El parámetro 'subscriber_id' es obligatorio")
        if not update_data:
            raise ValueError("Se requiere al menos un campo en 'update_data'")

        endpoint = f"subscribers/{subscriber_id}"
        return await self._make_request(endpoint, method="PATCH", data=update_data)
    
    async def ban_subscriber(self, subscriber_id: int) -> Dict:
        """
        Banear a un suscriptor en Mailrelay.

        Args:
            subscriber_id (int): ID del suscriptor a banear.

        Returns:
            dict: Respuesta de la API confirmando el baneo.
        """
        if not subscriber_id:
            raise ValueError("El parámetro 'subscriber_id' es obligatorio")

        endpoint = f"subscribers/{subscriber_id}/ban"
        return await self._make_request(endpoint, method="PATCH")

    async def resend_confirmation_email(self, subscriber_id: int) -> Dict:
        """
        Reenviar email de confirmación a un suscriptor inactivo.

        Args:
            subscriber_id (int): ID del suscriptor.

        Returns:
            dict: Respuesta de la API.
        """
        if not subscriber_id:
            raise ValueError("El parámetro 'subscriber_id' es obligatorio")

        endpoint = f"subscribers/{subscriber_id}/resend_confirmation_email"
        return await self._make_request(endpoint, method="POST")

    async def restore_subscriber(self, subscriber_id: int) -> Dict:
        """
        Restaurar un suscriptor eliminado.

        Args:
            subscriber_id (int): ID del suscriptor.

        Returns:
            dict: Respuesta de la API.
        """
        if not subscriber_id:
            raise ValueError("El parámetro 'subscriber_id' es obligatorio")

        endpoint = f"subscribers/{subscriber_id}/restore"
        return await self._make_request(endpoint, method="PATCH")

    async def unban_subscriber(self, subscriber_id: int) -> Dict:
        """
        Quitar ban a un suscriptor en Mailrelay.

        Args:
            subscriber_id (int): ID del suscriptor.

        Returns:
            dict: Respuesta de la API.
        """
        if not subscriber_id:
            raise ValueError("El parámetro 'subscriber_id' es obligatorio")

        endpoint = f"subscribers/{subscriber_id}/unban"
        return await self._make_request(endpoint, method="PATCH")

    async def bulk_update_subscribers(self, bulk_action: str, group_id: int,
                                    all_subscribers: bool = False,
                                    subscriber_ids: Optional[List[int]] = None,
                                    callback_url: Optional[str] = None) -> Dict:
        """
        Actualización masiva de suscriptores.

        Args:
            bulk_action (str): Acción a realizar (solo 'remove_from_group' soportado).
            group_id (int): ID del grupo.
            all_subscribers (bool): Si True, aplica a todos los suscriptores.
            subscriber_ids (list[int]): IDs de suscriptores (si no se usa all_subscribers).
            callback_url (str, opcional): URL para callback al finalizar.

        Returns:
            dict: Respuesta de la API con ID de la tarea.
        """
        if bulk_action != "remove_from_group":
            raise ValueError("La única acción soportada es 'remove_from_group'")

        if not all_subscribers and not subscriber_ids:
            raise ValueError("Debe especificar subscriber_ids o all_subscribers=True")

        data = {
            "bulk_action": bulk_action,
            "group_id": group_id,
            "all_subscribers": all_subscribers
        }
        if subscriber_ids:
            data["subscriber_ids"] = subscriber_ids
        if callback_url:
            data["callback_url"] = callback_url

        return await self._make_request("subscribers/bulk_update", method="PATCH", data=data)

    async def get_deleted_subscribers(
        self,
        page: int = 1,
        per_page: int = 100,
        filters: Optional[SubscriberFilters] = None
    ) -> Dict:
        """
        Obtener suscriptores eliminados con filtros avanzados
        
        Args:
            page: Número de página (inicia en 1)
            per_page: Registros por página (máximo 10000)
            filters: Filtros opcionales (ID, email, teléfono, WhatsApp, fechas, etc.)
        
        Returns:
            Diccionario con suscriptores eliminados y metadata de paginación
        """
        if per_page > 10000:
            raise ValueError("per_page no puede ser mayor a 10000")
        if page < 1:
            raise ValueError("page debe ser mayor a 0")
        
        params = {
            "page": page,
            "per_page": per_page
        }

        if filters:
            params.update(filters.to_params())
        
        return await self._make_request("subscribers/deleted", params=params)
    
    # Campañas
    async def get_campaigns(self, page: int = 1, per_page: int = 100, filters: Optional[CampaignFilters] = None
    ) -> Dict:
        """Obtener campañas con filtros y paginación"""
        if per_page > 100:
            raise ValueError("per_page no puede ser mayor a 100")
        if page < 1:
            raise ValueError("page debe ser mayor a 0")

        params = {
            "page": page,
            "per_page": per_page
        }
        if filters:
            params.update(filters.to_params())

        return await self._make_request("campaigns", params=params)
    
    async def get_campaign_by_id(self, campaign_id: int) -> Dict:
        """
        Obtener una campaña específica por ID.
        
        Args:
            campaign_id: ID de la campaña a consultar.
        
        Returns:
            Dict con la información de la campaña.
        """
        if not isinstance(campaign_id, int) or campaign_id <= 0:
            raise ValueError("El campaign_id debe ser un número entero positivo")
        
        return await self._make_request(f"campaigns/{campaign_id}", method="GET")

    async def add_campaign(
        self,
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
    ) -> Dict:
        """
        Crear una nueva campaña en Mailrelay.

        Args:
            sender_id: ID del remitente (obligatorio).
            subject: Asunto de la campaña (obligatorio).
            html: Contenido HTML de la campaña (obligatorio).
            target: Destino de la campaña ('groups' o 'segment').
            preview_text: Texto de vista previa.
            segment_id: ID del segmento (obligatorio si target=segment).
            group_ids: IDs de grupos (obligatorio si target=groups).
            campaign_folder_id: Carpeta de campañas.
            url_token: Agregar legacy tokens a las URLs.
            analytics_utm_campaign: Etiqueta de campaña para Google Analytics.
            use_premailer: Aplicar fixes comunes para clientes de email.
            reply_to: Dirección de correo de respuesta.

        Returns:
            Respuesta de la API con la campaña creada.
        """
        
        data = {
            "sender_id": sender_id,
            "subject": subject,
            "html": html,
            "target": target,
        }

        if preview_text is not None:
            data["preview_text"] = preview_text
        if segment_id is not None:
            data["segment_id"] = segment_id
        if group_ids is not None:
            data["group_ids"] = group_ids
        if campaign_folder_id is not None:
            data["campaign_folder_id"] = campaign_folder_id
        if url_token is not None:
            data["url_token"] = url_token
        if analytics_utm_campaign is not None:
            data["analytics_utm_campaign"] = analytics_utm_campaign
        if use_premailer is not None:
            data["use_premailer"] = use_premailer
        if reply_to is not None:
            data["reply_to"] = reply_to

        return await self._make_request("campaigns", method="POST", data=data)

    
    async def remove_campaign(self, campaign_id: int) -> Dict:
            """
            Eliminar una campaña por ID.

            Args:
                campaign_id: ID de la campaña a eliminar.

            Returns:
                Dict con la respuesta de la API.
            """
            if not isinstance(campaign_id, int) or campaign_id <= 0:
                raise ValueError("El campaign_id debe ser un número entero positivo")

            return await self._make_request(f"campaigns/{campaign_id}", method="DELETE")
    
    async def update_campaign(self, campaign_id: int, payload: Dict) -> Dict:
        """
        Actualizar una campaña existente.

        Args:
            campaign_id: ID de la campaña a actualizar.
            payload: Diccionario con los campos a modificar.

        Returns:
            Dict con la respuesta de la API.
        """
        if not isinstance(campaign_id, int) or campaign_id <= 0:
            raise ValueError("El campaign_id debe ser un número entero positivo")

        if not isinstance(payload, dict) or not payload:
            raise ValueError("El payload debe ser un diccionario no vacío")

        return await self._make_request(f"campaigns/{campaign_id}", method="PATCH", data=payload)

    async def send_campaign(
        self,
        campaign_id: int,
        target: str,
        group_ids: Optional[List[int]] = None,
        segment_id: Optional[int] = None,
        scheduled_at: Optional[str] = None,
        callback_url: Optional[str] = None
    ) -> Dict:
        """
        Enviar una campaña en Mailrelay a grupos o segmento.

        Args:
            campaign_id (int): ID de la campaña a enviar.
            target (str): 'groups' o 'segment'.
            group_ids (list[int], opcional): IDs de grupos (requerido si target='groups').
            segment_id (int, opcional): ID del segmento (requerido si target='segment').
            scheduled_at (str, opcional): Fecha/hora programada en UTC (YYYY-MM-DD HH:MM:SS).
            callback_url (str, opcional): URL a notificar tras el envío.

        Returns:
            dict: Datos de la campaña enviada.
        """
        if not campaign_id:
            raise ValueError("El parámetro 'campaign_id' es obligatorio")
        if target not in ["groups", "segment"]:
            raise ValueError("El parámetro 'target' debe ser 'groups' o 'segment'")

        payload = {"target": target}

        if target == "groups":
            if not group_ids:
                raise ValueError("Debe especificar 'group_ids' si target='groups'")
            payload["group_ids"] = group_ids

        if target == "segment":
            if not segment_id:
                raise ValueError("Debe especificar 'segment_id' si target='segment'")
            payload["segment_id"] = segment_id

        if scheduled_at:
            payload["scheduled_at"] = scheduled_at
        if callback_url:
            payload["callback_url"] = callback_url

        endpoint = f"campaigns/{campaign_id}/send_all"
        return await self._make_request(endpoint, method="POST", data=payload)

    async def send_test_campaign(
        self,
        campaign_id: int,
        test_emails: str
    ) -> Dict:
        """
        Enviar una campaña de prueba a correos específicos.

        Args:
            campaign_id (int): ID de la campaña.
            test_emails (str): Lista de correos separados por comas. 
                               Ejemplo: "john@example.org,lisa@example.org".

        Returns:
            dict: Respuesta de la API con el resultado del envío de prueba.
        """
        if not campaign_id:
            raise ValueError("El parámetro 'campaign_id' es obligatorio")
        if not test_emails or not test_emails.strip():
            raise ValueError("El campo 'test_emails' es obligatorio")

        payload = {"test_emails": test_emails.strip()}
        endpoint = f"campaigns/{campaign_id}/send_test"

        return await self._make_request(endpoint, method="POST", data=payload)


    # Campañas enviadas
    async def get_sent_campaigns(
        self,
        page: int = 1,
        per_page: int = 100,
        filters: Optional[SubscriberFilters] = None
    ) -> Dict:
        """
        Obtener campañas enviadas con filtros avanzados

        Args:
            page: Número de página (inicia en 1)
            per_page: Registros por página (máximo 100)
            filters: Filtros opcionales (ID, subject, sender_id, status, fechas, etc.)

        Returns:
            Diccionario con campañas enviadas y metadata de paginación
        """
        if per_page > 100:
            raise ValueError("per_page no puede ser mayor a 100")
        if page < 1:
            raise ValueError("page debe ser mayor a 0")

        params = {
            "page": page,
            "per_page": per_page
        }

        if filters:
            params.update(filters.to_params())

        return await self._make_request("sent_campaigns", params=params)
    

    async def get_sent_campaign_by_id(self, campaign_id: int) -> Dict:
        """
        Obtener una campaña enviada específica por su ID.

        Args:
            campaign_id: ID de la campaña enviada.

        Returns:
            Diccionario con los detalles de la campaña enviada.
        """
        if not isinstance(campaign_id, int) or campaign_id <= 0:
            raise ValueError("El ID de la campaña debe ser un entero positivo")

        endpoint = f"sent_campaigns/{campaign_id}"
        return await self._make_request(endpoint, method="GET")
    
    async def cancel_sent_campaign(self, campaign_id: int) -> Dict:
        
        """
        Cancelar una campaña enviada en Mailrelay.

        Args:
            campaign_id: ID de la campaña a cancelar.

        Returns:
            Dict con el resultado de la operación.
        """
        if not isinstance(campaign_id, int) or campaign_id <= 0:
            raise ValueError("El campaign_id debe ser un número entero positivo")
        
        endpoint = f"sent_campaigns/{campaign_id}/cancel"
        return await self._make_request(endpoint, method="PATCH")
    

    async def get_sent_campaign_clicks(
        self,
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
    ) -> Dict:
        """
        Obtener los clics de una campaña enviada en Mailrelay.

        Args:
            campaign_id: ID de la campaña enviada.
            unique: Agrupar clics únicos.
            page: Número de página.
            per_page: Registros por página.
            Filtros opcionales: browser, city, state, country, ip.
            sort: Ordenar por 'browser', 'city', 'state', 'country' o 'ip'.

        Returns:
            Dict con la información de los clics.
        """
        if not isinstance(campaign_id, int) or campaign_id <= 0:
            raise ValueError("El campaign_id debe ser un número entero positivo")

        params = {
            "unique": unique,
            "page": page,
            "per_page": per_page,
            "q[browser_eq]": browser_eq,
            "q[browser_cont]": browser_cont,
            "q[city_eq]": city_eq,
            "q[city_cont]": city_cont,
            "q[state_eq]": state_eq,
            "q[state_cont]": state_cont,
            "q[country_eq]": country_eq,
            "q[country_cont]": country_cont,
            "q[ip_eq]": ip_eq,
            "q[ip_cont]": ip_cont,
            "q[s]": sort,
        }

        # Limpiar parámetros vacíos
        params = {k: v for k, v in params.items() if v is not None}

        endpoint = f"sent_campaigns/{campaign_id}/clicks"
        return await self._make_request(endpoint, method="GET", params=params)

    async def get_sent_campaign_impressions(
    self,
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
) -> Dict:
        """
        Obtener las impresiones de una campaña enviada en Mailrelay.

        Args:
            campaign_id: ID de la campaña enviada.
            unique: Agrupar impresiones únicas.
            page: Número de página.
            per_page: Registros por página.
            Filtros opcionales: browser, city, state, country, ip.
            sort: Ordenar por 'browser', 'city', 'state', 'country' o 'ip'.

        Returns:
            Dict con la información de las impresiones.
        """
        if not isinstance(campaign_id, int) or campaign_id <= 0:
            raise ValueError("El campaign_id debe ser un número entero positivo")

        params = {
            "unique": unique,
            "page": page,
            "per_page": per_page,
            "q[browser_eq]": browser_eq,
            "q[browser_cont]": browser_cont,
            "q[city_eq]": city_eq,
            "q[city_cont]": city_cont,
            "q[state_eq]": state_eq,
            "q[state_cont]": state_cont,
            "q[country_eq]": country_eq,
            "q[country_cont]": country_cont,
            "q[ip_eq]": ip_eq,
            "q[ip_cont]": ip_cont,
            "q[s]": sort,
        }

        # Limpiar parámetros vacíos
        params = {k: v for k, v in params.items() if v is not None}

        endpoint = f"sent_campaigns/{campaign_id}/impressions"
        return await self._make_request(endpoint, method="GET", params=params)

    async def pause_sent_campaign(self, campaign_id: int) -> Dict:
        """
        Pausar una campaña que se está enviando.

        Args:
            campaign_id: ID de la campaña enviada a pausar.

        Returns:
            Dict con la respuesta de la API.
        """
        if not isinstance(campaign_id, int) or campaign_id <= 0:
            raise ValueError("El campaign_id debe ser un número entero positivo")

        return await self._make_request(
            f"sent_campaigns/{campaign_id}/pause",
            method="PATCH"
        )
    
    async def resume_sent_campaign(self, campaign_id: int) -> Dict:
        """
        Reanudar una campaña pausada.

        Args:
            campaign_id: ID de la campaña enviada a reanudar.

        Returns:
            Dict con la respuesta de la API.
        """
        if not isinstance(campaign_id, int) or campaign_id <= 0:
            raise ValueError("El campaign_id debe ser un número entero positivo")

        return await self._make_request(
            f"sent_campaigns/{campaign_id}/resume",
            method="PATCH"
        )
    
    async def get_sent_campaign_emails(self, campaign_id: int, params: Dict) -> Dict:
        """
        Obtener los correos enviados de una campaña.

        Args:
            campaign_id: ID de la campaña enviada.
            params: Parámetros de consulta (paginación, filtros, inclusiones).

        Returns:
            Dict con la lista de correos enviados y metadatos.
        """
        if not isinstance(campaign_id, int) or campaign_id <= 0:
            raise ValueError("El campaign_id debe ser un número entero positivo")

        if not isinstance(params, dict):
            raise ValueError("Los parámetros deben estar en un diccionario")

        return await self._make_request(
            f"sent_campaigns/{campaign_id}/sent_emails",
            method="GET",
            params=params
        )
    
    async def get_sent_campaign_unsubscribe_events(self, campaign_id: int, params: Dict) -> Dict:
        """
        Obtener los eventos de desuscripción de una campaña enviada.

        Args:
            campaign_id: ID de la campaña enviada.
            params: Parámetros de consulta (paginación, filtros, orden).

        Returns:
            Dict con los eventos de desuscripción.
        """
        if not isinstance(campaign_id, int) or campaign_id <= 0:
            raise ValueError("El campaign_id debe ser un número entero positivo")

        if not isinstance(params, dict):
            raise ValueError("Los parámetros deben estar en un diccionario")

        return await self._make_request(
            f"sent_campaigns/{campaign_id}/unsubscribe_events",
            method="GET",
            params=params
        )

    # Grupos
    async def get_groups(
        self,
        page: int = 1,
        per_page: int = 100,
        filters: Optional[SubscriberFilters] = None
    ) -> Dict:
        """
        Obtener grupos con filtros avanzados

        Args:
            page: Número de página (inicia en 1)
            per_page: Registros por página (máximo 1000)
            filters: Filtros opcionales (ID, nombre, etc.)

        Returns:
            Diccionario con grupos y metadata de paginación
        """
        if per_page > 1000:
            raise ValueError("per_page no puede ser mayor a 1000")
        if page < 1:
            raise ValueError("page debe ser mayor a 0")

        params = {
            "page": page,
            "per_page": per_page
        }

        if filters:
            params.update(filters.to_params())

        return await self._make_request("groups", params=params)
    
    async def create_group(
        self,
        name: str,
        description: Optional[str] = None
    ) -> Dict:
        """
        Crear un nuevo grupo en Mailrelay

        Args:
            name: Nombre del grupo (obligatorio)
            description: Descripción opcional del grupo

        Returns:
            Diccionario con los datos del grupo creado
        """
        if not name or not name.strip():
            raise ValueError("El campo 'name' es obligatorio")

        payload = {
            "name": name.strip()
        }

        if description:
            payload["description"] = description.strip()

        return await self._make_request("groups", method="POST", json=payload)

    async def get_group_by_id(self, id: int) -> Dict:
        """
        Obtener un grupo por su ID en Mailrelay

        Args:
            id: ID del grupo (obligatorio)

        Returns:
            Diccionario con la información del grupo
        """
        if not isinstance(id, int) or id <= 0:
            raise ValueError("El parámetro 'id' debe ser un número entero positivo")

        return await self._make_request(f"groups/{id}", method="GET")
    
    async def delete_group(self, id: int) -> Dict:
        """
        Eliminar un grupo por su ID en Mailrelay.

        Args:
            id: ID del grupo a eliminar.

        Returns:
            Diccionario con la confirmación de la eliminación.
        """
        if not isinstance(id, int) or id <= 0:
            raise ValueError("El parámetro 'id' debe ser un número entero positivo")

        return await self._make_request(f"groups/{id}", method="DELETE")
    
    async def update_group(
        self,
        id: int,
        name: Optional[str] = None,
        description: Optional[str] = None
    ) -> Dict:
        """
        Actualizar un grupo por su ID en Mailrelay.

        Args:
            id: ID del grupo a actualizar.
            name: Nuevo nombre del grupo (opcional).
            description: Nueva descripción del grupo (opcional).

        Returns:
            Diccionario con los datos actualizados del grupo.
        """
        if not isinstance(id, int) or id <= 0:
            raise ValueError("El parámetro 'id' debe ser un número entero positivo")

        body = {}
        if name:
            body["name"] = name
        if description:
            body["description"] = description

        if not body:
            raise ValueError("Debe proporcionarse al menos un campo a actualizar: 'name' o 'description'")

        return await self._make_request(f"groups/{id}", method="PATCH", json=body)

    # Carpetas de campañas
    async def get_campaign_folders(
        self,
        page: int = 1,
        per_page: int = 100,
        filters: Optional[SubscriberFilters] = None
    ) -> Dict:
        """
        Obtener carpetas de campañas con filtros avanzados y paginación.

        Args:
            page: Número de página (empieza en 1)
            per_page: Registros por página (máximo 1000)
            filters: Filtros opcionales como ID o nombre

        Returns:
            Diccionario con carpetas de campañas y metadatos de paginación
        """
        if per_page > 1000:
            raise ValueError("per_page no puede ser mayor a 1000")
        if page < 1:
            raise ValueError("page debe ser mayor a 0")

        params = {
            "page": page,
            "per_page": per_page
        }

        if filters:
            params.update(filters.to_params())

        return await self._make_request("campaign_folders", params=params)
    
    async def create_campaign_folder(
        self,
        name: str
    ) -> Dict:
        """
        Crear una nueva carpeta de campañas en Mailrelay.

        Args:
            name: Nombre de la carpeta (obligatorio)

        Returns:
            Diccionario con los datos de la carpeta creada
        """
        if not name or not name.strip():
            raise ValueError("El campo 'name' es obligatorio")

        payload = {"name": name.strip()}

        return await self._make_request("campaign_folders", method="POST", data=payload)

    async def get_campaign_folder_by_id(
        self,
        id: int
    ) -> Dict:
        """
        Obtener una carpeta de campaña por ID.

        Args:
            id: ID de la carpeta de campaña (entero positivo)

        Returns:
            Diccionario con los datos de la carpeta
        """
        if not id or id <= 0:
            raise ValueError("El parámetro 'id' debe ser un entero positivo")

        endpoint = f"campaign_folders/{id}"
        return await self._make_request(endpoint, method="GET")
    
    async def delete_campaign_folder(
        self,
        id: int
    ) -> Dict:
        """
        Eliminar una carpeta de campaña por ID.

        Args:
            id: ID de la carpeta de campaña a eliminar

        Returns:
            Diccionario con la confirmación de eliminación
        """
        if not id or id <= 0:
            raise ValueError("El parámetro 'id' debe ser un entero positivo")

        endpoint = f"campaign_folders/{id}"
        return await self._make_request(endpoint, method="DELETE")

    async def update_campaign_folder(
        self,
        id: int,
        name: str
    ) -> Dict:
        """
        Actualizar una carpeta de campaña en Mailrelay.

        Args:
            id: ID de la carpeta de campaña
            name: Nuevo nombre de la carpeta

        Returns:
            Diccionario con los datos actualizados de la carpeta
        """
        if not id or id <= 0:
            raise ValueError("El parámetro 'id' debe ser un entero positivo")
        if not name or not name.strip():
            raise ValueError("El campo 'name' es obligatorio para actualizar la carpeta")

        payload = {"name": name.strip()}
        endpoint = f"campaign_folders/{id}"

        return await self._make_request(endpoint, method="PATCH", data=payload)


    # Remitentes
    async def list_senders(
        self,
        page: Optional[int] = None,
        per_page: Optional[int] = None,
        filters: Optional[Dict] = None
    ) -> Dict:
        """
        Listar remitentes en Mailrelay con soporte de paginación y filtros.

        Args:
            page (int, opcional): Número de página a obtener.
            per_page (int, opcional): Cantidad de registros por página (máx. 1000).
            filters (dict, opcional): Diccionario con filtros, por ejemplo:
                {
                    "q[email_cont]": "example.com",
                    "q[confirmed_true]": True
                }

        Returns:
            dict: Lista de remitentes obtenidos desde la API.
        """
        params = {}
        if page: params["page"] = page
        if per_page: params["per_page"] = per_page
        if filters: params.update(filters)

        return await self._make_request("senders", method="GET", params=params)

