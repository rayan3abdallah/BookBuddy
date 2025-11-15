"""Chat history management"""

import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional
import uuid

class ChatManager:
    """Manage chat history and persistence"""
    
    def __init__(self, storage_dir: str = ".bookbuddy_data"):
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(exist_ok=True)
        self.chats_file = self.storage_dir / "chats.json"
        self._load_chats()
    
    def _load_chats(self):
        """Load chats from storage"""
        if self.chats_file.exists():
            try:
                with open(self.chats_file, "r", encoding="utf-8") as f:
                    self.chats = json.load(f)
            except:
                self.chats = {}
        else:
            self.chats = {}
    
    def _save_chats(self):
        """Save chats to storage"""
        with open(self.chats_file, "w", encoding="utf-8") as f:
            json.dump(self.chats, f, indent=2, ensure_ascii=False)
    
    def create_new_chat(self) -> str:
        """Create a new chat and return its ID"""
        chat_id = str(uuid.uuid4())
        self.chats[chat_id] = {
            "id": chat_id,
            "title": "New Chat",
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "messages": [],
            "last_message": ""
        }
        self._save_chats()
        return chat_id
    
    def get_chat(self, chat_id: str) -> Optional[Dict]:
        """Get a specific chat by ID"""
        return self.chats.get(chat_id)
    
    def get_all_chats(self) -> Dict[str, Dict]:
        """Get all chats"""
        # Sort by updated_at, most recent first
        sorted_chats = dict(sorted(
            self.chats.items(),
            key=lambda x: x[1].get("updated_at", ""),
            reverse=True
        ))
        return sorted_chats
    
    def update_chat(self, chat_id: str, messages: List[Dict], last_message: str = ""):
        """Update a chat with new messages"""
        if chat_id not in self.chats:
            self.chats[chat_id] = {
                "id": chat_id,
                "title": "New Chat",
                "created_at": datetime.now().isoformat(),
                "messages": []
            }
        
        self.chats[chat_id]["messages"] = messages
        self.chats[chat_id]["updated_at"] = datetime.now().isoformat()
        
        if last_message:
            self.chats[chat_id]["last_message"] = last_message
            # Update title from first message if still default
            if self.chats[chat_id]["title"] == "New Chat" and messages:
                first_user_msg = next(
                    (msg["content"] for msg in messages if msg["role"] == "user"),
                    None
                )
                if first_user_msg:
                    title = first_user_msg[:50]
                    if len(first_user_msg) > 50:
                        title += "..."
                    self.chats[chat_id]["title"] = title
        
        self._save_chats()
    
    def delete_chat(self, chat_id: str):
        """Delete a chat"""
        if chat_id in self.chats:
            del self.chats[chat_id]
            self._save_chats()

