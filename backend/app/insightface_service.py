import insightface
from app.anti_spoofing_service import AntiSpoofingService

class InsightFaceService:
    def __init__(self):
        self.app = insightface.app.FaceAnalysis(
            name="buffalo_l",
            providers=["CPUExecutionProvider"]
        )
        self.app.prepare(ctx_id=0)
        self.anti_spoof = AntiSpoofingService()

    def get_embedding(self, image):
        faces = self.app.get(image)
        if not faces:
            return None
        return faces[0].embedding
    
    def get_embedding_with_liveness(self, image):
        """Get embedding with anti-spoofing check"""
        faces = self.app.get(image)
        if not faces:
            return None, None, "No face detected"
        
        face = faces[0]
        bbox = face.bbox.astype(int)
        
        # Perform liveness check
        is_real, liveness_score, details = self.anti_spoof.check_liveness(image, bbox)
        
        if not is_real:
            recommendation = self.anti_spoof.get_recommendation(details)
            return None, liveness_score, f"Spoof detected: {recommendation}"
        
        return face.embedding, liveness_score, details
