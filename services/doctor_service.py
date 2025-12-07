"""
Doctor service - Business logic for doctor operations
"""
from typing import List, Optional
from datetime import datetime
from bson import ObjectId
from database import get_database
from models import DoctorCreate, DoctorUpdate


def create_doctor(doctor_data: DoctorCreate) -> dict:
    """Create a new doctor"""
    db = get_database()
    doctor_dict = doctor_data.model_dump()
    doctor_dict["created_at"] = datetime.now()
    
    result = db.doctors.insert_one(doctor_dict)
    doctor_dict["_id"] = result.inserted_id
    doctor_dict["id"] = str(result.inserted_id)
    
    return doctor_dict


def get_all_doctors() -> List[dict]:
    """Get all doctors with patient count"""
    db = get_database()
    doctors = list(db.doctors.find().sort("created_at", -1))
    
    for doctor in doctors:
        doctor["id"] = str(doctor["_id"])
        # Count patients assigned to this doctor
        patient_count = db.assignments.count_documents({"doctor_id": doctor["id"]})
        doctor["patient_count"] = patient_count
        # Handle old data format (education -> qualifications)
        if "education" in doctor and "qualifications" not in doctor:
            # Convert old format to new format
            doctor["qualifications"] = [{
                "degree_type": "Bachelor",
                "field": doctor["education"],
                "college_name": "Unknown",
                "passout_date": "",
                "degree_pdf_path": doctor.get("degree_pdf_path")
            }]
        elif "qualifications" not in doctor:
            doctor["qualifications"] = []
        # Convert string qualifications to objects if needed
        elif doctor["qualifications"] and isinstance(doctor["qualifications"][0], str):
            doctor["qualifications"] = [{
                "degree_type": "Bachelor",
                "field": q,
                "college_name": "Unknown",
                "passout_date": "",
                "degree_pdf_path": None
            } for q in doctor["qualifications"]]
        
        # Handle old location format -> service_locations
        if "location" in doctor and "service_locations" not in doctor:
            doctor["service_locations"] = [doctor["location"]]
        elif "service_locations" not in doctor:
            doctor["service_locations"] = []
        
        del doctor["_id"]
    
    return doctors


def get_doctor_by_id(doctor_id: str) -> Optional[dict]:
    """Get doctor by ID"""
    db = get_database()
    try:
        doctor = db.doctors.find_one({"_id": ObjectId(doctor_id)})
        if doctor:
            doctor["id"] = str(doctor["_id"])
            # Count patients
            patient_count = db.assignments.count_documents({"doctor_id": doctor["id"]})
            doctor["patient_count"] = patient_count
            # Handle old data format (education -> qualifications)
            if "education" in doctor and "qualifications" not in doctor:
                doctor["qualifications"] = [doctor["education"]]
            elif "qualifications" not in doctor:
                doctor["qualifications"] = []
            del doctor["_id"]
        return doctor
    except Exception:
        return None


def update_doctor(doctor_id: str, doctor_data: DoctorUpdate) -> Optional[dict]:
    """Update doctor"""
    db = get_database()
    try:
        update_data = {k: v for k, v in doctor_data.model_dump().items() if v is not None}
        
        if not update_data:
            return get_doctor_by_id(doctor_id)
        
        result = db.doctors.find_one_and_update(
            {"_id": ObjectId(doctor_id)},
            {"$set": update_data},
            return_document=True
        )
        
        if result:
            result["id"] = str(result["_id"])
            patient_count = db.assignments.count_documents({"doctor_id": result["id"]})
            result["patient_count"] = patient_count
            del result["_id"]
        
        return result
    except Exception:
        return None


def delete_doctor(doctor_id: str) -> bool:
    """Delete doctor"""
    db = get_database()
    try:
        # Remove all assignments for this doctor
        db.assignments.delete_many({"doctor_id": doctor_id})
        
        # Update patients to remove assigned_doctor_id
        db.patients.update_many(
            {"assigned_doctor_id": doctor_id},
            {"$set": {"assigned_doctor_id": None}}
        )
        
        result = db.doctors.delete_one({"_id": ObjectId(doctor_id)})
        return result.deleted_count > 0
    except Exception:
        return False

