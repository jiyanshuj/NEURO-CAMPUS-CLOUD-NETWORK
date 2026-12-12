import json
import time
import threading
import numpy as np
from typing import Optional, Dict

from db import get_model_path, download_from_supabase_storage, get_student, get_teacher, get_guest, supabase
from face_engine import (
    ENGINE_NAME,
    bytes_to_bgr,
    extract_faces_and_embeddings,
    extract_primary_embedding_from_bytes,
    match_embedding,
)

# Bounded in-memory cache keeps RAM tiny on Render 512MB free tier while avoiding
# re-downloading model.json from Supabase Storage on every 3-second video frame.
_MODEL_CACHE: Dict[str, tuple[float, Dict]] = {}
_MODEL_CACHE_LOCK = threading.Lock()
_MODEL_CACHE_TTL_SEC = 30.0
_MODEL_CACHE_MAX = 4


def clear_model_cache():
    """Invalidate cached trained models after /train updates Supabase Storage."""
    with _MODEL_CACHE_LOCK:
        _MODEL_CACHE.clear()


def load_model(section: str, year: str) -> Optional[Dict]:
    """
    Load trained model for a specific section and year, or teacher model
    
    Args:
        section: Section name (empty string for teachers)
        year: Academic year (empty string for teachers)
        
    Returns:
        Model data dictionary or None
    """
    try:
        # Check if this is a teacher model request (empty section and year)
        if not section or not year or section.strip() == '' or year.strip() == '':
            print(f"[LOAD MODEL] Loading TEACHER model")
            model_path = "models/teachers/model.json"
        else:
            print(f"[LOAD MODEL] Loading STUDENT model for section={section}, year={year}")
            # Get model path from database
            model_path = get_model_path(section, year)
        
        if not model_path:
            print(f"[LOAD MODEL] No model found")
            return None

        now = time.time()
        with _MODEL_CACHE_LOCK:
            cached = _MODEL_CACHE.get(model_path)
            if cached and (now - cached[0]) < _MODEL_CACHE_TTL_SEC:
                return cached[1]
        
        print(f"[LOAD MODEL] Model path: {model_path}")
        
        # Download model from Supabase Storage
        bucket = "face-recognition-models"
        model_bytes = download_from_supabase_storage(bucket, model_path)
        
        if not model_bytes:
            print(f"[LOAD MODEL] Failed to download model from path: {model_path}")
            return None
        
        # Safely deserialize JSON model (rejects unsafe pickle binaries)
        model_data = json.loads(model_bytes.decode('utf-8'))
        model_data['encodings'] = [np.asarray(enc, dtype=np.float32) for enc in model_data.get('encodings', [])]
        entity_type = model_data.get('entity_type', 'student')
        engine = (model_data.get('training_params') or {}).get('engine', 'legacy_dlib')
        print(f"[LOAD MODEL] Model loaded successfully. Entity type: {entity_type}, Engine: {engine}, Encodings: {len(model_data.get('encodings', []))}")

        with _MODEL_CACHE_LOCK:
            if len(_MODEL_CACHE) >= _MODEL_CACHE_MAX:
                oldest_key = min(_MODEL_CACHE, key=lambda k: _MODEL_CACHE[k][0])
                _MODEL_CACHE.pop(oldest_key, None)
            _MODEL_CACHE[model_path] = (now, model_data)
        
        return model_data
        
    except Exception as e:
        print(f"[LOAD MODEL ERROR] {e}")
        import traceback
        traceback.print_exc()
        return None

def extract_face_encoding_from_bytes(image_data: bytes, verbose: bool = False) -> Optional[np.ndarray]:
    """
    Extract 128-D SFace encoding from image bytes without CMake/dlib
    
    Args:
        image_data: Image bytes
        verbose: Enable detailed logging
        
    Returns:
        Face encoding (128-dimensional vector) or None
    """
    try:
        if verbose:
            print("[EXTRACT ENCODING] Starting OpenCV YuNet+SFace extraction...")
        encoding = extract_primary_embedding_from_bytes(image_data)
        if encoding is None and verbose:
            print("[EXTRACT ENCODING] No faces detected in image")
        return encoding
    except Exception as e:
        if verbose:
            print(f"[EXTRACT ENCODING ERROR] {e}")
        return None

