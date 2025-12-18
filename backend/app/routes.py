from fastapi import APIRouter, UploadFile
import cv2, numpy as np, uuid, json
from app.insightface_service import InsightFaceService
from app.database import fetch_all, execute

router = APIRouter()
face_ai = InsightFaceService()
SIMILARITY_THRESHOLD = 0.65

@router.get("/health")
async def health_check():
    """Check if system is working and show registered faces count"""
    try:
        all_embeddings = fetch_all("SELECT employee_id, embedding FROM face_embeddings")
        return {
            "status": "ok",
            "registered_faces": len(all_embeddings),
            "employee_ids": [row["employee_id"] for row in all_embeddings]
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}

def cosine_similarity(a, b):
    """Calculate cosine similarity between two vectors"""
    return np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))

@router.post("/register/{employee_id}")
async def register(employee_id: str, file: UploadFile, name: str = None):
    print(f"Registration request for employee_id: {employee_id}")
    data = np.frombuffer(await file.read(), np.uint8)
    image = cv2.imdecode(data, cv2.IMREAD_COLOR)
    print(f"Image decoded, shape: {image.shape if image is not None else 'None'}")

    # Get embedding with liveness check
    embedding, liveness_score, details = face_ai.get_embedding_with_liveness(image)
    
    if embedding is None:
        print(f"ERROR: {details}")
        if isinstance(details, str):
            return {"error": details, "liveness_score": liveness_score if liveness_score else 0.0}
        print(f"Anti-spoofing details: {details}")
        return {"error": "No face detected or spoof detected", "liveness_score": liveness_score if liveness_score else 0.0}

    print(f"Embedding extracted, shape: {embedding.shape}, sample: {embedding[:5]}")
    if isinstance(details, dict):
        print(f"Liveness score: {liveness_score:.4f}")
        print(f"  - Texture: {details['scores'].get('texture', 0):.3f}")
        print(f"  - Color: {details['scores'].get('color', 0):.3f}")
        print(f"  - Sharpness: {details['scores'].get('sharpness', 0):.3f}")
        print(f"  - Moiré: {details['scores'].get('moire', 0):.3f}")
        print(f"  - Edges: {details['scores'].get('edges', 0):.3f}")
        print(f"  - Reflection: {details['scores'].get('reflection', 0):.3f}")
    else:
        print(f"Liveness score: {liveness_score:.4f}, Details: {details}")
    
    # First, insert into employees table if not exists
    try:
        employee_name = name if name else f"Employee {employee_id[:8]}"
        execute(
            "INSERT INTO employees (id, name) VALUES (%s, %s) ON CONFLICT (id) DO NOTHING",
            (employee_id, employee_name)
        )
        print(f"Employee {employee_id} ({employee_name}) inserted/exists in employees table")
    except Exception as e:
        print(f"Error inserting employee: {e}")
        return {"error": f"Database error: {str(e)}"}
    
    # Store embedding as JSON string
    try:
        execute(
            "INSERT INTO face_embeddings VALUES (%s, %s)",
            (employee_id, json.dumps(embedding.tolist()))
        )
        print(f"Embedding stored successfully for {employee_id}")
        return {
            "status": "registered",
            "employee_id": employee_id,
            "embedding_size": len(embedding),
            "liveness_score": float(liveness_score)
        }
    except Exception as e:
        print(f"Error storing embedding: {e}")
        return {"error": str(e)}

