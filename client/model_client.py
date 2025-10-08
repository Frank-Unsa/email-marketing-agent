import os
from openai import OpenAI
from dotenv import load_dotenv
from utils.logger import setup_logger

load_dotenv()
logger = setup_logger("model_client")

class OpenAIClient:
    """Cliente de OpenAI para interacciones con LLM"""
    
    def __init__(self, model_name: str = "gpt-4o-mini"):
        self.model_name = model_name
        api_key = os.getenv("OPENAI_API_KEY")
        
        if not api_key:
            raise ValueError("OPENAI_API_KEY no encontrada en .env")
        
        self.client = OpenAI(api_key=api_key)
        logger.info(f"OpenAI client initialized with model: {model_name}")
    
    def chat_completion(self, messages: list[dict], tools: list[dict] = None):
        """Enviar solicitud de chat completion a OpenAI"""
        try:
            args = {
                "model": self.model_name,
                "messages": messages,
            }
            
            if tools:
                args["tools"] = tools
                args["tool_choice"] = "auto"
            
            response = self.client.chat.completions.create(**args)
            return response
            
        except Exception as e:
            logger.error(f"Error en chat completion: {str(e)}")
            raise