def recognize_face(image_data: bytes, section: str, year: str, tolerance: float = 0.5) -> Dict:
    """
    Recognize face in the given image using trained model
    
    Args:
        image_data: Image bytes
        section: Section name (empty for teachers)
        year: Academic year (empty for teachers)
        tolerance: Face matching tolerance (lower is stricter, default 0.5)
        
    Returns:
        Recognition result dictionary with name, role, color, confidence
    """
    try:
        # Load trained model (only log once)
        model_data = load_model(section, year)
        
        if not model_data:
            return {
                'name': 'Unknown',
                'id': 'N/A',
                'role': 'Unknown',
                'color': 'red',
                'confidence': 0.0,
                'message': 'Model not trained. Please train the model first.'
            }

        model_engine = (model_data.get('training_params') or {}).get('engine')
        if model_engine != ENGINE_NAME:
            return {
                'name': 'Unknown',
                'id': 'N/A',
                'role': 'Unknown',
                'color': 'red',
                'confidence': 0.0,
                'message': 'Model was trained with an older engine. Please click Train Model to refresh embeddings.'
            }

        # Extract face encoding from test image
        test_encoding = extract_face_encoding_from_bytes(image_data, verbose=False)
        
        if test_encoding is None:
            return {
                'name': 'Unknown',
                'id': 'N/A',
                'role': 'Unknown',
                'color': 'red',
                'confidence': 0.0,
                'message': 'No face detected in frame'
            }
        
        # Get known encodings from model
        known_encodings = model_data['encodings']
        known_names = model_data['names']
        known_ids = model_data['ids']
        entity_type = model_data.get('entity_type', 'student')
        
        best_match_index, is_match, best_distance, confidence = match_embedding(
            known_encodings, test_encoding, tolerance=tolerance
        )
        
        # Check if match passes cosine threshold
        if is_match and best_match_index >= 0:
            matched_name = known_names[best_match_index]
            matched_id = known_ids[best_match_index]
            
            # Only log successful matches
            print(f"[MATCH] {matched_name} ({matched_id}) - Role: {entity_type} - Confidence: {confidence:.2%}")
            
            # Determine role and color based on entity type from model
            if entity_type == 'teacher':
                role = 'Teacher'
                color = 'green'
            elif matched_id.startswith('guest_'):
                role = 'Guest'
                color = 'yellow'
            else:
                role = 'Student'
                color = 'green'
            
            return {
                'name': matched_name,
                'id': matched_id,
                'role': role,
                'color': color,
                'confidence': float(confidence),
                'message': 'Face recognized successfully'
            }
        else:
            # No match found - only log occasionally
            return {
                'name': 'Unknown',
                'id': 'N/A',
                'role': 'Unknown',
                'color': 'red',
                'confidence': 0.0,
                'best_distance': float(best_distance),
                'message': 'Face not recognized - not in database'
            }
        
    except Exception as e:
        print(f"[RECOGNIZE FACE ERROR] {e}")
        return {
            'name': 'Unknown',
            'id': 'N/A',
            'role': 'Unknown',
            'color': 'red',
            'confidence': 0.0,
            'message': f'Recognition error: {str(e)}'
        }

