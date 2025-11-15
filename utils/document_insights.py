"""Document insights and analysis utilities"""

import re
import logging
from typing import Dict, List, Tuple
from collections import Counter

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DocumentInsights:
    """Generate insights from document text"""
    
    def __init__(self):
        pass
    
    def chunk_document(self, text: str, chunk_size: int = 1000, overlap: int = 200) -> List[str]:
        """
        Split document into chunks using RecursiveCharacterTextSplitter-like approach.
        Tries to split on sentence boundaries first, then paragraph boundaries, then character boundaries.
        """
        if not text or not text.strip():
            logger.warning("Cannot chunk empty text")
            return []
        
        text = text.strip()
        text_length = len(text)
        
        if text_length <= chunk_size:
            # Text fits in one chunk
            logger.info(f"Text ({text_length} chars) fits in single chunk")
            return [text]
        
        chunks = []
        start = 0
        
        logger.info(f"Chunking text of length {text_length} with chunk_size={chunk_size}, overlap={overlap}")
        
        while start < text_length:
            # Calculate end position
            end = min(start + chunk_size, text_length)
            
            # If we're at the end of the text, just take the rest
            if end >= text_length:
                chunk = text[start:].strip()
                if chunk:
                    chunks.append(chunk)
                break
            
            # Try to split at sentence boundary (., !, ?)
            chunk_text = text[start:end]
            
            # Look for sentence endings in the last 20% of the chunk
            search_start = max(0, int(chunk_size * 0.8))
            sentence_endings = re.finditer(r'[.!?]\s+', chunk_text[search_start:])
            
            best_split = None
            for match in sentence_endings:
                split_pos = start + search_start + match.end()
                # Make sure split is within reasonable range
                if split_pos > start + int(chunk_size * 0.5):
                    best_split = split_pos
                    break
            
            # If no sentence boundary found, try paragraph boundary (\n\n)
            if best_split is None:
                para_match = re.search(r'\n\s*\n', chunk_text[search_start:])
                if para_match:
                    best_split = start + search_start + para_match.end()
            
            # If still no good split, try single newline
            if best_split is None:
                newline_match = re.search(r'\n', chunk_text[search_start:])
                if newline_match:
                    best_split = start + search_start + newline_match.end()
            
            # Use best split or fall back to character boundary
            if best_split and best_split > start:
                end = best_split
            
            chunk = text[start:end].strip()
            
            if chunk:  # Only add non-empty chunks
                chunks.append(chunk)
                logger.debug(f"Created chunk {len(chunks)}: {len(chunk)} chars")
            
            # Move start position with overlap
            start = max(start + 1, end - overlap)
        
        logger.info(f"Created {len(chunks)} chunks from text")
        return chunks
    
    def extract_key_topics(self, text: str, top_n: int = 5) -> List[Tuple[str, int]]:
        """Extract key topics/terms from document"""
        if not text:
            return []
        
        # Simple keyword extraction (capitalized words, technical terms)
        words = re.findall(r'\b[A-Z][a-z]+\b', text)
        # Filter out common words
        common_words = {'The', 'This', 'That', 'These', 'Those', 'There', 'They', 'What', 'When', 'Where', 'Which', 'Who', 'Why', 'How'}
        words = [w for w in words if w not in common_words and len(w) > 3]
        
        # Count occurrences
        word_counts = Counter(words)
        return word_counts.most_common(top_n)
    
    def generate_suggested_questions(self, text: str, topics: List[Tuple[str, int]]) -> List[str]:
        """Generate suggested questions based on document content"""
        questions = []
        
        if topics:
            top_topic = topics[0][0]
            questions.append(f"What is {top_topic} according to this document?")
            if len(topics) > 1:
                second_topic = topics[1][0]
                questions.append(f"How does {top_topic} relate to {second_topic}?")
        
        # Generic questions
        questions.extend([
            "Can you summarize the key points?",
            "What are the main topics discussed?",
            "What is the conclusion or main takeaway?"
        ])
        
        return questions[:4]  # Return top 4
    
    def get_document_stats(self, text: str) -> Dict[str, any]:
        """Get document statistics with proper chunk counting"""
        logger.info(f"Calculating stats for text of length: {len(text) if text else 0}")
        
        if not text:
            logger.warning("Empty text provided for stats calculation")
            return {
                "word_count": 0,
                "char_count": 0,
                "chunk_count": 0,
                "estimated_pages": 0
            }
        
        # Clean text - remove extra whitespace but keep content
        text = text.strip()
        if not text or len(text) == 0:
            logger.warning("Text is empty after stripping")
            return {
                "word_count": 0,
                "char_count": 0,
                "chunk_count": 0,
                "estimated_pages": 0
            }
        
        char_count = len(text)
        
        # Calculate word count - split by whitespace and filter empty strings
        words = [w for w in text.split() if w.strip()]
        word_count = len(words)
        
        logger.info(f"Word count: {word_count}, Character count: {char_count}")
        
        # Calculate chunks using the chunking method
        chunks = self.chunk_document(text, chunk_size=1000, overlap=200)
        chunk_count = len(chunks)
        
        # Validate chunks
        if chunk_count == 0 and word_count > 0:
            logger.error(f"ERROR: Chunk count is 0 but word count is {word_count}!")
            logger.error(f"Text preview: {text[:200]}...")
            # Force at least 1 chunk if there's content
            chunk_count = 1
        
        # Rough estimate: 500 words per page (minimum 1 page if there's any content)
        estimated_pages = max(1, (word_count + 249) // 500) if word_count > 0 else 0
        
        stats = {
            "word_count": word_count,
            "char_count": char_count,
            "chunk_count": chunk_count,
            "estimated_pages": estimated_pages
        }
        
        logger.info(f"Stats calculated: {stats}")
        return stats

