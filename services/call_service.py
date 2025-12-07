"""
Call Management service - Business logic for inquiry/call operations
"""
from typing import List, Optional
from datetime import datetime, timedelta
from bson import ObjectId
from database import get_database
from models import InquiryCreate, InquiryUpdate, CallNote, AddCallNoteRequest


def create_inquiry(inquiry_data: InquiryCreate) -> dict:
    """Create a new patient inquiry"""
    db = get_database()
    if db is None:
        raise Exception("Database not connected")
    
    inquiry_dict = inquiry_data.model_dump()
    inquiry_dict["status"] = "new"
    inquiry_dict["follow_up_number"] = 0
    inquiry_dict["call_notes"] = []
    inquiry_dict["created_at"] = datetime.now()
    inquiry_dict["converted_patient_id"] = None
    inquiry_dict["last_call_date"] = None
    
    result = db.inquiries.insert_one(inquiry_dict)
    inquiry_dict["_id"] = result.inserted_id
    inquiry_dict["id"] = str(result.inserted_id)
    
    return inquiry_dict


def get_all_inquiries(status: Optional[str] = None) -> List[dict]:
    """Get all inquiries, optionally filtered by status"""
    db = get_database()
    if db is None:
        return []
    
    query = {}
    if status and status != "all":
        query["status"] = status
    
    inquiries = list(db.inquiries.find(query).sort("created_at", -1))
    
    for inquiry in inquiries:
        inquiry["id"] = str(inquiry["_id"])
        
        # Ensure all required fields exist with defaults
        if "call_notes" not in inquiry:
            inquiry["call_notes"] = []
        if "follow_up_number" not in inquiry:
            inquiry["follow_up_number"] = 0
        if "status" not in inquiry:
            inquiry["status"] = "new"
        if "source" not in inquiry:
            inquiry["source"] = "WhatsApp"
        
        # Convert call_notes to proper format if they exist
        if inquiry.get("call_notes"):
            # Ensure each note has all required fields
            for note in inquiry["call_notes"]:
                if "caller_name" not in note:
                    note["caller_name"] = "Unknown"
        
        del inquiry["_id"]
    
    return inquiries


def get_inquiry_by_id(inquiry_id: str) -> Optional[dict]:
    """Get inquiry by ID"""
    db = get_database()
    if db is None:
        return None
    
    try:
        inquiry = db.inquiries.find_one({"_id": ObjectId(inquiry_id)})
        if inquiry:
            inquiry["id"] = str(inquiry["_id"])
            del inquiry["_id"]
        return inquiry
    except Exception:
        return None


def update_inquiry(inquiry_id: str, inquiry_data: InquiryUpdate) -> Optional[dict]:
    """Update inquiry"""
    db = get_database()
    if db is None:
        raise Exception("Database not connected")
    
    try:
        update_data = {k: v for k, v in inquiry_data.model_dump().items() if v is not None}
        
        if not update_data:
            return get_inquiry_by_id(inquiry_id)
        
        result = db.inquiries.find_one_and_update(
            {"_id": ObjectId(inquiry_id)},
            {"$set": update_data},
            return_document=True
        )
        
        if result:
            result["id"] = str(result["_id"])
            del result["_id"]
        
        return result
    except Exception:
        return None


