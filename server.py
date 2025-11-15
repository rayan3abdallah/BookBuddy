"""
BookBuddy - Flask Backend Server
Handles document uploads, Ollama integration, and API endpoints
"""

from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import json
import os
from pathlib import Path
import requests
from werkzeug.utils import secure_filename
import time
import pickle
import gc

# Import utilities
from utils.config_loader import load_config
from utils.document_processor import DocumentProcessor
from utils.ollama_client import OllamaClient
from utils.chat_manager import ChatManager
from utils.ollama_status import OllamaStatus
from utils.document_insights import DocumentInsights
from utils.vector_db import VectorDB

app = Flask(__name__, static_folder='static', static_url_path='')
CORS(app)

# Load configuration
config = load_config()

# Initialize utilities
document_processor = DocumentProcessor()
ollama_client = OllamaClient(config)
chat_manager = ChatManager()
ollama_status = OllamaStatus(config["ollama"]["baseUrl"])
document_insights = DocumentInsights()

# Initialize vector database
try:
    vector_db = VectorDB(db_path="./.bookbuddy_storage/vector_db")
    print("[OK] Vector database initialized successfully")
except Exception as e:
    print(f"[WARNING] Vector database initialization failed: {e}")
    print("   Document storage will work but semantic retrieval will be limited")
    vector_db = None

# Storage directories
UPLOAD_FOLDER = Path('uploads')
UPLOAD_FOLDER.mkdir(exist_ok=True)
STORAGE_FOLDER = Path('.bookbuddy_storage')
STORAGE_FOLDER.mkdir(exist_ok=True)
ALLOWED_EXTENSIONS = {'pdf', 'txt', 'docx'}

# Storage files
DOCUMENTS_FILE = STORAGE_FOLDER / 'documents.json'
DOCUMENT_TEXTS_FILE = STORAGE_FOLDER / 'document_texts.pkl'
DOCUMENT_STATS_FILE = STORAGE_FOLDER / 'document_stats.json'
DOCUMENT_CHUNKS_FILE = STORAGE_FOLDER / 'document_chunks.pkl'

# Load persisted data
def load_persisted_data():
    """Load documents, stats, and chunks from disk"""
    documents = {}
    document_texts = {}
    document_stats = {}
    document_chunks = {}
    
    # Load documents metadata
    if DOCUMENTS_FILE.exists():
        try:
            with open(DOCUMENTS_FILE, 'r', encoding='utf-8') as f:
                documents = json.load(f)
            print(f"Loaded {len(documents)} documents metadata")
        except Exception as e:
            print(f"ERROR loading documents: {e}")
    
    # Load document texts (binary)
    if DOCUMENT_TEXTS_FILE.exists():
        try:
            with open(DOCUMENT_TEXTS_FILE, 'rb') as f:
                document_texts = pickle.load(f)
            print(f"Loaded {len(document_texts)} document texts")
        except Exception as e:
            print(f"ERROR loading document texts: {e}")
    
    # Load document stats
    if DOCUMENT_STATS_FILE.exists():
        try:
            with open(DOCUMENT_STATS_FILE, 'r', encoding='utf-8') as f:
                document_stats = json.load(f)
            print(f"Loaded {len(document_stats)} document stats")
        except Exception as e:
            print(f"ERROR loading document stats: {e}")
    
    # Load document chunks
    if DOCUMENT_CHUNKS_FILE.exists():
        try:
            with open(DOCUMENT_CHUNKS_FILE, 'rb') as f:
                document_chunks = pickle.load(f)
            print(f"Loaded chunks for {len(document_chunks)} documents")
        except Exception as e:
            print(f"ERROR loading document chunks: {e}")
    
    return documents, document_texts, document_stats, document_chunks

def save_persisted_data():
    """Save documents, stats, and chunks to disk"""
    try:
        # Save documents metadata
        with open(DOCUMENTS_FILE, 'w', encoding='utf-8') as f:
            json.dump(documents, f, ensure_ascii=False)
        
        # Save document texts (binary)
        with open(DOCUMENT_TEXTS_FILE, 'wb') as f:
            pickle.dump(document_texts, f)
        
        # Save document stats
        with open(DOCUMENT_STATS_FILE, 'w', encoding='utf-8') as f:
            json.dump(document_stats, f, ensure_ascii=False)
        
        # Save document chunks
        with open(DOCUMENT_CHUNKS_FILE, 'wb') as f:
            pickle.dump(document_chunks, f)
    except Exception as e:
        print(f"ERROR saving persisted data: {e}")

