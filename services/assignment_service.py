"""
Assignment service - Business logic for patient-doctor assignments
"""
from typing import List, Optional
from datetime import datetime
from bson import ObjectId
from database import get_database
from models import AssignmentCreate


def create_assignment(assignment_data: AssignmentCreate) -> Optional[dict]:
    """Assign patient to doctor"""
    db = get_database()
    
    # Verify patient exists
    patient = db.patients.find_one({"_id": ObjectId(assignment_data.patient_id)})
    if not patient:
        return None
    
    # Verify doctor exists
    doctor = db.doctors.find_one({"_id": ObjectId(assignment_data.doctor_id)})
    if not doctor:
        return None
    
    # Check if assignment already exists
    existing = db.assignments.find_one({
        "patient_id": assignment_data.patient_id,
        "doctor_id": assignment_data.doctor_id
    })
    
    if existing:
        # Return existing assignment
        existing["id"] = str(existing["_id"])
        existing["patient_name"] = patient["name"]
        existing["doctor_name"] = doctor["name"]
        del existing["_id"]
        return existing
    
    # Create new assignment
    assignment_dict = {
        "patient_id": assignment_data.patient_id,
        "doctor_id": assignment_data.doctor_id,
        "created_at": datetime.now()
    }
    
    result = db.assignments.insert_one(assignment_dict)
    
    # Update patient's assigned_doctor_id
    db.patients.update_one(
        {"_id": ObjectId(assignment_data.patient_id)},
        {"$set": {"assigned_doctor_id": assignment_data.doctor_id}}
    )
    
    assignment_dict["_id"] = result.inserted_id
    assignment_dict["id"] = str(result.inserted_id)
    assignment_dict["patient_name"] = patient["name"]
    assignment_dict["doctor_name"] = doctor["name"]
    del assignment_dict["_id"]
    
    return assignment_dict


def get_all_assignments() -> List[dict]:
    """Get all assignments with patient and doctor details"""
    db = get_database()
    assignments = list(db.assignments.find().sort("created_at", -1))
    
    for assignment in assignments:
        assignment["id"] = str(assignment["_id"])
        
        # Get patient details
        patient = db.patients.find_one({"_id": ObjectId(assignment["patient_id"])})
        if patient:
            assignment["patient_name"] = patient.get("name", "Unknown")
            assignment["patient_problem"] = patient.get("problem", "")
            assignment["patient_package"] = patient.get("package", "")
            assignment["patient_location"] = patient.get("location", "")
        else:
            assignment["patient_name"] = "Unknown"
            assignment["patient_problem"] = ""
            assignment["patient_package"] = ""
            assignment["patient_location"] = ""
        
        # Get doctor details
        doctor = db.doctors.find_one({"_id": ObjectId(assignment["doctor_id"])})
        if doctor:
            assignment["doctor_name"] = doctor.get("name", "Unknown")
            assignment["doctor_location"] = doctor.get("location", "")
            assignment["doctor_education"] = doctor.get("education", "")
        else:
            assignment["doctor_name"] = "Unknown"
            assignment["doctor_location"] = ""
            assignment["doctor_education"] = ""
        
        del assignment["_id"]
    
    return assignments


def get_assignments_by_doctor(doctor_id: str) -> List[dict]:
    """Get all assignments for a specific doctor with patient details"""
    db = get_database()
    assignments = list(db.assignments.find({"doctor_id": doctor_id}).sort("created_at", -1))
    
    for assignment in assignments:
        assignment["id"] = str(assignment["_id"])
        
        # Get patient details
        patient = db.patients.find_one({"_id": ObjectId(assignment["patient_id"])})
        if patient:
            assignment["patient_name"] = patient.get("name", "Unknown")
            assignment["patient_problem"] = patient.get("problem", "")
            assignment["patient_package"] = patient.get("package", "")
            assignment["patient_location"] = patient.get("location", "")
        else:
            assignment["patient_name"] = "Unknown"
            assignment["patient_problem"] = ""
            assignment["patient_package"] = ""
            assignment["patient_location"] = ""
        
        # Get doctor details
        doctor = db.doctors.find_one({"_id": ObjectId(assignment["doctor_id"])})
        if doctor:
            assignment["doctor_name"] = doctor.get("name", "Unknown")
            assignment["doctor_location"] = doctor.get("location", "")
        else:
            assignment["doctor_name"] = "Unknown"
            assignment["doctor_location"] = ""
        
        del assignment["_id"]
    
    return assignments


def delete_assignment(assignment_id: str) -> bool:
    """Remove assignment"""
    db = get_database()
    try:
        assignment = db.assignments.find_one({"_id": ObjectId(assignment_id)})
        if not assignment:
            return False
        
        # Update patient to remove assigned_doctor_id
        db.patients.update_one(
            {"_id": ObjectId(assignment["patient_id"])},
            {"$set": {"assigned_doctor_id": None}}
        )
        
        result = db.assignments.delete_one({"_id": ObjectId(assignment_id)})
        return result.deleted_count > 0
    except Exception:
        return False

