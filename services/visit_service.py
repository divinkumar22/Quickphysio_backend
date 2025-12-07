"""
Visit service - Business logic for visit operations
"""
from typing import List, Optional
from datetime import datetime, timedelta
from bson import ObjectId
from database import get_database
from models import VisitCreate, VisitUpdate


def create_visit(visit_data: VisitCreate) -> Optional[dict]:
    """Create a new visit"""
    db = get_database()
    if db is None:
        raise Exception("Database not connected")

    # Verify patient and doctor exist
    patient = db.patients.find_one({"_id": ObjectId(visit_data.patient_id)})
    doctor = db.doctors.find_one({"_id": ObjectId(visit_data.doctor_id)})

    if not patient or not doctor:
        return None

    visit_dict = visit_data.model_dump()
    visit_dict["status"] = "scheduled"
    visit_dict["created_at"] = datetime.now()
    visit_dict["check_in_time"] = None
    visit_dict["check_out_time"] = None
    visit_dict["check_in_location"] = None

    result = db.visits.insert_one(visit_dict)
    visit_dict["_id"] = result.inserted_id
    visit_dict["id"] = str(result.inserted_id)
    visit_dict["patient_name"] = patient["name"]
    visit_dict["doctor_name"] = doctor["name"]
    visit_dict["patient_problem"] = patient.get("problem")
    visit_dict["patient_address"] = patient.get("address")
    del visit_dict["_id"]

    # Update patient package dates based on visits
    _update_patient_package_dates(visit_data.patient_id, db)

    return visit_dict


def get_visits_by_patient(patient_id: str) -> List[dict]:
    """Get all visits for a patient"""
    db = get_database()
    if db is None:
        return []

    try:
        visits = list(db.visits.find({"patient_id": patient_id}).sort("scheduled_date", -1))
        patient = db.patients.find_one({"_id": ObjectId(patient_id)})
        doctor_ids = set()

        for visit in visits:
            visit["id"] = str(visit["_id"])
            doctor_ids.add(visit["doctor_id"])
            del visit["_id"]

        # Get doctor names
        doctors = {}
        if doctor_ids:
            doctor_list = list(db.doctors.find({"_id": {"$in": [ObjectId(did) for did in doctor_ids]}}))
            doctors = {str(d["_id"]): d["name"] for d in doctor_list}

        for visit in visits:
            visit["doctor_name"] = doctors.get(visit["doctor_id"], "Unknown")
            visit["patient_name"] = patient["name"] if patient else "Unknown"
            visit["patient_problem"] = patient.get("problem") if patient else None
            visit["patient_address"] = patient.get("address") if patient else None

        return visits
    except Exception:
        return []


def get_visits_by_doctor(doctor_id: str) -> List[dict]:
    """Get all visits for a doctor"""
    db = get_database()
    if db is None:
        return []

    try:
        visits = list(db.visits.find({"doctor_id": doctor_id}).sort("scheduled_date", -1))
        patient_ids = set()

        for visit in visits:
            visit["id"] = str(visit["_id"])
            patient_ids.add(visit["patient_id"])
            del visit["_id"]

        # Get patient details
        patients = {}
        if patient_ids:
            patient_list = list(db.patients.find({"_id": {"$in": [ObjectId(pid) for pid in patient_ids]}}))
            patients = {str(p["_id"]): p for p in patient_list}

        for visit in visits:
            patient = patients.get(visit["patient_id"], {})
            visit["patient_name"] = patient.get("name", "Unknown")
            visit["patient_problem"] = patient.get("problem")
            visit["patient_address"] = patient.get("address")
            visit["doctor_name"] = "Current Doctor"  # Will be set from doctor lookup

        return visits
    except Exception:
        return []


def get_today_visits_by_doctor(doctor_id: str) -> List[dict]:
    """Get today's visits for a doctor"""
    db = get_database()
    if db is None:
        return []

    try:
        today_str = datetime.now().strftime('%Y-%m-%d')
        visits = list(db.visits.find({
            "doctor_id": doctor_id,
            "scheduled_date": today_str,
            "status": {"$in": ["scheduled", "in_progress"]}
        }).sort("scheduled_time", 1))

        patient_ids = set()
        for visit in visits:
            visit["id"] = str(visit["_id"])
            patient_ids.add(visit["patient_id"])
            del visit["_id"]

        # Get patient details
        patients = {}
        if patient_ids:
            patient_list = list(db.patients.find({"_id": {"$in": [ObjectId(pid) for pid in patient_ids]}}))
            patients = {str(p["_id"]): p for p in patient_list}

        for visit in visits:
            patient = patients.get(visit["patient_id"], {})
            visit["patient_name"] = patient.get("name", "Unknown")
            visit["patient_problem"] = patient.get("problem")
            visit["patient_address"] = patient.get("address")
            visit["doctor_name"] = "Current Doctor"

        return visits
    except Exception:
        return []