# Load persisted data on startup
documents, document_texts, document_stats, document_chunks = load_persisted_data()
chat_sessions = {}

# Memory optimization: Limit maximum context size (3000 chars = ~600 words for faster responses)
MAX_CONTEXT_SIZE = 3000

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route('/')
def index():
    """Serve the main HTML page"""
    return send_from_directory('static', 'index.html')

@app.route('/static/<path:filename>')
def static_files(filename):
    """Serve static files (CSS, JS)"""
    return send_from_directory('static', filename)

@app.route('/api/ollama/status', methods=['GET'])
def get_ollama_status():
    """Check Ollama connection status"""
    status = ollama_status.get_status(config["ollama"]["model"])
    return jsonify(status)

@app.route('/api/upload', methods=['POST'])
def upload_file():
    """Handle file upload"""
    print("DEBUG: Upload endpoint called")
    print("DEBUG: request.files:", request.files)
    print("DEBUG: request.content_type:", request.content_type)
    
    if 'file' not in request.files:
        print("ERROR: No 'file' key in request.files")
        return jsonify({"error": "No file provided"}), 400
    
    file = request.files['file']
    print(f"DEBUG: Received file: {file.filename}, content_type: {file.content_type}")
    
    if file.filename == '':
        print("ERROR: Empty filename")
        return jsonify({"error": "No file selected"}), 400
    
    if not allowed_file(file.filename):
        print(f"ERROR: File not allowed: {file.filename}")
        return jsonify({"error": "File format not supported"}), 400
    
    # Check file size (50MB max)
    file.seek(0, os.SEEK_END)
    file_size = file.tell()
    file.seek(0)
    
    if file_size > 50 * 1024 * 1024:
        return jsonify({"error": "File too large. Max size: 50MB"}), 400
    
    try:
        # Save file
        filename = secure_filename(file.filename)
        filepath = UPLOAD_FOLDER / filename
        file.save(str(filepath))
        
        # Process document - need to pass file with name attribute
        # Create a file-like object with name attribute
        class FileWrapper:
            def __init__(self, filepath, filename):
                self.filepath = filepath
                self.name = filename
                self._data = None
            
            def read(self):
                if self._data is None:
                    with open(self.filepath, 'rb') as f:
                        self._data = f.read()
                return self._data
            
            def __enter__(self):
                return self
            
            def __exit__(self, *args):
                pass
        
        with FileWrapper(filepath, filename) as file_wrapper:
            text = document_processor.process_file(file_wrapper)
        
        # Check if text was extracted
        if not text or len(text.strip()) == 0:
            print(f"ERROR: Failed to extract text from {filename}")
            # Clean up uploaded file
            if filepath.exists():
                filepath.unlink()
            return jsonify({"error": "Failed to extract text from document. The file might be empty, corrupted, image-based, or in an unsupported format."}), 500
        
        print(f"SUCCESS: Extracted {len(text)} characters from {filename}")
        
        # Store document
        documents[filename] = {
            "name": filename,
            "size": file_size,
            "uploaded_at": time.time()
        }
        document_texts[filename] = text
        
        # Generate chunks for this document
        chunks = document_insights.chunk_document(text, chunk_size=1000, overlap=200)
        document_chunks[filename] = chunks
        print(f"SUCCESS: Created {len(chunks)} chunks from {filename}")
        
        # Store chunks in vector database
        if vector_db:
            try:
                print(f"DEBUG: Storing chunks in vector database...")
                flattened_chunks = vector_db.flatten_chunks(chunks, filename)
                
                if flattened_chunks:
                    store_success = vector_db.store_chunks(flattened_chunks, filename)
                    if store_success:
                        print(f"[OK] Successfully stored {len(flattened_chunks)} chunks in vector database")
                    else:
                        print(f"[WARNING] Failed to store chunks in vector database")
                else:
                    print(f"[WARNING] No flattened chunks to store")
            except Exception as e:
                print(f"[WARNING] Vector database storage failed: {e}")
                print("   Document will still be available but semantic retrieval may be limited")
        
        # Generate stats and insights
        stats = document_insights.get_document_stats(text)
        document_stats[filename] = stats
        
        # Debug: Print stats to verify calculation
        print(f"DEBUG: Calculated stats for {filename}: {stats}")
        print(f"DEBUG: Text length: {len(text)}, Word count: {stats.get('word_count', 0)}, Chunk count: {len(chunks)}")
        
        # Validate stats
        if stats.get('chunk_count', 0) == 0 and stats.get('word_count', 0) > 0:
            print(f"WARNING: Chunk count is 0 but word count is {stats.get('word_count', 0)}")
            stats['chunk_count'] = len(chunks)  # Use actual chunk count
        
        # Save to disk (async - don't block response)
        try:
            save_persisted_data()
            print(f"SUCCESS: Saved persisted data for {filename}")
        except Exception as save_error:
            print(f"Warning: Failed to save persisted data: {save_error}")
        
        # Force garbage collection to free memory after processing
        gc.collect()
        
        return jsonify({
            "success": True,
            "filename": filename,
            "stats": stats,
            "message": f"Document uploaded and processed successfully. Created {len(chunks)} chunks."
        })
    
    except Exception as e:
        print(f"ERROR uploading file: {str(e)}")
        return jsonify({"error": f"Upload failed: {str(e)}"}), 500