def recognize_multiple_faces(image_data: bytes, section: str, year: str, tolerance: float = 0.5) -> list:
    """
    Recognize multiple faces in an image (for group photos or attendance)
    
    Args:
        image_data: Image bytes
        section: Section name (empty for teachers)
        year: Academic year (empty for teachers)
        tolerance: Face matching tolerance
        
    Returns:
        List of recognition results for each detected face
    """
    try:
        print(f"[RECOGNIZE MULTIPLE] Starting multi-face recognition")
        
        # Load trained model
        model_data = load_model(section, year)
        
        if not model_data:
            print("[RECOGNIZE MULTIPLE] Model not found")
            return []

        if (model_data.get('training_params') or {}).get('engine') != ENGINE_NAME:
            print("[RECOGNIZE MULTIPLE] Legacy model engine; please retrain")
            return []

        bgr = bytes_to_bgr(image_data)
        if bgr is None:
            return []

        detected_faces = extract_faces_and_embeddings(bgr)
        if not detected_faces:
            print("[RECOGNIZE MULTIPLE] No faces detected")
            return []

        print(f"[RECOGNIZE MULTIPLE] Found {len(detected_faces)} face(s)")

        results = []
        known_encodings = model_data['encodings']
        known_names = model_data['names']
        known_ids = model_data['ids']
        entity_type = model_data.get('entity_type', 'student')

        for i, (face_encoding, face_location) in enumerate(detected_faces):
            best_match_index, is_match, best_distance, confidence = match_embedding(
                known_encodings, face_encoding, tolerance=tolerance
            )
            print(f"[RECOGNIZE MULTIPLE] Face {i+1}: best_distance={best_distance:.4f}")

            if is_match and best_match_index >= 0:
                matched_name = known_names[best_match_index]
                matched_id = known_ids[best_match_index]
                
                # Determine role and color based on entity type
                if entity_type == 'teacher':
                    role = 'Teacher'
                    color = 'green'
                elif matched_id.startswith('guest_'):
                    role = 'Guest'
                    color = 'yellow'
                else:
                    role = 'Student'
                    color = 'green'
                
                print(f"[RECOGNIZE MULTIPLE] Matched: {matched_name} ({matched_id})")
                
                results.append({
                    'name': matched_name,
                    'id': matched_id,
                    'role': role,
                    'color': color,
                    'confidence': float(confidence),
                    'location': face_location  # (top, right, bottom, left)
                })
            else:
                print(f"[RECOGNIZE MULTIPLE] Face {i+1}: Unknown")
                results.append({
                    'name': 'Unknown',
                    'id': 'N/A',
                    'role': 'Unknown',
                    'color': 'red',
                    'confidence': 0.0,
                    'location': face_location
                })
        
        print(f"[RECOGNIZE MULTIPLE] Processed {len(results)} faces successfully")
        return results
        
    except Exception as e:
        print(f"[RECOGNIZE MULTIPLE ERROR] {e}")
        import traceback
        traceback.print_exc()
        return []

def verify_face(image_data: bytes, enrollment_number: str, tolerance: float = 0.6) -> Dict:
    """
    Verify if the face in the image matches a specific student/teacher/guest
    
    Args:
        image_data: Image bytes
        enrollment_number: Student enrollment number or employee ID or guest token
        tolerance: Face matching tolerance
        
    Returns:
        Verification result dictionary
    """
    try:
        from db import get_student_images, get_teacher_images, get_guest_images
        
        print(f"[VERIFY FACE] Verifying face for ID: {enrollment_number}")
        
        # Determine if this is a teacher, guest, or student
        stored_image_urls = None
        
        # Try teacher first
        teacher = get_teacher(enrollment_number)
        if teacher:
            stored_image_urls = get_teacher_images(enrollment_number)
        else:
            # Try guest
            guest = get_guest(enrollment_number)
            if guest:
                stored_image_urls = get_guest_images(enrollment_number)
            else:
                # Try student
                from db import get_student_images
                stored_image_urls = get_student_images(enrollment_number)
        
        if not stored_image_urls:
            return {
                'verified': False,
                'message': 'No stored images found for this person'
            }
        
        # Extract encoding from test image
        test_encoding = extract_face_encoding_from_bytes(image_data)
        
        if test_encoding is None:
            return {
                'verified': False,
                'message': 'No face detected in test image'
            }
        
        # Load and compare with stored images
        from capture import download_from_url
        
        matches = []
        best_confidences = []

        for url in stored_image_urls[:5]:  # Check first 5 images
            stored_image_data = download_from_url(url)
            if stored_image_data:
                stored_encoding = extract_face_encoding_from_bytes(stored_image_data)
                if stored_encoding is not None:
                    _, _, distance, conf = match_embedding([stored_encoding], test_encoding, tolerance=tolerance)
                    matches.append(distance)
                    best_confidences.append(conf)

        if not matches:
            return {
                'verified': False,
                'message': 'Could not extract encodings from stored images'
            }

        avg_distance = float(np.mean(matches))
        avg_confidence = float(np.mean(best_confidences))
        min_cosine = max(0.28, 0.63 - 0.5 * tolerance)

        print(f"[VERIFY FACE] Average confidence: {avg_confidence:.4f}, Avg distance: {avg_distance:.4f}")

        if avg_confidence >= min_cosine:
            return {
                'verified': True,
                'confidence': avg_confidence,
                'message': 'Face verified successfully'
            }
        else:
            return {
                'verified': False,
                'confidence': avg_confidence,
                'message': 'Face does not match'
            }
        
    except Exception as e:
        print(f"[VERIFY FACE ERROR] {e}")
        import traceback
        traceback.print_exc()
        return {
            'verified': False,
            'message': f'Error: {str(e)}'
        }