def get_visit_by_id(visit_id: str) -> Optional[dict]:
    """Get visit by ID"""
    db = get_database()
    if db is None:
        return None

    try:
        visit = db.visits.find_one({"_id": ObjectId(visit_id)})
        if visit:
            visit["id"] = str(visit["_id"])
            del visit["_id"]

            # Get patient details
            patient = db.patients.find_one({"_id": ObjectId(visit["patient_id"])})
            if patient:
                visit["patient_name"] = patient["name"]
                visit["patient_problem"] = patient.get("problem")
                visit["patient_address"] = patient.get("address")

            # Get doctor details
            doctor = db.doctors.find_one({"_id": ObjectId(visit["doctor_id"])})
            if doctor:
                visit["doctor_name"] = doctor["name"]

        return visit
    except Exception:
        return None


def update_visit(visit_id: str, visit_data: VisitUpdate) -> Optional[dict]:
    """Update visit"""
    db = get_database()
    if db is None:
        raise Exception("Database not connected")

    try:
        update_data = {k: v for k, v in visit_data.model_dump().items() if v is not None}

        if not update_data:
            return get_visit_by_id(visit_id)

        # Get visit before update to get patient_id
        visit_before = db.visits.find_one({"_id": ObjectId(visit_id)})
        if not visit_before:
            return None
        
        patient_id = visit_before.get("patient_id")

        result = db.visits.find_one_and_update(
            {"_id": ObjectId(visit_id)},
            {"$set": update_data},
            return_document=True
        )

        if result:
            result["id"] = str(result["_id"])
            del result["_id"]

            # Get patient and doctor details
            patient = db.patients.find_one({"_id": ObjectId(result["patient_id"])})
            doctor = db.doctors.find_one({"_id": ObjectId(result["doctor_id"])})

            if patient:
                result["patient_name"] = patient["name"]
                result["patient_problem"] = patient.get("problem")
                result["patient_address"] = patient.get("address")

            if doctor:
                result["doctor_name"] = doctor["name"]
            
            # Update patient package dates if scheduled_date changed
            if "scheduled_date" in update_data and patient_id:
                _update_patient_package_dates(patient_id, db)

        return result
    except Exception:
        return None


def check_in_visit(visit_id: str, location: str) -> Optional[dict]:
    """Check in for a visit"""
    db = get_database()
    if db is None:
        raise Exception("Database not connected")

    try:
        check_in_time = datetime.now().strftime('%H:%M')
        result = db.visits.find_one_and_update(
            {"_id": ObjectId(visit_id)},
            {
                "$set": {
                    "status": "in_progress",
                    "check_in_time": check_in_time,
                    "check_in_location": location
                }
            },
            return_document=True
        )

        if result:
            result["id"] = str(result["_id"])
            del result["_id"]

            # Get patient and doctor details
            patient = db.patients.find_one({"_id": ObjectId(result["patient_id"])})
            doctor = db.doctors.find_one({"_id": ObjectId(result["doctor_id"])})

            if patient:
                result["patient_name"] = patient["name"]
                result["patient_problem"] = patient.get("problem")
                result["patient_address"] = patient.get("address")

            if doctor:
                result["doctor_name"] = doctor["name"]

        return result
    except Exception:
        return None


