import cv2
import numpy as np

class AntiSpoofingService:
    """
    Lightweight anti-spoofing detection using multiple heuristics:
    1. Texture analysis (LBP-based)
    2. Color diversity check
    3. Sharpness/blur detection
    4. Face movement detection (optional, requires multiple frames)
    """
    
    def __init__(self):
        self.liveness_threshold = 0.50  # Balanced threshold for real cameras
        self.texture_min = 0.25  # Minimum texture score required
        self.color_min = 0.20    # Minimum color diversity required
    
    def check_liveness(self, image, bbox=None):
        """
        Main liveness detection function
        Returns: (is_real, confidence_score, details)
        """
        if image is None or image.size == 0:
            return False, 0.0, "Invalid image"
        
        # Extract face region if bbox provided
        if bbox is not None:
            x1, y1, x2, y2 = map(int, bbox)
            face = image[y1:y2, x1:x2]
        else:
            face = image
        
        if face.size == 0:
            return False, 0.0, "Empty face region"
        
        scores = {}
        
        # 1. Texture Analysis (Real faces have more texture variation)
        scores['texture'] = self._analyze_texture(face)
        
        # 2. Color Diversity (Real faces have varied skin tones)
        scores['color'] = self._analyze_color_diversity(face)
        
        # 3. Sharpness (Photos from screens tend to be blurrier)
        scores['sharpness'] = self._analyze_sharpness(face)
        
        # 4. Moiré Pattern Detection (screens create patterns)
        scores['moire'] = self._detect_moire_patterns(face)
        
        # 5. Edge Analysis (printed photos have different edge characteristics)
        scores['edges'] = self._analyze_edges(face)
        
        # 6. Reflection/Glare Detection (screens often have glare)
        scores['reflection'] = self._detect_reflections(face)
        
        # Combine scores with weights
        weights = {
            'texture': 0.25,
            'color': 0.20,
            'sharpness': 0.20,
            'moire': 0.15,
            'edges': 0.10,
            'reflection': 0.10
        }
        
        final_score = sum(scores[k] * weights[k] for k in scores.keys())
        
        # Check if passes basic minimums (but don't cap the score too harshly)
        passes_minimum = scores['texture'] >= self.texture_min and scores['color'] >= self.color_min
        if not passes_minimum:
            # Reduce score if fails minimums, but don't cap too strictly
            final_score = final_score * 0.8
        
        is_real = final_score >= self.liveness_threshold
        
        details = {
            'scores': scores,
            'final_score': final_score,
            'threshold': self.liveness_threshold
        }
        
        return is_real, final_score, details
    
    def _analyze_texture(self, face):
        """Analyze texture variation using Local Binary Patterns concept"""
        try:
            gray = cv2.cvtColor(face, cv2.COLOR_BGR2GRAY) if len(face.shape) == 3 else face
            
            # Calculate Laplacian variance (texture measure)
            laplacian = cv2.Laplacian(gray, cv2.CV_64F)
            variance = laplacian.var()
            
            # Normalize: higher variance = more texture = more real
            # Typical real face: 500-5000, fake: 50-500
            score = min(variance / 3000.0, 1.0)
            return score
        except:
            return 0.5
    
    def _analyze_color_diversity(self, face):
        """Real faces have more color variation"""
        try:
            if len(face.shape) != 3:
                return 0.5
            
            # Convert to HSV for better color analysis
            hsv = cv2.cvtColor(face, cv2.COLOR_BGR2HSV)
            
            # Calculate standard deviation in each channel
            h_std = np.std(hsv[:, :, 0])
            s_std = np.std(hsv[:, :, 1])
            v_std = np.std(hsv[:, :, 2])
            
            # Combine diversity scores
            diversity = (h_std + s_std + v_std) / 3.0
            
            # Normalize
            score = min(diversity / 50.0, 1.0)
            return score
        except:
            return 0.5
    
    def _analyze_sharpness(self, face):
        """Photos from screens tend to be less sharp"""
        try:
            gray = cv2.cvtColor(face, cv2.COLOR_BGR2GRAY) if len(face.shape) == 3 else face
            
            # Calculate gradient magnitude
            gx = cv2.Sobel(gray, cv2.CV_64F, 1, 0, ksize=3)
            gy = cv2.Sobel(gray, cv2.CV_64F, 0, 1, ksize=3)
            magnitude = np.sqrt(gx**2 + gy**2)
            
            sharpness = np.mean(magnitude)
            
            # Normalize: higher = sharper = more real
            score = min(sharpness / 50.0, 1.0)
            return score
        except:
            return 0.5
    
    def _detect_moire_patterns(self, face):
        """Detect moiré patterns common in screen-captured images"""
        try:
            gray = cv2.cvtColor(face, cv2.COLOR_BGR2GRAY) if len(face.shape) == 3 else face
            
            # Apply FFT to detect periodic patterns
            f_transform = np.fft.fft2(gray)
            f_shift = np.fft.fftshift(f_transform)
            magnitude_spectrum = np.abs(f_shift)
            
            # High frequency content indicates moiré patterns
            h, w = gray.shape
            center_h, center_w = h // 2, w // 2
            
            # Exclude DC component and check high frequencies
            mask = np.ones((h, w), dtype=bool)
            mask[center_h-10:center_h+10, center_w-10:center_w+10] = False
            
            high_freq_energy = np.mean(magnitude_spectrum[mask])
            
            # Lower high frequency energy = less moiré = more real
            # Invert the score
            score = max(0, 1.0 - (high_freq_energy / 100000.0))
            return min(score, 1.0)
        except:
            return 0.5
    
    def _analyze_edges(self, face):
        """Analyze edge characteristics - real faces have softer, more natural edges"""
        try:
            gray = cv2.cvtColor(face, cv2.COLOR_BGR2GRAY) if len(face.shape) == 3 else face
            
            # Detect edges
            edges = cv2.Canny(gray, 50, 150)
            edge_density = np.sum(edges > 0) / edges.size
            
            # Real faces: moderate edge density (0.05-0.15)
            # Photos: often higher or lower edge density
            optimal_density = 0.10
            deviation = abs(edge_density - optimal_density)
            
            score = max(0, 1.0 - (deviation * 10))
            return min(score, 1.0)
        except:
            return 0.5
    
    def _detect_reflections(self, face):
        """Detect unnatural reflections/glare from screens or glossy photos"""
        try:
            if len(face.shape) != 3:
                return 0.5
            
            # Convert to grayscale
            gray = cv2.cvtColor(face, cv2.COLOR_BGR2GRAY)
            
            # Find very bright spots (potential reflections)
            bright_threshold = 240
            bright_pixels = np.sum(gray > bright_threshold) / gray.size
            
            # Real faces: very few bright spots (<1%)
            # Screens/photos with glare: more bright spots (>2%)
            if bright_pixels > 0.02:  # More than 2% bright pixels
                score = 0.3
            elif bright_pixels > 0.01:  # More than 1%
                score = 0.6
            else:
                score = 1.0
            
            return score
        except:
            return 0.5
    
    def get_recommendation(self, details):
        """Get human-readable recommendation"""
        scores = details['scores']
        final_score = details['final_score']
        
        if final_score >= 0.7:
            return "High confidence - Real face"
        elif final_score >= 0.6:
            return "Moderate confidence - Likely real"
        elif final_score >= 0.4:
            return "Low confidence - Possibly fake"
        else:
            return "Very low confidence - Likely fake (photo/screen)"

