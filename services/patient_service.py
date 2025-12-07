"""
Patient service - Business logic for patient operations
"""
from typing import List, Optional
from datetime import datetime, timedelta
from bson import ObjectId
from database import get_database
from models import PatientCreate, PatientUpdate


def create_patient(patient_data: PatientCreate) -> dict:
    """Create a new patient"""
    db = get_database()
    if db is None:
        raise Exception("Database not connected")
    
    patient_dict = patient_data.model_dump()
    patient_dict["created_at"] = datetime.now()
    patient_dict["assigned_doctor_id"] = None
    
    # Handle package dates
    if patient_dict.get("package_start_date"):
        start_date = datetime.strptime(patient_dict["package_start_date"], '%Y-%m-%d')
        package_days = {
            "1_day": 1,
            "7_days": 7,
            "15_days": 15,
            "30_days": 30
        }
        days = package_days.get(patient_dict["package"], 1)
        end_date = start_date + timedelta(days=days)
        patient_dict["package_end_date"] = end_date.strftime('%Y-%m-%d')
        patient_dict["package_status"] = "Active"
    else:
        patient_dict["package_start_date"] = None
        patient_dict["package_end_date"] = None
        patient_dict["package_status"] = "Not Started"
    
    result = db.patients.insert_one(patient_dict)
    patient_dict["_id"] = result.inserted_id
    patient_dict["id"] = str(result.inserted_id)
    del patient_dict["_id"]
    
    return patient_dict


def get_all_patients() -> List[dict]:
    """Get all patients"""
    db = get_database()
    if db is None:
        return []
    
    try:
        patients = list(db.patients.find().sort("created_at", -1))
        
        for patient in patients:
            patient["id"] = str(patient["_id"])
            # Handle old location field for backward compatibility
            if "service_location" not in patient and "location" in patient:
                patient["service_location"] = patient["location"]
            del patient["_id"]
        
        return patients
    except Exception as e:
        print(f"Error getting patients: {e}")
        return []


def get_patient_by_id(patient_id: str) -> Optional[dict]:
    """Get patient by ID"""
    db = get_database()
    if db is None:
        return None
    
    try:
        patient = db.patients.find_one({"_id": ObjectId(patient_id)})
        if patient:
            patient["id"] = str(patient["_id"])
            # Handle old location field for backward compatibility
            if "service_location" not in patient and "location" in patient:
                patient["service_location"] = patient["location"]
            del patient["_id"]
        return patient
    except Exception:
        return None


def get_patients_by_doctor(doctor_id: str) -> List[dict]:
    """Get all patients assigned to a doctor"""
    db = get_database()
    if db is None:
        return []
    
    try:
        patients = list(db.patients.find({"assigned_doctor_id": doctor_id}).sort("created_at", -1))
        
        for patient in patients:
            patient["id"] = str(patient["_id"])
            # Handle old location field for backward compatibility
            if "service_location" not in patient and "location" in patient:
                patient["service_location"] = patient["location"]
            del patient["_id"]
        
        return patients
    except Exception:
        return []


def update_patient(patient_id: str, patient_data: PatientUpdate) -> Optional[dict]:
    """Update patient"""
    db = get_database()
    if db is None:
        raise Exception("Database not connected")
    
    try:
        update_data = {k: v for k, v in patient_data.model_dump().items() if v is not None}
        
        # Handle package dates if package_start_date is updated
        if "package_start_date" in update_data and update_data["package_start_date"]:
            start_date = datetime.strptime(update_data["package_start_date"], '%Y-%m-%d')
            package = update_data.get("package") or db.patients.find_one({"_id": ObjectId(patient_id)}).get("package")
            package_days = {
                "1_day": 1,
                "7_days": 7,
                "15_days": 15,
                "30_days": 30
            }
            days = package_days.get(package, 1)
            end_date = start_date + timedelta(days=days)
            update_data["package_end_date"] = end_date.strftime('%Y-%m-%d')
            update_data["package_status"] = "Active"
        elif "package_start_date" in update_data and not update_data["package_start_date"]:
            update_data["package_end_date"] = None
            update_data["package_status"] = "Not Started"
        
        if not update_data:
            return get_patient_by_id(patient_id)
        
        result = db.patients.find_one_and_update(
            {"_id": ObjectId(patient_id)},
            {"$set": update_data},
            return_document=True
        )
        
        if result:
            result["id"] = str(result["_id"])
            # Handle old location field for backward compatibility
            if "service_location" not in result and "location" in result:
                result["service_location"] = result["location"]
            del result["_id"]
        return result
    except Exception:
        return None


def delete_patient(patient_id: str) -> bool:
    """Delete patient"""
    db = get_database()
    if db is None:
        return False
    
    try:
        # Also delete related assignments
        db.assignments.delete_many({"patient_id": patient_id})
        result = db.patients.delete_one({"_id": ObjectId(patient_id)})
        return result.deleted_count > 0
    except Exception:
        return False