def check_out_visit(visit_id: str, notes: str, photos: List[str] = None, location: str = None) -> Optional[dict]:
    """Check out from a visit"""
    db = get_database()
    if db is None:
        raise Exception("Database not connected")

    try:
        check_out_time = datetime.now().strftime('%H:%M')
        update_data = {
            "status": "completed",
            "check_out_time": check_out_time,
            "notes": notes
        }

        if location:
            update_data["check_out_location"] = location

        if photos:
            update_data["photos"] = photos

        # Get visit before update to get patient_id
        visit_before = db.visits.find_one({"_id": ObjectId(visit_id)})
        if not visit_before:
            return None
        
        patient_id = visit_before.get("patient_id")

        result = db.visits.find_one_and_update(
            {"_id": ObjectId(visit_id)},
            {"$set": update_data},
            return_document=True
        )

        if result:
            result["id"] = str(result["_id"])
            del result["_id"]

            # Get patient and doctor details
            patient = db.patients.find_one({"_id": ObjectId(result["patient_id"])})
            doctor = db.doctors.find_one({"_id": ObjectId(result["doctor_id"])})

            if patient:
                result["patient_name"] = patient["name"]
                result["patient_problem"] = patient.get("problem")
                result["patient_address"] = patient.get("address")

            if doctor:
                result["doctor_name"] = doctor["name"]
            
            # Update patient package dates after visit completion
            if patient_id:
                _update_patient_package_dates(patient_id, db)

        return result
    except Exception:
        return None


def _update_patient_package_dates(patient_id: str, db) -> None:
    """Update patient package start and end dates based on visits"""
    try:
        # Get all visits for this patient, sorted by scheduled_date
        visits = list(db.visits.find({"patient_id": patient_id}).sort("scheduled_date", 1))
        
        if not visits:
            return
        
        # Get patient
        patient = db.patients.find_one({"_id": ObjectId(patient_id)})
        if not patient:
            return
        
        # Get package info
        package_days = {
            "1_day": 1,
            "7_days": 7,
            "15_days": 15,
            "30_days": 30
        }
        package = patient.get("package", "1_day")
        total_visits_required = package_days.get(package, 1)
        
        # Get first visit date (earliest scheduled visit)
        first_visit = visits[0]
        first_visit_date = first_visit.get("scheduled_date")
        
        # Get last visit date (based on total visits required)
        # If we have enough visits, the last visit is at position total_visits_required - 1 (0-indexed)
        last_visit_date = None
        if len(visits) >= total_visits_required:
            # We have enough visits, last visit is the one at the required position
            last_visit = visits[total_visits_required - 1]
            last_visit_date = last_visit.get("scheduled_date")
        elif len(visits) < total_visits_required:
            # Not enough visits yet, but we can still set start date
            # End date will be set when we have enough visits
            pass
        
        # Update patient package dates
        update_data = {}
        
        # Set package_start_date from first visit (if not already set)
        if first_visit_date:
            if not patient.get("package_start_date"):
                update_data["package_start_date"] = first_visit_date
            else:
                # If start date exists but first visit is earlier, update it
                existing_start = patient.get("package_start_date")
                if first_visit_date < existing_start:
                    update_data["package_start_date"] = first_visit_date
            
            # Set status to Active if not already completed
            if patient.get("package_status") != "Completed":
                update_data["package_status"] = "Active"
        
        # Set package_end_date from last visit (when we have enough visits)
        if last_visit_date:
            update_data["package_end_date"] = last_visit_date
            # Check if all required visits are completed
            completed_visits = len([v for v in visits[:total_visits_required] if v.get("status") == "completed"])
            if completed_visits >= total_visits_required:
                update_data["package_status"] = "Completed"
        
        # Update patient if we have changes
        if update_data:
            db.patients.update_one(
                {"_id": ObjectId(patient_id)},
                {"$set": update_data}
            )
    except Exception as e:
        print(f"Error updating patient package dates: {e}")


def get_patient_progress(patient_id: str) -> dict:
    """Get patient progress statistics"""
    db = get_database()
    if db is None:
        return {}

    try:
        visits = list(db.visits.find({"patient_id": patient_id}))
        total_visits = len(visits)
        completed_visits = len([v for v in visits if v.get("status") == "completed"])

        # Get package info
        patient = db.patients.find_one({"_id": ObjectId(patient_id)})
        package_days = {
            "1_day": 1,
            "7_days": 7,
            "15_days": 15,
            "30_days": 30
        }
        package = patient.get("package", "1_day") if patient else "1_day"
        total_days = package_days.get(package, 1)

        completion_percentage = (completed_visits / total_days * 100) if total_days > 0 else 0

        # Get recent notes
        recent_notes = []
        for visit in visits[:5]:  # Last 5 visits
            if visit.get("notes"):
                recent_notes.append({
                    "date": visit.get("scheduled_date", ""),
                    "text": visit.get("notes", "")
                })

        return {
            "total_visits": total_visits,
            "completed_visits": completed_visits,
            "remaining_visits": total_days - completed_visits,
            "completion_percentage": round(completion_percentage, 2),
            "recent_notes": recent_notes
        }
    except Exception:
        return {}

