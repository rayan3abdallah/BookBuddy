"""Ollama connection status checker"""

import requests
from typing import Dict, Optional

class OllamaStatus:
    """Check Ollama connection and model status"""
    
    def __init__(self, base_url: str = "http://localhost:11434"):
        self.base_url = base_url
    
    def check_connection(self) -> Dict[str, any]:
        """Check if Ollama is running and accessible"""
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=2)
            if response.status_code == 200:
                return {"connected": True, "error": None}
            else:
                return {"connected": False, "error": f"Ollama returned status {response.status_code}"}
        except requests.exceptions.ConnectionError:
            return {"connected": False, "error": "Cannot connect to Ollama. Is it running?"}
        except requests.exceptions.Timeout:
            return {"connected": False, "error": "Connection to Ollama timed out"}
        except Exception as e:
            return {"connected": False, "error": str(e)}
    
    def check_model(self, model_name: str) -> Dict[str, any]:
        """Check if a specific model is available"""
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=2)
            if response.status_code == 200:
                models = response.json().get("models", [])
                model_names = [m.get("name", "") for m in models]
                if model_name in model_names:
                    return {"available": True, "error": None}
                else:
                    return {
                        "available": False, 
                        "error": f"Model {model_name} not found. Available models: {', '.join(model_names[:5])}"
                    }
            else:
                return {"available": False, "error": "Failed to fetch model list"}
        except Exception as e:
            return {"available": False, "error": str(e)}
    
    def get_status(self, model_name: str) -> Dict[str, any]:
        """Get complete Ollama status"""
        connection = self.check_connection()
        if not connection["connected"]:
            return {
                "connected": False,
                "model_available": False,
                "model": model_name,
                "error": connection["error"]
            }
        
        model_check = self.check_model(model_name)
        return {
            "connected": True,
            "model_available": model_check["available"],
            "model": model_name,
            "error": model_check.get("error")
        }

