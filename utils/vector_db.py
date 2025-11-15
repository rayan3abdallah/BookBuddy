"""Vector Database utilities for document storage and retrieval"""

import logging
from typing import List, Dict, Any, Optional
from pathlib import Path
import numpy as np

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Try to import ChromaDB
try:
    import chromadb
    from chromadb.config import Settings
    CHROMADB_AVAILABLE = True
except ImportError:
    CHROMADB_AVAILABLE = False
    logger.warning("ChromaDB not available. Install with: pip install chromadb")

# Try to import SentenceTransformers
try:
    from sentence_transformers import SentenceTransformer
    SENTENCE_TRANSFORMERS_AVAILABLE = True
except ImportError:
    SENTENCE_TRANSFORMERS_AVAILABLE = False
    logger.warning("SentenceTransformers not available. Install with: pip install sentence-transformers")


class VectorDB:
    """Vector database manager for document chunks"""
    
    def __init__(self, db_path: str = "./vector_db"):
        """Initialize vector database"""
        if not CHROMADB_AVAILABLE:
            raise ImportError("ChromaDB is not installed. Please install it with: pip install chromadb")
        
        self.db_path = Path(db_path)
        self.db_path.mkdir(exist_ok=True)
        
        # Initialize ChromaDB persistent client
        try:
            self.client = chromadb.PersistentClient(
                path=str(self.db_path),
                settings=Settings(anonymized_telemetry=False)
            )
            logger.info(f"Initialized ChromaDB at {self.db_path}")
        except Exception as e:
            logger.error(f"Failed to initialize ChromaDB: {e}")
            raise
        
        # Get or create collection
        try:
            self.collection = self.client.get_or_create_collection(
                name="bookbuddy_documents",
                metadata={"description": "Document chunks for BookBuddy RAG"}
            )
            logger.info(f"Connected to collection: {self.collection.name}")
        except Exception as e:
            logger.error(f"Failed to create/get collection: {e}")
            raise
        
        # Initialize embedding model (lazy loading)
        self.embedding_model = None
    
    def _get_embedding_model(self):
        """Get or initialize the embedding model (lazy loading for memory efficiency)"""
        if self.embedding_model is None:
            if not SENTENCE_TRANSFORMERS_AVAILABLE:
                raise ImportError(
                    "SentenceTransformers is not installed. "
                    "Please install it with: pip install sentence-transformers"
                )
            
            try:
                # Use lightweight, efficient model
                logger.info("Loading embedding model: all-MiniLM-L6-v2")
                self.embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
                logger.info("Embedding model loaded successfully")
            except Exception as e:
                logger.error(f"Failed to load embedding model: {e}")
                raise
        
        return self.embedding_model
    
    def flatten_chunks(self, chunks: List[str], document_id: str) -> List[Dict[str, Any]]:
        """
        Flatten chunks into consistent structure for embedding
        
        Args:
            chunks: List of chunk text strings
            document_id: ID of the source document
            
        Returns:
            List of flattened chunk dictionaries
        """
        if not chunks:
            logger.warning("No chunks provided for flattening")
            return []
        
        flattened = []
        for i, chunk in enumerate(chunks):
            chunk_text = str(chunk).strip()
            if not chunk_text:
                logger.warning(f"Skipping empty chunk {i} for document {document_id}")
                continue
            
            flattened.append({
                'id': f"{document_id}_chunk_{i}",
                'content': chunk_text,
                'metadata': {
                    'chunk_number': i,
                    'document_id': document_id,
                    'token_count': len(chunk_text.split()),
                    'char_count': len(chunk_text)
                }
            })
        
        logger.info(f"Flattened {len(flattened)} chunks from {len(chunks)} input chunks")
        return flattened
    
    def generate_embeddings(self, texts: List[str]) -> np.ndarray:
        """
        Generate vector embeddings for texts
        
        Args:
            texts: List of text strings to embed
            
        Returns:
            numpy array of embeddings
        """
        if not texts:
            logger.warning("No texts provided for embedding")
            return np.array([])
        
        try:
            model = self._get_embedding_model()
            logger.info(f"Generating embeddings for {len(texts)} texts")
            
            # Generate embeddings (this may take a moment)
            embeddings = model.encode(texts, show_progress_bar=False)
            
            logger.info(f"Generated embeddings with shape: {embeddings.shape}")
            return embeddings
        
        except Exception as e:
            logger.error(f"Failed to generate embeddings: {e}")
            raise
    
    def store_chunks(self, flattened_chunks: List[Dict[str, Any]], document_id: str) -> bool:
        """
        Store chunks and their embeddings in vector database
        
        Args:
            flattened_chunks: List of flattened chunk dictionaries
            document_id: ID of the source document
            
        Returns:
            True if successful, False otherwise
        """
        if not flattened_chunks:
            logger.warning("No chunks to store")
            return False
        
        try:
            # First, delete existing chunks for this document (if re-uploading)
            try:
                existing_ids = self.collection.get(
                    where={"document_id": document_id}
                ).get('ids', [])
                if existing_ids:
                    logger.info(f"Removing {len(existing_ids)} existing chunks for document {document_id}")
                    self.collection.delete(ids=existing_ids)
            except Exception as e:
                logger.warning(f"Could not remove existing chunks (may not exist): {e}")
            
            # Extract texts for embedding
            texts = [chunk['content'] for chunk in flattened_chunks]
            
            # Generate embeddings
            embeddings = self.generate_embeddings(texts)
            
            if embeddings.shape[0] != len(flattened_chunks):
                logger.error(f"Embedding count mismatch: {embeddings.shape[0]} vs {len(flattened_chunks)}")
                return False
            
            # Prepare data for ChromaDB
            ids = [chunk['id'] for chunk in flattened_chunks]
            documents = [chunk['content'] for chunk in flattened_chunks]
            metadatas = [chunk['metadata'] for chunk in flattened_chunks]
            embeddings_list = embeddings.tolist()
            
            # Store in ChromaDB
            logger.info(f"Storing {len(flattened_chunks)} chunks in vector database")
            self.collection.add(
                ids=ids,
                embeddings=embeddings_list,
                documents=documents,
                metadatas=metadatas
            )
            
            logger.info(f"✅ Successfully stored {len(flattened_chunks)} chunks for document {document_id}")
            return True
        
        except Exception as e:
            logger.error(f"Failed to store chunks in vector database: {e}")
            return False
    
    def retrieve_relevant_chunks(self, query: str, n_results: int = 5, document_filter: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Retrieve most relevant chunks from vector database based on query
        
        Args:
            query: Search query/question
            n_results: Number of results to return
            document_filter: Optional document ID to filter results
            
        Returns:
            List of relevant chunk dictionaries with content and metadata
        """
        if not query or not query.strip():
            logger.warning("Empty query provided for retrieval")
            return []
        
        try:
            # Generate embedding for query
            model = self._get_embedding_model()
            query_embedding = model.encode([query], show_progress_bar=False)[0]
            
            # Build where clause for filtering
            where_clause = None
            if document_filter:
                where_clause = {"document_id": document_filter}
            
            # Query vector database
            logger.info(f"Querying vector DB for: '{query[:50]}...' (n_results={n_results})")
            results = self.collection.query(
                query_embeddings=[query_embedding.tolist()],
                n_results=min(n_results, 20),  # Limit to max 20 results
                where=where_clause
            )
            
            # Format results
            retrieved_chunks = []
            if results['documents'] and len(results['documents']) > 0:
                documents = results['documents'][0]
                metadatas = results['metadatas'][0] if results['metadatas'] else [{}] * len(documents)
                distances = results['distances'][0] if results['distances'] else [0] * len(documents)
                
                for i, (doc, metadata, distance) in enumerate(zip(documents, metadatas, distances)):
                    retrieved_chunks.append({
                        'content': doc,
                        'metadata': metadata,
                        'similarity_score': 1 - distance,  # Convert distance to similarity
                        'rank': i + 1
                    })
            
            logger.info(f"Retrieved {len(retrieved_chunks)} relevant chunks")
            return retrieved_chunks
        
        except Exception as e:
            logger.error(f"Failed to retrieve chunks from vector database: {e}")
            return []
    
    def delete_document(self, document_id: str) -> bool:
        """
        Delete all chunks for a document
        
        Args:
            document_id: ID of the document to delete
            
        Returns:
            True if successful, False otherwise
        """
        try:
            results = self.collection.get(where={"document_id": document_id})
            if results['ids']:
                self.collection.delete(ids=results['ids'])
                logger.info(f"Deleted {len(results['ids'])} chunks for document {document_id}")
                return True
            else:
                logger.info(f"No chunks found for document {document_id}")
                return True
        except Exception as e:
            logger.error(f"Failed to delete document {document_id}: {e}")
            return False
    
    def get_collection_stats(self) -> Dict[str, Any]:
        """Get statistics about the collection"""
        try:
            count = self.collection.count()
            return {
                'total_chunks': count,
                'collection_name': self.collection.name
            }
        except Exception as e:
            logger.error(f"Failed to get collection stats: {e}")
            return {'total_chunks': 0, 'collection_name': 'unknown'}


def debug_pipeline(chunks: List[str], document_id: str, vector_db: VectorDB):
    """Debug helper for the vector database pipeline"""
    logger.info("=" * 50)
    logger.info("VECTOR DB PIPELINE DEBUG")
    logger.info("=" * 50)
    
    logger.info(f"1. Input chunks: {len(chunks)}")
    for i, chunk in enumerate(chunks[:3]):  # Show first 3
        logger.info(f"   Chunk {i}: {len(chunk)} chars - {chunk[:50]}...")
    
    logger.info(f"\n2. Flattening chunks...")
    flattened = vector_db.flatten_chunks(chunks, document_id)
    logger.info(f"   Flattened chunks: {len(flattened)}")
    
    if flattened:
        logger.info(f"   Example flattened chunk: {flattened[0]['id']} ({flattened[0]['metadata']})")
        
        logger.info(f"\n3. Generating embeddings...")
        texts = [chunk['content'] for chunk in flattened]
        embeddings = vector_db.generate_embeddings(texts)
        logger.info(f"   Embeddings shape: {embeddings.shape}")
        
        logger.info(f"\n4. Storing in vector DB...")
        success = vector_db.store_chunks(flattened, document_id)
        logger.info(f"   Storage success: {success}")
        
        if success:
            logger.info(f"\n5. Testing retrieval...")
            test_query = "What is this document about?"
            results = vector_db.retrieve_relevant_chunks(test_query, n_results=3)
            logger.info(f"   Retrieved {len(results)} chunks for test query")
            for i, result in enumerate(results):
                logger.info(f"   Result {i+1}: similarity={result['similarity_score']:.3f}, "
                          f"doc={result['metadata'].get('document_id', 'unknown')}")
    else:
        logger.error("   FAILED: No flattened chunks to process")
    
    logger.info("=" * 50)