@router.post("/attendance")
async def attendance(file: UploadFile):
    print("=== Attendance Check Started ===")
    data = np.frombuffer(await file.read(), np.uint8)
    image = cv2.imdecode(data, cv2.IMREAD_COLOR)
    print(f"Image decoded, shape: {image.shape if image is not None else 'None'}")

    # Get embedding with liveness check
    embedding, liveness_score, details = face_ai.get_embedding_with_liveness(image)
    
    if embedding is None:
        print(f"ERROR: {details}")
        if isinstance(details, str):
            return {"matched": False, "error": details, "liveness_score": liveness_score if liveness_score else 0.0}
        print(f"Anti-spoofing details: {details}")
        return {"matched": False, "error": "No face detected or spoof detected", "liveness_score": liveness_score if liveness_score else 0.0}

    print(f"Embedding extracted, shape: {embedding.shape}, sample: {embedding[:5]}")
    if isinstance(details, dict):
        print(f"Liveness score: {liveness_score:.4f}")
        print(f"  - Texture: {details['scores'].get('texture', 0):.3f}")
        print(f"  - Color: {details['scores'].get('color', 0):.3f}")
        print(f"  - Sharpness: {details['scores'].get('sharpness', 0):.3f}")
        print(f"  - Moiré: {details['scores'].get('moire', 0):.3f}")
        print(f"  - Edges: {details['scores'].get('edges', 0):.3f}")
        print(f"  - Reflection: {details['scores'].get('reflection', 0):.3f}")
    else:
        print(f"Liveness score: {liveness_score:.4f}")

    # Fetch all embeddings from database
    all_embeddings = fetch_all("SELECT employee_id, embedding FROM face_embeddings")
    print(f"Found {len(all_embeddings)} registered faces in database")
    
    if not all_embeddings:
        print("ERROR: No registered faces in database")
        return {"matched": False, "error": "No registered faces found. Please register first."}

    # Calculate similarity with each stored embedding
    best_match = None
    best_confidence = 0
    
    for row in all_embeddings:
        stored_embedding = np.array(json.loads(row["embedding"]))
        confidence = cosine_similarity(embedding, stored_embedding)
        print(f"  Employee {row['employee_id']}: confidence = {confidence:.4f}")
        
        if confidence > best_confidence:
            best_confidence = confidence
            best_match = row["employee_id"]
    
    print(f"Best match: {best_match} with confidence: {best_confidence:.4f} (threshold: {SIMILARITY_THRESHOLD})")
    
    if best_confidence < SIMILARITY_THRESHOLD:
        print("RESULT: Confidence below threshold - no match")
        return {
            "matched": False, 
            "best_confidence": float(best_confidence),
            "threshold": SIMILARITY_THRESHOLD,
            "message": "Face not recognized"
        }

    # Get employee name
    employee_data = fetch_all("SELECT name FROM employees WHERE id = %s", (best_match,))
    employee_name = employee_data[0]["name"] if employee_data else f"Employee {best_match[:8]}"

    # Check if attendance already marked today
    today_attendance = fetch_all("""
        SELECT id, created_at, confidence 
        FROM attendance_logs 
        WHERE employee_id = %s 
        AND DATE(created_at) = CURRENT_DATE
    """, (best_match,))
    
    try:
        if today_attendance:
            # Update existing attendance with better confidence if available
            existing_id = today_attendance[0]["id"]
            existing_confidence = today_attendance[0]["confidence"]
            existing_time = today_attendance[0]["created_at"]
            
            if float(best_confidence) > existing_confidence:
                execute(
                    "UPDATE attendance_logs SET confidence = %s, created_at = NOW() WHERE id = %s",
                    (float(best_confidence), existing_id)
                )
                print(f"Attendance UPDATED for {best_match} ({employee_name}) - New confidence: {best_confidence:.4f}")
                return {
                    "matched": True,
                    "employee_id": best_match,
                    "employee_name": employee_name,
                    "confidence": float(best_confidence),
                    "liveness_score": float(liveness_score),
                    "status": "updated",
                    "message": f"Attendance already marked today at {existing_time}. Updated with better match."
                }
            else:
                print(f"Attendance already exists for {best_match} ({employee_name}) today at {existing_time}")
                return {
                    "matched": True,
                    "employee_id": best_match,
                    "employee_name": employee_name,
                    "confidence": existing_confidence,
                    "liveness_score": float(liveness_score),
                    "status": "already_marked",
                    "message": f"Attendance already marked today at {existing_time}"
                }
        else:
            # Create new attendance entry
            execute(
                "INSERT INTO attendance_logs (id, employee_id, confidence) VALUES (%s, %s, %s)",
                (str(uuid.uuid4()), best_match, float(best_confidence))
            )
            print(f"Attendance logged successfully for {best_match} ({employee_name})")
            return {
                "matched": True,
                "employee_id": best_match,
                "employee_name": employee_name,
                "confidence": float(best_confidence),
                "liveness_score": float(liveness_score),
                "status": "marked",
                "message": "Attendance marked successfully"
            }
    except Exception as e:
        print(f"Error logging attendance: {e}")
        return {
            "matched": True,
            "employee_id": best_match,
            "employee_name": employee_name,
            "confidence": float(best_confidence),
            "error": str(e)
        }
