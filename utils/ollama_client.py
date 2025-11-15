"""Ollama API client"""

import requests
import json
from typing import Iterator, List, Dict, Optional

class OllamaClient:
    """Client for interacting with Ollama API"""
    
    def __init__(self, config: Dict):
        self.base_url = config["ollama"]["baseUrl"]
        self.model = config["ollama"]["model"]
        self.parameters = config["ollama"]["parameters"]
    
    def stream_chat(self, prompt: str, system_prompt: str, history: List[Dict]) -> Iterator[str]:
        """Stream chat response from Ollama"""
        # Build messages for API
        messages = []
        
        # Add system prompt
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        
        # Add history (last few messages for context)
        for msg in history[-5:]:  # Keep last 5 messages for context
            messages.append({"role": msg["role"], "content": msg["content"]})
        
        # Add current prompt
        messages.append({"role": "user", "content": prompt})
        
        # Determine the correct endpoint
        chat_endpoint = f"{self.base_url}/api/chat"
        
        # Prepare request - remove stream from parameters if it exists, we'll add it separately
        params = {k: v for k, v in self.parameters.items() if k != "stream"}
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": True,
            **params
        }
        
        try:
            # Increase timeout for large documents and slow models
            # Use a tuple: (connect_timeout, read_timeout)
            # 10 seconds to connect, 180 seconds to read (3 minutes)
            print(f"DEBUG: Sending request to Ollama at {chat_endpoint}")
            print(f"DEBUG: Model: {self.model}, Messages: {len(messages)}")
            
            response = requests.post(
                chat_endpoint,
                json=payload,
                stream=True,
                timeout=(10, 180)  # 10s connect, 180s read (3 minutes)
            )
            response.raise_for_status()
            print("DEBUG: Ollama connection established, streaming response...")
            
            for line in response.iter_lines():
                if line:
                    try:
                        data = json.loads(line)
                        # Ollama chat API returns content in message.content
                        if "message" in data and "content" in data["message"]:
                            content = data["message"]["content"]
                            if content:  # Only yield non-empty content
                                yield content
                        # Also check for direct content field (some Ollama versions)
                        elif "content" in data and data["content"]:
                            yield data["content"]
                        
                        # Check if done
                        if data.get("done", False):
                            break
                    except json.JSONDecodeError as e:
                        # Log but continue
                        print(f"JSON decode error: {e}, line: {line}")
                        continue
                    except Exception as e:
                        print(f"Error processing line: {e}")
                        continue
        except requests.exceptions.ConnectionError as e:
            error_msg = (
                f"Failed to connect to Ollama at {self.base_url}. "
                f"Is Ollama running? Try: ollama serve\n"
                f"Error: {str(e)}"
            )
            print(f"ERROR: {error_msg}")
            raise Exception(error_msg)
        except requests.exceptions.Timeout as e:
            error_msg = (
                f"Request to Ollama timed out after 3 minutes. "
                f"This might happen if:\n"
                f"1. The model is very large and slow\n"
                f"2. The document context is too large\n"
                f"3. Ollama is under heavy load\n"
                f"Try reducing document size or using a smaller model.\n"
                f"Error: {str(e)}"
            )
            print(f"ERROR: {error_msg}")
            raise Exception(error_msg)
        except requests.exceptions.HTTPError as e:
            error_detail = ""
            try:
                error_detail = response.json().get("error", str(e))
            except:
                error_detail = str(e)
            raise Exception(f"Ollama API error: {error_detail}")
        except requests.exceptions.RequestException as e:
            raise Exception(f"Failed to connect to Ollama: {str(e)}")