@app.route('/api/documents', methods=['GET'])
def get_documents():
    """Get list of uploaded documents"""
    return jsonify({
        "documents": list(documents.values()),
        "count": len(documents)
    })

@app.route('/api/documents/<filename>', methods=['DELETE'])
def delete_document(filename):
    """Delete a document"""
    if filename in documents:
        del documents[filename]
    if filename in document_texts:
        del document_texts[filename]
    if filename in document_stats:
        del document_stats[filename]
    if filename in document_chunks:
        del document_chunks[filename]
    
    # Delete from vector database
    if vector_db:
        try:
            vector_db.delete_document(filename)
            print(f"[OK] Deleted chunks for {filename} from vector database")
        except Exception as e:
            print(f"[WARNING] Failed to delete from vector database: {e}")
    
    # Delete file
    filepath = UPLOAD_FOLDER / filename
    if filepath.exists():
        filepath.unlink()
    
    # Save to disk
    save_persisted_data()
    
    return jsonify({"success": True, "message": "Document deleted"})

@app.route('/api/chat', methods=['POST'])
def chat():
    """Handle chat messages with Ollama"""
    data = request.json
    message = data.get('message', '')
    session_id = data.get('session_id', 'default')
    
    if not message:
        return jsonify({"error": "No message provided"}), 400
    
    # Get document filter from request
    document_filter = data.get('document', None)
    if document_filter == 'all' or document_filter is None:
        document_filter = None
    
    # Build system prompt with better context handling
    system_prompt = config["ollama"]["systemPrompt"]
    
    # Use vector database for semantic retrieval if available
    if vector_db and document_chunks:
        try:
            # Retrieve relevant chunks based on query using vector similarity
            print(f"DEBUG: Retrieving relevant chunks for query: '{message[:50]}...'")
            if document_filter:
                print(f"DEBUG: Filtering by document: {document_filter}")
            # Reduce to 3 chunks for faster responses
            relevant_chunks = vector_db.retrieve_relevant_chunks(message, n_results=3, document_filter=document_filter)
            
            if relevant_chunks:
                # Build context from retrieved chunks
                context_chunks = []
                context_length = 0
                
                for chunk_data in relevant_chunks:
                    chunk_content = chunk_data['content']
                    if context_length + len(chunk_content) > MAX_CONTEXT_SIZE:
                        break
                    context_chunks.append(chunk_content)
                    context_length += len(chunk_content)
                
                context = "\n\n---\n\n".join(context_chunks)
                print(f"DEBUG: Using {len(context_chunks)} relevant chunks from vector DB (total length: {context_length})")
                system_prompt += f"\n\n=== DOCUMENT CONTENT (from {len(context_chunks)} relevant chunks via semantic search) ===\n{context}\n\nUse the above document content to provide comprehensive, detailed answers. When summarizing, be thorough and cover all key points."
            else:
                # Fallback to first chunks if vector retrieval fails
                print("DEBUG: Vector retrieval returned no results, falling back to first chunks")
                all_chunks = []
                for filename, chunks in document_chunks.items():
                    all_chunks.extend(chunks)
                
                if all_chunks:
                    context_chunks = []
                    context_length = 0
                    for chunk in all_chunks[:5]:  # Use first 5 chunks as fallback
                        if context_length + len(chunk) > MAX_CONTEXT_SIZE:
                            break
                        context_chunks.append(chunk)
                        context_length += len(chunk)
                    
                    if context_chunks:
                        context = "\n\n---\n\n".join(context_chunks)
                        system_prompt += f"\n\n=== DOCUMENT CONTENT (first {len(context_chunks)} chunks) ===\n{context}\n\nUse the above document content to provide comprehensive, detailed answers."
        except Exception as e:
            print(f"[WARNING] Vector retrieval failed: {e}, falling back to simple chunk selection")
            # Fallback to simple chunk selection
            all_chunks = []
            for filename, chunks in document_chunks.items():
                all_chunks.extend(chunks)
            
            if all_chunks:
                context_chunks = all_chunks[:5]  # Use first 5 chunks
                context = "\n\n---\n\n".join(context_chunks)
                if len(context) > MAX_CONTEXT_SIZE:
                    context = context[:MAX_CONTEXT_SIZE]
                system_prompt += f"\n\n=== DOCUMENT CONTENT (first {len(context_chunks)} chunks) ===\n{context}\n\nUse the above document content to provide comprehensive, detailed answers."
    elif document_chunks:
        # Fallback: use first chunks if vector DB not available
        all_chunks = []
        for filename, chunks in document_chunks.items():
            all_chunks.extend(chunks)
        
        if all_chunks:
            context_chunks = []
            context_length = 0
            
            for chunk in all_chunks[:5]:  # Limit to first 5 chunks
                if context_length + len(chunk) > MAX_CONTEXT_SIZE:
                    break
                context_chunks.append(chunk)
                context_length += len(chunk)
            
            if context_chunks:
                context = "\n\n---\n\n".join(context_chunks)
                system_prompt += f"\n\n=== DOCUMENT CONTENT (first {len(context_chunks)} chunks) ===\n{context}\n\nUse the above document content to provide comprehensive, detailed answers."
    
    # Get chat history for this session
    if session_id not in chat_sessions:
        chat_sessions[session_id] = []
    
    history = chat_sessions[session_id]
    
    try:
        # Stream response from Ollama
        response_text = ""
        for chunk in ollama_client.stream_chat(message, system_prompt, history):
            if chunk:
                response_text += chunk
        
        # Update history
        history.append({"role": "user", "content": message})
        history.append({"role": "assistant", "content": response_text})
        
        return jsonify({
            "success": True,
            "response": response_text,
            "session_id": session_id
        })
    
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/chat/stream', methods=['POST'])
def chat_stream():
    """Handle streaming chat messages with Ollama"""
    data = request.json
    message = data.get('message', '')
    session_id = data.get('session_id', 'default')
    
    if not message:
        return jsonify({"error": "No message provided"}), 400
    
    # Get document filter from request
    document_filter = data.get('document', None)
    if document_filter == 'all' or document_filter is None:
        document_filter = None
    
    # Build system prompt with better context handling
    system_prompt = config["ollama"]["systemPrompt"]
    
    # Use vector database for semantic retrieval if available
    if vector_db and document_chunks:
        try:
            # Retrieve relevant chunks based on query using vector similarity
            print(f"DEBUG: Retrieving relevant chunks for query: '{message[:50]}...'")
            if document_filter:
                print(f"DEBUG: Filtering by document: {document_filter}")
            # Reduce to 3 chunks for faster responses
            relevant_chunks = vector_db.retrieve_relevant_chunks(message, n_results=3, document_filter=document_filter)
            
            if relevant_chunks:
                # Build context from retrieved chunks
                context_chunks = []
                context_length = 0
                
                for chunk_data in relevant_chunks:
                    chunk_content = chunk_data['content']
                    if context_length + len(chunk_content) > MAX_CONTEXT_SIZE:
                        break
                    context_chunks.append(chunk_content)
                    context_length += len(chunk_content)
                
                context = "\n\n---\n\n".join(context_chunks)
                print(f"DEBUG: Using {len(context_chunks)} relevant chunks from vector DB (total length: {context_length})")
                system_prompt += f"\n\n=== DOCUMENT CONTENT (from {len(context_chunks)} relevant chunks via semantic search) ===\n{context}\n\nUse the above document content to provide comprehensive, detailed answers. When summarizing, be thorough and cover all key points."
            else:
                # Fallback to first chunks if vector retrieval fails
                print("DEBUG: Vector retrieval returned no results, falling back to first chunks")
                all_chunks = []
                for filename, chunks in document_chunks.items():
                    all_chunks.extend(chunks)
                
                if all_chunks:
                    context_chunks = []
                    context_length = 0
                    for chunk in all_chunks[:5]:  # Use first 5 chunks as fallback
                        if context_length + len(chunk) > MAX_CONTEXT_SIZE:
                            break
                        context_chunks.append(chunk)
                        context_length += len(chunk)
                    
                    if context_chunks:
                        context = "\n\n---\n\n".join(context_chunks)
                        system_prompt += f"\n\n=== DOCUMENT CONTENT (first {len(context_chunks)} chunks) ===\n{context}\n\nUse the above document content to provide comprehensive, detailed answers."
        except Exception as e:
            print(f"[WARNING] Vector retrieval failed: {e}, falling back to simple chunk selection")
            # Fallback to simple chunk selection
            all_chunks = []
            for filename, chunks in document_chunks.items():
                all_chunks.extend(chunks)
            
            if all_chunks:
                context_chunks = all_chunks[:5]  # Use first 5 chunks
                context = "\n\n---\n\n".join(context_chunks)
                if len(context) > MAX_CONTEXT_SIZE:
                    context = context[:MAX_CONTEXT_SIZE]
                system_prompt += f"\n\n=== DOCUMENT CONTENT (first {len(context_chunks)} chunks) ===\n{context}\n\nUse the above document content to provide comprehensive, detailed answers."
    elif document_chunks:
        # Fallback: use first chunks if vector DB not available
        all_chunks = []
        for filename, chunks in document_chunks.items():
            all_chunks.extend(chunks)
        
        if all_chunks:
            context_chunks = []
            context_length = 0
            
            for chunk in all_chunks[:5]:  # Limit to first 5 chunks
                if context_length + len(chunk) > MAX_CONTEXT_SIZE:
                    break
                context_chunks.append(chunk)
                context_length += len(chunk)
            
            if context_chunks:
                context = "\n\n---\n\n".join(context_chunks)
                system_prompt += f"\n\n=== DOCUMENT CONTENT (first {len(context_chunks)} chunks) ===\n{context}\n\nUse the above document content to provide comprehensive, detailed answers."
    
    # Get chat history for this session
    if session_id not in chat_sessions:
        chat_sessions[session_id] = []
    
    history = chat_sessions[session_id]
    
    def generate():
        try:
            # Check Ollama status before making request
            ollama_status_check = ollama_status.get_status(config["ollama"]["model"])
            if not ollama_status_check.get("connected", False):
                error_msg = (
                    "Ollama is not running. Please start Ollama first:\n"
                    "1. Open terminal/command prompt\n"
                    "2. Run: ollama serve\n"
                    "3. Wait for it to start, then try again"
                )
                yield f"data: {json.dumps({'error': error_msg})}\n\n"
                return
            
            if not ollama_status_check.get("model_available", False):
                error_msg = (
                    f"Model '{config['ollama']['model']}' is not available.\n"
                    f"Please pull the model first:\n"
                    f"Run: ollama pull {config['ollama']['model']}"
                )
                yield f"data: {json.dumps({'error': error_msg})}\n\n"
                return
            
            full_response = ""
            chunk_count = 0
            
            print(f"DEBUG: Starting stream for message: '{message[:50]}...'")
            print(f"DEBUG: Context size: {len(system_prompt)} chars")
            
            # Start streaming immediately (no connection status message)
            for chunk in ollama_client.stream_chat(message, system_prompt, history):
                if chunk:
                    full_response += chunk
                    chunk_count += 1
                    # Send each chunk immediately
                    yield f"data: {json.dumps({'chunk': chunk, 'done': False})}\n\n"
            
            print(f"DEBUG: Stream completed, received {chunk_count} chunks, total length: {len(full_response)}")
            
            # Update history
            if full_response:
                history.append({"role": "user", "content": message})
                history.append({"role": "assistant", "content": full_response})
            
            # Send completion signal
            yield f"data: {json.dumps({'chunk': '', 'done': True})}\n\n"
        
        except Exception as e:
            print(f"ERROR in stream generate: {e}")
            import traceback
            traceback.print_exc()
            
            # Provide helpful error message
            error_msg = str(e)
            if "timeout" in error_msg.lower():
                error_msg = (
                    "Request timed out. This can happen if:\n"
                    "1. The model is very large (try a smaller model like llama3.1:8b)\n"
                    "2. The document context is too large\n"
                    "3. Your computer is slow\n"
                    "Try asking a simpler question or reducing document size."
                )
            elif "connect" in error_msg.lower():
                error_msg = (
                    "Cannot connect to Ollama. Please:\n"
                    "1. Make sure Ollama is running (ollama serve)\n"
                    "2. Check if Ollama is accessible at " + config["ollama"]["baseUrl"]
                )
            
            yield f"data: {json.dumps({'error': error_msg})}\n\n"
    
    return app.response_class(generate(), mimetype='text/event-stream')

