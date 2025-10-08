import asyncio
import json
from pathlib import Path
from typing import Dict, List, Any
from client.mcp_client import MCPClient
from client.model_client import OpenAIClient
from utils.logger import setup_logger

logger = setup_logger("interactive_agent")

class InteractiveAgent:
    """Agente interactivo con LLM para consultas y gestión del sistema"""
    
    def __init__(self, mcp_client: MCPClient, model_client: OpenAIClient):
        self.mcp = mcp_client
        self.model = model_client
        self.system_prompt = ""
        self.available_tools = []
        self.conversation_history = []
    
    async def initialize(self):
        """Inicializar agente: cargar prompt, tools, recursos"""
        logger.info("Inicializando Interactive Agent...")
        
        try:
            # 1. Cargar prompt del sistema
            prompt_path = Path(__file__).parent.parent / "prompts" / "email-marketing-system-prompt.md"
            with open(prompt_path, "r", encoding="utf-8") as f:
                self.system_prompt = f.read()
            
            # 2. Obtener tools de MySQL
            mysql_tools = await self.mcp.mysql_session.list_tools()
            for tool in mysql_tools.tools:
                self.available_tools.append({
                    "type": "function",
                    "function": {
                        "name": f"mysql_{tool.name}",
                        "description": f"[MySQL DB] {tool.description or tool.name}",
                        "parameters": tool.inputSchema
                    }
                })
            
            # 3. Obtener tools de Mailrelay
            mailrelay_tools = await self.mcp.mailrelay_session.list_tools()
            for tool in mailrelay_tools.tools:
                self.available_tools.append({
                    "type": "function",
                    "function": {
                        "name": f"mailrelay_{tool.name}",
                        "description": f"[Mailrelay API] {tool.description or tool.name}",
                        "parameters": tool.inputSchema
                    }
                })
            
            logger.info(f"Agent initialized with {len(self.available_tools)} tools")
            
        except Exception as e:
            logger.error(f"Error inicializando agente: {str(e)}")
            raise
    
    async def process_query(self, query: str, stream: bool = False) -> str:
        """Procesar consulta del usuario"""
        try:
            # Agregar consulta al historial
            self.conversation_history.append({
                "role": "user",
                "content": query
            })
            
            # Construir mensajes
            messages = [
                {"role": "system", "content": self.system_prompt},
                *self.conversation_history
            ]
            
            # Primera llamada al LLM
            response = self.model.chat_completion(
                messages=messages,
                tools=self.available_tools
            )
            
            message = response.choices[0].message
            
            # Si no hay tool calls, devolver respuesta directa
            if not message.tool_calls:
                assistant_message = message.content
                self.conversation_history.append({
                    "role": "assistant",
                    "content": assistant_message
                })
                return assistant_message
            
            # Procesar tool calls
            tool_messages = []
            assistant_tool_calls = []
            
            for tool_call in message.tool_calls:
                tool_name = tool_call.function.name
                arguments = json.loads(tool_call.function.arguments)
                
                logger.info(f"Ejecutando tool: {tool_name}")
                logger.debug(f"Argumentos: {arguments}")
                
                # Ejecutar tool según prefijo
                try:
                    if tool_name.startswith("mysql_"):
                        real_tool_name = tool_name.replace("mysql_", "")
                        result = await self.mcp.mysql_session.call_tool(
                            real_tool_name,
                            arguments
                        )
                    elif tool_name.startswith("mailrelay_"):
                        real_tool_name = tool_name.replace("mailrelay_", "")
                        result = await self.mcp.mailrelay_session.call_tool(
                            real_tool_name,
                            arguments
                        )
                    else:
                        raise ValueError(f"Tool desconocida: {tool_name}")
                    
                    # Extraer contenido del resultado
                    result_content = self._extract_result_content(result)
                    
                    assistant_tool_calls.append(tool_call.model_dump())
                    tool_messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": result_content
                    })
                    
                except Exception as e:
                    logger.error(f"Error ejecutando {tool_name}: {str(e)}")
                    tool_messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": f"Error: {str(e)}"
                    })
            
            # Agregar tool calls al historial
            self.conversation_history.append({
                "role": "assistant",
                "tool_calls": assistant_tool_calls
            })
            self.conversation_history.extend(tool_messages)
            
            # Segunda llamada al LLM con resultados
            final_messages = [
                {"role": "system", "content": self.system_prompt},
                *self.conversation_history
            ]
            
            final_response = self.model.chat_completion(messages=final_messages)
            final_content = final_response.choices[0].message.content
            
            # Agregar respuesta final al historial
            self.conversation_history.append({
                "role": "assistant",
                "content": final_content
            })
            
            return final_content
            
        except Exception as e:
            logger.error(f"Error procesando consulta: {str(e)}")
            return f"Error: {str(e)}"
    
    def _extract_result_content(self, result) -> str:
        """Extraer contenido legible del resultado de una tool"""
        try:
            if hasattr(result, 'content') and result.content:
                content = result.content[0]
                if hasattr(content, 'text'):
                    return content.text
            return str(result)
        except Exception as e:
            logger.error(f"Error extrayendo contenido: {str(e)}")
            return str(result)
    
    def clear_history(self):
        """Limpiar historial de conversación"""
        self.conversation_history = []
        logger.info("Historial de conversación limpiado")