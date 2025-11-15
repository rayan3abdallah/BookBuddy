"""Document processing utilities"""

import PyPDF2
import docx
from io import BytesIO
from typing import Optional
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DocumentProcessor:
    """Process various document formats"""
    
    def process_file(self, file) -> Optional[str]:
        """Process uploaded file and extract text"""
        file_extension = file.name.split(".")[-1].lower()
        logger.info(f"Processing file: {file.name} (type: {file_extension})")
        
        try:
            if file_extension == "pdf":
                text = self._process_pdf(file)
            elif file_extension == "txt":
                text = self._process_txt(file)
            elif file_extension == "docx":
                text = self._process_docx(file)
            elif file_extension == "epub":
                text = self._process_epub(file)
            else:
                logger.error(f"Unsupported file type: {file_extension}")
                return None
            
            # Validate extracted text
            if text and isinstance(text, str):
                text = text.strip()
                if len(text) > 0:
                    logger.info(f"Successfully extracted {len(text)} characters from {file.name}")
                    return text
                else:
                    logger.warning(f"Extracted text is empty for {file.name}")
                    return None
            else:
                logger.error(f"Text extraction returned None or invalid type for {file.name}")
                return None
                
        except Exception as e:
            logger.error(f"Error processing file {file.name}: {str(e)}", exc_info=True)
            return None
    
    def _process_pdf(self, file) -> str:
        """Extract text from PDF with improved error handling"""
        try:
            file_data = file.read() if hasattr(file, 'read') else open(file.filepath, 'rb').read()
            
            if not file_data or len(file_data) == 0:
                logger.error("PDF file is empty")
                return ""
            
            pdf_reader = PyPDF2.PdfReader(BytesIO(file_data))
            num_pages = len(pdf_reader.pages)
            logger.info(f"PDF has {num_pages} pages")
            
            text = ""
            for i, page in enumerate(pdf_reader.pages):
                try:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"
                    else:
                        logger.warning(f"Page {i+1} returned no text")
                except Exception as e:
                    logger.warning(f"Error extracting text from page {i+1}: {str(e)}")
                    continue
            
            if not text.strip():
                logger.error("No text could be extracted from PDF - file might be image-based or corrupted")
                return ""
            
            return text
        except Exception as e:
            logger.error(f"PDF processing failed: {str(e)}", exc_info=True)
            raise
    
    def _process_txt(self, file) -> str:
        """Extract text from TXT with encoding handling"""
        try:
            file_data = file.read() if hasattr(file, 'read') else open(file.filepath, 'rb').read()
            
            if not file_data or len(file_data) == 0:
                logger.error("TXT file is empty")
                return ""
            
            # Try UTF-8 first, then fallback encodings
            encodings = ['utf-8', 'latin-1', 'cp1252', 'iso-8859-1']
            for encoding in encodings:
                try:
                    text = file_data.decode(encoding)
                    logger.info(f"Successfully decoded TXT with {encoding} encoding")
                    return text
                except UnicodeDecodeError:
                    continue
            
            logger.error("Failed to decode TXT file with any encoding")
            return ""
        except Exception as e:
            logger.error(f"TXT processing failed: {str(e)}", exc_info=True)
            raise
    
    def _process_docx(self, file) -> str:
        """Extract text from DOCX with improved parsing"""
        try:
            file_data = file.read() if hasattr(file, 'read') else open(file.filepath, 'rb').read()
            
            if not file_data or len(file_data) == 0:
                logger.error("DOCX file is empty")
                return ""
            
            doc = docx.Document(BytesIO(file_data))
            text = ""
            
            # Extract from paragraphs
            for paragraph in doc.paragraphs:
                if paragraph.text.strip():
                    text += paragraph.text + "\n"
            
            # Extract from tables if any
            for table in doc.tables:
                for row in table.rows:
                    for cell in row.cells:
                        if cell.text.strip():
                            text += cell.text + " "
                    text += "\n"
            
            if not text.strip():
                logger.warning("DOCX file appears to be empty or contains no readable text")
            
            return text
        except Exception as e:
            logger.error(f"DOCX processing failed: {str(e)}", exc_info=True)
            raise
    
    def _process_epub(self, file) -> str:
        """Extract text from EPUB"""
        try:
            import ebooklib
            from ebooklib import epub
            from bs4 import BeautifulSoup
        except ImportError:
            raise ImportError(
                "EPUB support requires additional packages. "
                "Please install them with: pip install ebooklib beautifulsoup4"
            )
        
        try:
            book = epub.read_epub(BytesIO(file.read()))
            text = ""
            for item in book.get_items():
                if item.get_type() == ebooklib.ITEM_DOCUMENT:
                    soup = BeautifulSoup(item.get_content(), 'html.parser')
                    text += soup.get_text() + "\n"
            return text
        except Exception as e:
            raise Exception(f"Failed to process EPUB file: {str(e)}")

