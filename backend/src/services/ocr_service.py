"""
OCR Service using Tesseract
Real OCR for document text extraction
"""
import logging
from flask import current_app
from pathlib import Path

logger = logging.getLogger(__name__)


def _is_tesseract_available() -> bool:
    """Check if Tesseract is configured and available."""
    if not current_app.config.get('TESSERACT_ENABLED', False):
        logger.info('Tesseract OCR is disabled')
        return False
    
    try:
        import pytesseract
        return True
    except ImportError:
        logger.warning('pytesseract not installed')
        return False


class OCRService:
    """Tesseract-based OCR service for document text extraction"""
    
    @staticmethod
    def extract_text_from_image(image_path: str) -> dict:
        """
        Extract text from an image file using Tesseract OCR.
        
        Args:
            image_path: Path to image file
            
        Returns:
            dict: { success, text, confidence }
        """
        if not _is_tesseract_available():
            return {'success': False, 'error': 'Tesseract not enabled'}
        
        try:
            from PIL import Image
            import pytesseract
            
            img = Image.open(image_path)
            
            text = pytesseract.image_to_string(img)
            
            data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
            avg_confidence = sum(data['conf']) / len(data['conf']) if data['conf'] else 0
            
            return {
                'success': True,
                'text': text,
                'confidence': avg_confidence / 100.0,
                'words': len(data['text']),
            }
            
        except Exception as e:
            logger.error(f'OCR failed: {e}')
            return {'success': False, 'error': str(e)}
    
    @staticmethod
    def extract_text_from_pdf(pdf_path: str) -> dict:
        """
        Extract text from PDF pages using Tesseract.
        
        Args:
            pdf_path: Path to PDF file
            
        Returns:
            dict: { success, text, pages }
        """
        if not _is_tesseract_available():
            return {'success': False, 'error': 'Tesseract not enabled'}
        
        try:
            from pdf2image import convert_from_path
            import pytesseract
            
            images = convert_from_path(pdf_path)
            full_text = []
            confidences = []
            
            for i, img in enumerate(images):
                text = pytesseract.image_to_string(img)
                full_text.append(text)
                
                data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
                avg_conf = sum(data['conf']) / len(data['conf']) if data['conf'] else 0
                confidences.append(avg_conf / 100.0)
            
            return {
                'success': True,
                'text': '\n\n--- Page Break ---\n\n'.join(full_text),
                'pages': len(images),
                'avgConfidence': sum(confidences) / len(confidences),
            }
            
        except Exception as e:
            logger.error(f'PDF OCR failed: {e}')
            return {'success': False, 'error': str(e)}
    
    @staticmethod
    def extract_with_layout(pdf_or_image_path: str) -> dict:
        """
        Extract text with layout preservation (headings, tables, etc.)
        
        Uses Tesseract's layout analysis.
        """
        if not _is_tesseract_available():
            return {'success': False, 'error': 'Tesseract not enabled'}
        
        try:
            from PIL import Image
            import pytesseract
            
            path = Path(pdf_or_image_path)
            
            if path.suffix.lower() == '.pdf':
                result = OCRService.extract_text_from_pdf(str(path))
                return result
            
            img = Image.open(str(path))
            
            # Get detailed layout
            data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
            
            blocks = []
            for i, text in enumerate(data['text']):
                if text.strip():
                    blocks.append({
                        'text': text,
                        'left': data['left'][i],
                        'top': data['top'][i],
                        'width': data['width'][i],
                        'height': data['height'][i],
                        'confidence': data['conf'][i] / 100.0,
                    })
            
            full_text = pytesseract.image_to_string(img)
            
            return {
                'success': True,
                'text': full_text,
                'blocks': blocks,
                'confidentBlocks': len([b for b in blocks if b['confidence'] > 0.5]),
            }
            
        except Exception as e:
            logger.error(f'Layout OCR failed: {e}')
            return {'success': False, 'error': str(e)}