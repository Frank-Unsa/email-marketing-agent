import asyncio
import signal
import sys
from pathlib import Path
from dotenv import load_dotenv

from client.mcp_client import MCPClient
from agent.campaign_agent import CampaignAgent
from agent.strategy_manager import StrategyManager
from agent.scheduler import Scheduler
from utils.logger import setup_logger

# Cargar variables de entorno
load_dotenv()

# Configurar logger principal
logger = setup_logger("main", log_file="logs/agent.log")

class EmailAgenticApp:
    """Aplicación principal del sistema orquestador"""
    
    def __init__(self):
        self.mcp_client = None
        self.campaign_agent = None
        self.strategy_manager = None
        self.scheduler = None
        self.is_running = False
    
    async def initialize(self):
        """Inicializar todos los componentes del sistema"""
        logger.info("=" * 60)
        logger.info("INICIANDO SISTEMA DE EMAIL MARKETING AGENTIC")
        logger.info("=" * 60)
        
        try:
            # 1. Conectar a servidores MCP
            logger.info("Conectando a servidores MCP...")
            self.mcp_client = MCPClient()
            
            # Rutas a los servidores MCP
            mysql_server = str(Path(__file__).parent / "mcp_mysql" / "mcp_server.py")
            mailrelay_server = str(Path(__file__).parent / "mcp_mailrelay" / "server.py")
            
            await self.mcp_client.connect(mysql_server, mailrelay_server)
            logger.info("Servidores MCP conectados")
            
            # 2. Inicializar Strategy Manager
            logger.info("Inicializando Strategy Manager...")
            self.strategy_manager = StrategyManager(self.mcp_client)
            logger.info("Strategy Manager inicializado")
            
            # 3. Inicializar Campaign Agent
            logger.info("Inicializando Campaign Agent...")
            self.campaign_agent = CampaignAgent(self.mcp_client)
            await self.campaign_agent.initialize()
            logger.info("Campaign Agent inicializado")
            
            # 4. Inicializar Scheduler
            logger.info("Inicializando Scheduler...")
            self.scheduler = Scheduler(
                self.mcp_client,
                self.strategy_manager,
                self.campaign_agent
            )
            logger.info("Scheduler inicializado")
            
            logger.info("=" * 60)
            logger.info("SISTEMA COMPLETAMENTE INICIALIZADO")
            logger.info("=" * 60)
            
        except Exception as e:
            logger.error(f"Error durante la inicialización: {str(e)}")
            raise
    
    async def start(self):
        """Iniciar el sistema"""
        try:
            await self.initialize()
            
            # Iniciar el scheduler
            await self.scheduler.start()
            
            self.is_running = True
            logger.info("Sistema en ejecución")
            logger.info("Presiona Ctrl+C para detener...")
            
            # Mantener el sistema corriendo
            while self.is_running:
                await asyncio.sleep(1)
        
        except KeyboardInterrupt:
            logger.info("\nInterrupción detectada, deteniendo sistema...")
            await self.stop()
        except Exception as e:
            logger.error(f"Error crítico: {str(e)}")
            await self.stop()
            raise
    
    async def stop(self):
        """Detener el sistema de forma ordenada"""
        logger.info("Deteniendo sistema...")
        
        self.is_running = False
        
        try:
            # Detener scheduler
            if self.scheduler:
                await self.scheduler.stop()
            
            # Cerrar conexiones MCP
            if self.mcp_client:
                await self.mcp_client.cleanup()
            
            logger.info("Sistema detenido correctamente")
        
        except Exception as e:
            logger.error(f"Error durante el cierre: {str(e)}")

def handle_signal(signum, frame):
    """Manejar señales del sistema"""
    logger.info(f"\nSeñal {signum} recibida")
    sys.exit(0)

async def main():
    """Punto de entrada principal"""
    # Configurar manejadores de señales
    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)
    
    # Crear y ejecutar aplicación
    app = EmailAgenticApp()
    await app.start()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("\n👋 Aplicación finalizada")
    except Exception as e:
        logger.error(f"Error fatal: {str(e)}")
        sys.exit(1)