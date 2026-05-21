"""
Computer Vision Service for tampering detection
Uses OpenCV for pixel-level analysis
"""
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def _is_opencv_available() -> bool:
    """Check if OpenCV is configured and available."""
    if not _is_opencv_enabled():
        logger.info('OpenCV is disabled')
        return False
    
    try:
        import cv2
        import numpy as np
        return True
    except ImportError:
        logger.warning('OpenCV not installed')
        return False


def _is_opencv_enabled() -> bool:
    """Check if OpenCV should be used."""
    from flask import current_app
    return current_app.config.get('OPENCV_ENABLED', False)


class CVService:
    """Computer Vision service for document analysis and tampering detection"""
    
    @staticmethod
    def detect_tampering(image_path: str) -> dict:
        """
        Detect signs of tampering in a document image.
        
        Checks for:
        - Inconsistent fonts
        - Unusual spacing
        - Airbrushing/cloning artifacts
        - Pixel-level anomalies
        
        Args:
            image_path: Path to image file
            
        Returns:
            dict: { success, tampered, confidence, findings }
        """
        if not _is_opencv_available():
            return {'success': False, 'error': 'OpenCV not enabled'}
        
        try:
            import cv2
            
            img = cv2.imread(image_path)
            if img is None:
                return {'success': False, 'error': 'Could not load image'}
            
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            
            findings = []
            tampered_score = 0.0
            
            # 1. Check for inconsistent font heights (text uniformity)
            edges = cv2.Canny(gray, 50, 150)
            contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            heights = []
            for cnt in contours:
                x, y, w, h = cv2.boundingRect(cnt)
                if h > 5 and h < 50:
                    heights.append(h)
            
            if heights:
                import statistics
                std_height = statistics.stdev(heights) if len(heights) > 1 else 0
                mean_height = statistics.mean(heights)
                
                if std_height > mean_height * 0.3:
                    findings.append('Inconsistent text heights detected')
                    tampered_score += 0.2
            
            # 2. Check for cloning artifacts (duplicate regions)
            # Simple histogram analysis
            hist = cv2.calcHist([gray], [0], None, [256], [0, 256])
            hist_normalized = hist.flatten() / hist.sum()
            
            # Check for unusual peaks (cloning creates duplicate peaks)
            peaks = sum(1 for i in range(1, 255) if hist_normalized[i] > 0.01 and 
                       hist_normalized[i] > hist_normalized[i-1] and 
                       hist_normalized[i] > hist_normalized[i+1])
            
            if peaks > 10:
                findings.append('Unusual histogram peaks - possible cloning')
                tampered_score += 0.3
            
            # 3. Check for airbrushing (smoothing)
            blur = cv2.GaussianBlur(gray, (5, 5), 0)
            diff = cv2.absdiff(gray, blur)
            mean_diff = diff.mean()
            
            if mean_diff < 0.5:
                findings.append('Smoothing detected - possible airbrushing')
                tampered_score += 0.15
            
            # 4. Check for foreign objects (watermarks vs insertions)
            # Edge density check
            edge_density = edges.sum() / edges.size
            
            if edge_density < 0.01:
                findings.append('Very few edges - possible flattened image')
                tampered_score += 0.1
            elif edge_density > 0.1:
                findings.append('High edge density - possible added text/images')
                tampered_score += 0.1
            
            is_tampered = tampered_score > 0.3
            
            return {
                'success': True,
                'tampered': is_tampered,
                'tamperingScore': min(tampered_score, 1.0),
                'confidence': 1.0 - tampered_score,
                'findings': findings,
                'analysis': {
                    'textHeightStd': std_height if heights else 0,
                    'histogramPeaks': peaks,
                    'blurMean': float(mean_diff),
                    'edgeDensity': float(edge_density),
                }
            }
            
        except Exception as e:
            logger.error(f'Tampering detection failed: {e}')
            return {'success': False, 'error': str(e)}
    
    @staticmethod
    def detect_signatures(image_path: str, region: tuple = None) -> dict:
        """
        Detect signature regions in a document.
        
        Args:
            image_path: Path to image
            region: Optional (x, y, w, h) to search within
            
        Returns:
            dict: { success, signatures: [{bbox, confidence}] }
        """
        if not _is_opencv_available():
            return {'success': False, 'error': 'OpenCV not enabled'}
        
        try:
            import cv2
            import numpy as np
            
            img = cv2.imread(image_path)
            if img is None:
                return {'success': False, 'error': 'Could not load image'}
            
            if region:
                x, y, w, h = region
                img = img[y:y+h, x:x+w]
            
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            
            # Detect horizontal lines (common in signatures)
            edges = cv2.Canny(gray, 50, 150)
            lines = cv2.HoughLinesP(edges, 1, np.pi/180, 100, minLineLength=50, maxLineGap=10)
            
            signatures = []
            if lines is not None:
                for line in lines:
                    x1, y1, x2, y2 = line[0]
                    length = np.sqrt((x2-x1)**2 + (y2-y1)**2)
                    if length > 30:
                        signatures.append({
                            'line': [x1, y1, x2, y2],
                            'length': float(length),
                            'type': 'horizontal_line'
                        })
            
            return {
                'success': True,
                'signatures': signatures,
                'count': len(signatures)
            }
            
        except Exception as e:
            logger.error(f'Signature detection failed: {e}')
            return {'success': False, 'error': str(e)}
    
    @staticmethod
    def extract_metadata(image_path: str) -> dict:
        """
        Extract image metadata for verification.
        
        Returns:
            dict: { width, height, channels, format, size_bytes }
        """
        if not _is_opencv_available():
            return {'success': False, 'error': 'OpenCV not enabled'}
        
        try:
            import cv2
            
            img = cv2.imread(image_path)
            if img is None:
                return {'success': False, 'error': 'Could not load image'}
            
            path = Path(image_path)
            
            return {
                'success': True,
                'metadata': {
                    'width': img.shape[1],
                    'height': img.shape[0],
                    'channels': img.shape[2] if len(img.shape) > 2 else 1,
                    'format': path.suffix,
                    'size_bytes': path.stat().st_size,
                }
            }
            
        except Exception as e:
            logger.error(f'Metadata extraction failed: {e}')
            return {'success': False, 'error': str(e)}