@app.route('/api/insights', methods=['GET'])
def get_insights():
    """Get document insights"""
    if not document_texts:
        return jsonify({"error": "No documents uploaded"}), 400
    
    # Recalculate stats and chunks for any documents that might be missing them
    for filename, text in document_texts.items():
        needs_recalc = False
        
        # Check if stats are missing
        if filename not in document_stats or not document_stats[filename]:
            needs_recalc = True
        
        # Check if chunks are missing
        if filename not in document_chunks or not document_chunks[filename]:
            needs_recalc = True
        
        if needs_recalc:
            print(f"DEBUG: Recalculating stats and chunks for {filename}")
            
            # Generate chunks
            chunks = document_insights.chunk_document(text, chunk_size=1000, overlap=200)
            document_chunks[filename] = chunks
            print(f"DEBUG: Created {len(chunks)} chunks for {filename}")
            
            # Generate stats
            stats = document_insights.get_document_stats(text)
            # Ensure chunk_count matches actual chunks
            if stats.get('chunk_count', 0) != len(chunks):
                stats['chunk_count'] = len(chunks)
            document_stats[filename] = stats
            print(f"DEBUG: Recalculated stats: {stats}")
    
    # Save updated stats
    try:
        save_persisted_data()
    except Exception as e:
        print(f"Warning: Failed to save updated stats: {e}")
    
    all_text = "\n\n".join(document_texts.values())
    
    # Get key topics
    topics = document_insights.extract_key_topics(all_text, top_n=5)
    
    # Get suggested questions
    suggested = document_insights.generate_suggested_questions(all_text, topics)
    
    # Calculate total stats
    total_chunks = sum(stats.get("chunk_count", 0) for stats in document_stats.values())
    total_pages = sum(stats.get("estimated_pages", 0) for stats in document_stats.values())
    
    # Debug: Print what we're returning
    print(f"DEBUG: document_stats contents: {document_stats}")
    print(f"DEBUG: total_chunks: {total_chunks}, total_pages: {total_pages}")
    
    return jsonify({
        "topics": [{"name": t[0], "count": t[1]} for t in topics],
        "suggested_questions": suggested,
        "stats": {
            "total_chunks": total_chunks,
            "total_pages": total_pages,
            "document_count": len(documents)
        }
    })

