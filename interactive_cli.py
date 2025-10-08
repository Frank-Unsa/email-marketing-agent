#!/usr/bin/env python3
import asyncio
import sys
from pathlib import Path
from dotenv import load_dotenv

from client.mcp_client import MCPClient
from client.model_client import OpenAIClient
from agent.interactive_agent import InteractiveAgent
from utils.logger import setup_logger

load_dotenv()
logger = setup_logger("interactive_cli")

class InteractiveCLI:
    """Interfaz de línea de comandos interactiva"""
    
    def __init__(self):
        self.mcp_client = None
        self.model_client = None
        self.agent = None
    
    async def initialize(self):
        """Inicializar todos los componentes"""
        print("\n" + "="*60)
        print("  EMAIL MARKETING ASSISTANT (Powered by GPT-4)")
        print("="*60 + "\n")
        
        try:
            # Conectar a MCPs
            print("Conectando a servidores MCP...")
            self.mcp_client = MCPClient()
            
            mysql_server = str(Path(__file__).parent / "mcp_mysql" / "mcp_server.py")
            mailrelay_server = str(Path(__file__).parent / "mcp_mailrelay" / "server.py")
            
            await self.mcp_client.connect(mysql_server, mailrelay_server)
            
            # Inicializar modelo
            print("Inicializando modelo GPT-4...")
            self.model_client = OpenAIClient(model_name="gpt-4o-mini")
            
            # Inicializar agente
            print("Inicializando agente interactivo...\n")
            self.agent = InteractiveAgent(self.mcp_client, self.model_client)
            await self.agent.initialize()
            
            print("="*60)
            print("  SISTEMA LISTO")
            print("="*60)
            print("\nComandos disponibles:")
            print("  - Escribe tu consulta en lenguaje natural")
            print("  - 'clear' - Limpiar historial de conversación")
            print("  - 'quit' o 'exit' - Salir")
            print("\nEjemplos:")
            print("  'Crea una estrategia para Masterclass con las campañas 10, 11, 12'")
            print("  '¿Cómo va la estrategia 3?'")
            print("  'Muéstrame las métricas de hoy'")
            print("\n" + "="*60 + "\n")
            
        except Exception as e:
            logger.error(f"Error durante inicialización: {str(e)}")
            raise
    
    async def run(self):
        """Ejecutar loop principal"""
        try:
            await self.initialize()
            
            while True:
                try:
                    query = input("Tu consulta: ").strip()
                    
                    if not query:
                        continue
                    
                    if query.lower() in ['quit', 'exit', 'salir']:
                        print("\nCerrando sistema...")
                        break
                    
                    if query.lower() == 'clear':
                        self.agent.clear_history()
                        print("Historial limpiado.\n")
                        continue
                    
                    print("\nProcesando...\n")
                    response = await self.agent.process_query(query)
                    
                    print(f"Asistente:\n{response}\n")
                    print("-" * 60 + "\n")
                    
                except KeyboardInterrupt:
                    print("\n\nInterrupción detectada...")
                    break
                except Exception as e:
                    logger.error(f"Error procesando consulta: {str(e)}")
                    print(f"\nError: {str(e)}\n")
        
        finally:
            await self.cleanup()
    
    async def cleanup(self):
        """Cerrar conexiones"""
        if self.mcp_client:
            await self.mcp_client.cleanup()
        print("Sistema cerrado correctamente.\n")

async def main():
    cli = InteractiveCLI()
    await cli.run()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nSaliendo...")
    except Exception as e:
        logger.error(f"Error fatal: {str(e)}")
        sys.exit(1)