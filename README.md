# BookBuddy 📚✨

AI-Powered Document Q&A Assistant - Chat with your documents using Ollama AI.

**Hi! I'm BookBuddy - powered by Ollama AI** - Your friendly reading companion that makes document interaction magical and intuitive.

## Features

- 📄 **Document Upload**: Drag & drop support for PDF, TXT, and DOCX files
- 💬 **Chat Interface**: Beautiful custom-built interface with real-time streaming
- 🤖 **Ollama Integration**: Powered by llama3.1:8b with live status indicators
- 🎨 **Custom Design**: Modern light theme with soft blues and warm oranges
- 📊 **Document Insights**: Key topics detection and document health metrics
- 💡 **Smart Suggestions**: Context-aware questions powered by Ollama
- 🔄 **Streaming Responses**: Real-time typewriter effect from Ollama API
- 📥 **Export Chat**: Download your conversations

## Architecture

This is a **custom web application** (not Streamlit) built with:
- **Backend**: Flask (Python) - RESTful API
- **Frontend**: HTML5, CSS3, JavaScript (Vanilla)
- **AI**: Ollama with llama3.1:8b model

## Prerequisites

1. **Python 3.8+** installed
2. **Ollama** installed and running locally
   - Download from: https://ollama.ai
   - Install the model: `ollama pull llama3.1:8b`

## Installation

1. Clone or download this repository

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Make sure Ollama is running:
```bash
ollama serve
```

4. Verify the model is available:
```bash
ollama list
```

## Usage

1. Start the Flask server:
```bash
python server.py
```

2. Open your browser to:
```
http://localhost:5000
```

3. Upload a document using the sidebar

4. Start chatting with your documents!

## Project Structure

```
BookBuddy/
├── server.py              # Flask backend server
├── config.json            # Application configuration
├── requirements.txt       # Python dependencies
├── README.md             # This file
├── static/
│   ├── index.html        # Main HTML page
│   ├── styles.css        # Custom CSS styling
│   └── app.js            # JavaScript application logic
├── utils/
│   ├── __init__.py
│   ├── config_loader.py   # Configuration loader
│   ├── document_processor.py  # Document processing
│   ├── ollama_client.py   # Ollama API client
│   ├── chat_manager.py    # Chat history management
│   ├── ollama_status.py   # Ollama connection status
│   └── document_insights.py  # Document analysis & insights
└── uploads/              # Uploaded documents (created automatically)
```

## API Endpoints

- `GET /` - Serve main HTML page
- `GET /api/ollama/status` - Check Ollama connection status
- `POST /api/upload` - Upload and process documents
- `GET /api/documents` - Get list of uploaded documents
- `DELETE /api/documents/<filename>` - Delete a document
- `POST /api/chat` - Send chat message (non-streaming)
- `POST /api/chat/stream` - Send chat message (streaming)
- `GET /api/insights` - Get document insights
- `GET /api/config` - Get application configuration

## Configuration

Edit `config.json` to customize:
- UI theme and colors
- Ollama model and parameters
- File upload settings
- Chat behavior
- Feature toggles

## Troubleshooting

**Ollama connection error:**
- Make sure Ollama is running: `ollama serve`
- Check if the model is installed: `ollama list`
- Verify the endpoint in `config.json` matches your Ollama setup

**Document processing errors:**
- For EPUB files, ensure `ebooklib` and `beautifulsoup4` are installed
- Check file size limits (default: 50MB)
- Supported formats: PDF, TXT, DOCX

**Port already in use:**
- Change the port in `server.py` (default: 5000)
- Or stop the process using port 5000

## Development

The application uses:
- **Flask** for the backend API
- **Vanilla JavaScript** for frontend interactivity
- **Custom CSS** for styling (no frameworks)
- **Ollama API** for AI responses

## License

MIT License