@app.route('/api/config', methods=['GET'])
def get_config():
    """Get application configuration"""
    return jsonify(config)

@app.route('/api/summarize', methods=['POST'])
def summarize_document():
    """Generate a summary of uploaded documents"""
    data = request.json
    document_name = data.get('document', None)  # Optional: specific document
    
    if not document_texts:
        return jsonify({"error": "No documents uploaded"}), 400
    
    try:
        # Get text from specific document or all documents
        if document_name and document_name in document_texts:
            text = document_texts[document_name]
            context_info = f"Document: {document_name}"
        else:
            # Combine all documents
            text = "\n\n".join(document_texts.values())
            context_info = f"All {len(document_texts)} uploaded documents"
        
        # Limit text to 4000 chars for faster processing
        text_sample = text[:4000] if len(text) > 4000 else text
        
        # Create summarization prompt
        summary_prompt = f"""Please analyze this document and provide a comprehensive summary:

DOCUMENT CONTEXT: {context_info}

DOCUMENT CONTENT:
{text_sample}

Please provide:
1. 3-5 key main points
2. Overall summary (2-3 sentences)
3. Important topics covered
4. Any notable insights or conclusions

Structure your response clearly with headings and bullet points.
"""
        
        # Get system prompt
        system_prompt = config["ollama"]["systemPrompt"]
        
        # Call Ollama for summarization
        print(f"DEBUG: Generating summary for {context_info}")
        response_text = ""
        
        for chunk in ollama_client.stream_chat(summary_prompt, system_prompt, []):
            if chunk:
                response_text += chunk
        
        if not response_text:
            return jsonify({"error": "Failed to generate summary"}), 500
        
        print(f"DEBUG: Summary generated successfully, length: {len(response_text)}")
        
        return jsonify({
            "success": True,
            "summary": response_text,
            "document": document_name or "All documents",
            "text_length": len(text)
        })
    
    except Exception as e:
        print(f"ERROR generating summary: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": f"Failed to generate summary: {str(e)}"}), 500

if __name__ == '__main__':
    app.run(debug=True, port=5000, host='0.0.0.0')