def add_call_note(note_data: AddCallNoteRequest) -> Optional[dict]:
    """Add a call note to inquiry and handle follow-up scheduling"""
    db = get_database()
    if db is None:
        raise Exception("Database not connected")
    
    try:
        if not note_data.inquiry_id:
            raise ValueError("Inquiry ID is required")
        
        inquiry = db.inquiries.find_one({"_id": ObjectId(note_data.inquiry_id)})
        if not inquiry:
            return None
        
        # Create call note
        call_note = {
            "date": note_data.date,
            "time": note_data.time,
            "caller_name": note_data.caller_name,
            "description": note_data.description,
            "decision": note_data.decision
        }
        
        # Get current follow-up number
        current_follow_up = inquiry.get("follow_up_number", 0)
        
        # Calculate next follow-up date if scheduling
        next_call_date = None
        next_follow_up = current_follow_up
        new_status = inquiry.get("status", "new")
        
        if note_data.schedule_next_call:
            if current_follow_up == 0:
                # First follow-up: 3 days later
                next_call_date = note_data.next_call_date or (
                    (datetime.strptime(note_data.date, '%Y-%m-%d') + timedelta(days=3)).strftime('%Y-%m-%d')
                )
                next_follow_up = 1
                new_status = "follow_up_scheduled"
            elif current_follow_up == 1:
                # Second follow-up: 7 days later
                next_call_date = note_data.next_call_date or (
                    (datetime.strptime(note_data.date, '%Y-%m-%d') + timedelta(days=7)).strftime('%Y-%m-%d')
                )
                next_follow_up = 2
                new_status = "follow_up_scheduled"
            elif current_follow_up == 2:
                # Third follow-up: 7 days later
                next_call_date = note_data.next_call_date or (
                    (datetime.strptime(note_data.date, '%Y-%m-%d') + timedelta(days=7)).strftime('%Y-%m-%d')
                )
                next_follow_up = 3
                new_status = "follow_up_scheduled"
            else:
                # Max follow-ups reached, mark as rejected
                new_status = "rejected"
        elif current_follow_up >= 3:
            # Max follow-ups reached
            new_status = "rejected"
        
        # Update inquiry
        update_data = {
            "$push": {"call_notes": call_note},
            "$set": {
                "last_call_date": note_data.date,
                "status": new_status,
                "follow_up_number": next_follow_up,
            }
        }
        
        if next_call_date:
            update_data["$set"]["next_call_date"] = next_call_date
        elif note_data.schedule_next_call is False and current_follow_up >= 3:
            # Remove next_call_date if rejecting
            update_data["$set"]["next_call_date"] = None
        
        result = db.inquiries.find_one_and_update(
            {"_id": ObjectId(note_data.inquiry_id)},
            update_data,
            return_document=True
        )
        
        if result:
            result["id"] = str(result["_id"])
            del result["_id"]
        
        return result
    except Exception as e:
        print(f"Error adding call note: {e}")
        return None


def convert_to_patient(inquiry_id: str, patient_data: dict) -> Optional[dict]:
    """Convert inquiry to patient and mark as converted"""
    db = get_database()
    if db is None:
        raise Exception("Database not connected")
    
    try:
        # Create patient from inquiry data
        from services import patient_service
        from models import PatientCreate
        
        inquiry = db.inquiries.find_one({"_id": ObjectId(inquiry_id)})
        if not inquiry:
            return None
        
        # Create patient
        patient_create = PatientCreate(
            name=inquiry.get("name"),
            problem=inquiry.get("problem"),
            age=patient_data["age"],
            mobile=inquiry.get("mobile"),
            email=inquiry.get("email"),
            service_location=patient_data["service_location"],
            address=patient_data.get("address"),
            package=patient_data["package"],
            package_start_date=patient_data.get("package_start_date")
        )
        
        patient = patient_service.create_patient(patient_create)
        
        # Update inquiry status
        db.inquiries.find_one_and_update(
            {"_id": ObjectId(inquiry_id)},
            {
                "$set": {
                    "status": "converted",
                    "converted_patient_id": patient["id"]
                }
            }
        )
        
        return patient
    except Exception as e:
        print(f"Error converting to patient: {e}")
        return None


def reject_inquiry(inquiry_id: str) -> bool:
    """Mark inquiry as rejected"""
    db = get_database()
    if db is None:
        return False
    
    try:
        result = db.inquiries.find_one_and_update(
            {"_id": ObjectId(inquiry_id)},
            {
                "$set": {
                    "status": "rejected",
                    "next_call_date": None
                }
            }
        )
        return result is not None
    except Exception:
        return False


def get_follow_up_due_today() -> List[dict]:
    """Get inquiries with follow-up due today"""
    db = get_database()
    if db is None:
        return []
    
    today = datetime.now().strftime('%Y-%m-%d')
    
    inquiries = list(db.inquiries.find({
        "status": "follow_up_scheduled",
        "next_call_date": today
    }).sort("next_call_date", 1))
    
    for inquiry in inquiries:
        inquiry["id"] = str(inquiry["_id"])
        del inquiry["_id"]
    
    return inquiries


def delete_inquiry(inquiry_id: str) -> bool:
    """Delete inquiry"""
    db = get_database()
    if db is None:
        return False
    
    try:
        result = db.inquiries.delete_one({"_id": ObjectId(inquiry_id)})
        return result.deleted_count > 0
    except Exception:
        return False

