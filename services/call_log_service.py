"""
Call Log Service - Business logic for call recording operations
"""
from typing import Optional
from datetime import datetime
from bson import ObjectId
from database import get_database


def check_patient_by_phone(phone_number: str, doctor_id: str) -> Optional[dict]:
    """
    Check if phone number belongs to a patient assigned to the doctor
    
    Args:
        phone_number: Phone number to check
        doctor_id: Doctor ID
        
    Returns:
        Dictionary with patient info if found, None otherwise
        Format: {
            "status": "PATIENT_FOUND" or "NOT_FOUND",
            "patient_id": str or None,
            "patient_name": str or None
        }
    """
    db = get_database()
    if db is None:
        return {
            "status": "NOT_FOUND",
            "patient_id": None,
            "patient_name": None
        }
    
    try:
        # Normalize phone number (remove spaces, dashes, etc.)
        normalized_phone = phone_number.strip().replace(" ", "").replace("-", "").replace("+", "")
        
        # Search for patient with this phone number assigned to this doctor
        patient = db.patients.find_one({
            "mobile": {"$regex": normalized_phone, "$options": "i"},
            "assigned_doctor_id": doctor_id
        })
        
        if patient:
            return {
                "status": "PATIENT_FOUND",
                "patient_id": str(patient["_id"]),
                "patient_name": patient.get("name", "Unknown")
            }
        else:
            return {
                "status": "NOT_FOUND",
                "patient_id": None,
                "patient_name": None
            }
    except Exception as e:
        print(f"Error checking patient by phone: {e}")
        return {
            "status": "NOT_FOUND",
            "patient_id": None,
            "patient_name": None
        }


def save_call_log(log_data: dict) -> Optional[dict]:
    """
    Save call log to database
    
    Args:
        log_data: Dictionary containing:
            - doctor_id: str
            - patient_id: str
            - phone_number: str
            - session_id: str
            - recording_url: str
            - duration: float (in seconds)
            
    Returns:
        Saved call log document with id, or None if save fails
    """
    db = get_database()
    if db is None:
        raise Exception("Database not connected")
    
    try:
        call_log = {
            "doctor_id": log_data["doctor_id"],
            "patient_id": log_data["patient_id"],
            "phone_number": log_data["phone_number"],
            "session_id": log_data["session_id"],
            "recording_url": log_data["recording_url"],
            "duration": log_data["duration"],
            "created_at": datetime.now()
        }
        
        result = db.call_logs.insert_one(call_log)
        call_log["_id"] = result.inserted_id
        call_log["id"] = str(result.inserted_id)
        del call_log["_id"]
        
        print(f"✅ Call log saved: {call_log['id']}")
        return call_log
    except Exception as e:
        print(f"❌ Error saving call log: {e}")
        return None


def get_call_logs_by_doctor(doctor_id: str, limit: int = 50) -> list:
    """
    Get call logs for a specific doctor
    
    Args:
        doctor_id: Doctor ID
        limit: Maximum number of logs to return
        
    Returns:
        List of call log documents
    """
    db = get_database()
    if db is None:
        return []
    
    try:
        logs = list(db.call_logs.find({"doctor_id": doctor_id})
                    .sort("created_at", -1)
                    .limit(limit))
        
        for log in logs:
            log["id"] = str(log["_id"])
            del log["_id"]
        
        return logs
    except Exception as e:
        print(f"Error getting call logs: {e}")
        return []


def get_call_logs_by_patient(patient_id: str, limit: int = 50) -> list:
    """
    Get call logs for a specific patient
    
    Args:
        patient_id: Patient ID
        limit: Maximum number of logs to return
        
    Returns:
        List of call log documents
    """
    db = get_database()
    if db is None:
        return []
    
    try:
        logs = list(db.call_logs.find({"patient_id": patient_id})
                    .sort("created_at", -1)
                    .limit(limit))
        
        for log in logs:
            log["id"] = str(log["_id"])
            del log["_id"]
        
        return logs
    except Exception as e:
        print(f"Error getting call logs: {e}")
        return []


def get_call_log_by_id(log_id: str) -> Optional[dict]:
    """
    Get a specific call log by ID
    
    Args:
        log_id: Call log ID
        
    Returns:
        Call log document or None if not found
    """
    db = get_database()
    if db is None:
        return None
    
    try:
        log = db.call_logs.find_one({"_id": ObjectId(log_id)})
        if log:
            log["id"] = str(log["_id"])
            del log["_id"]
        return log
    except Exception:
        return None

