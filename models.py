"""
Pydantic models for request/response validation
"""
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from enum import Enum


class PackageType(str, Enum):
    """Package types"""
    ONE_DAY = "1_day"
    SEVEN_DAYS = "7_days"
    FIFTEEN_DAYS = "15_days"
    THIRTY_DAYS = "30_days"


class LocationType(str, Enum):
    """Available service locations"""
    DELHI = "Delhi"
    NOIDA = "Noida"
    GHAZIABAD = "Ghaziabad"
    GREATER_NOIDA = "Greater Noida"


# Patient Models
class PatientCreate(BaseModel):
    """Patient creation model"""
    name: str = Field(..., min_length=1, description="Patient name")
    problem: str = Field(..., min_length=1, description="Patient problem/condition")
    age: int = Field(..., gt=0, le=150, description="Patient age")
    mobile: Optional[str] = Field(None, description="Patient mobile number")
    email: Optional[str] = Field(None, description="Patient email address")
    service_location: str = Field(..., description="Service location (Delhi, Noida, Ghaziabad, Greater Noida)")
    address: Optional[str] = Field(None, description="Patient's detailed address")
    package: PackageType = Field(..., description="Package type")
    package_start_date: Optional[str] = Field(None, description="Package start date (YYYY-MM-DD)")


class PatientUpdate(BaseModel):
    """Patient update model"""
    name: Optional[str] = Field(None, min_length=1)
    problem: Optional[str] = Field(None, min_length=1)
    age: Optional[int] = Field(None, gt=0, le=150)
    mobile: Optional[str] = Field(None, description="Patient mobile number")
    email: Optional[str] = Field(None, description="Patient email address")
    service_location: Optional[str] = Field(None, description="Service location")
    address: Optional[str] = None
    package: Optional[PackageType] = None
    package_start_date: Optional[str] = Field(None, description="Package start date (YYYY-MM-DD)")


class PatientResponse(BaseModel):
    """Patient response model"""
    id: str
    name: str
    problem: str
    age: int
    mobile: Optional[str] = None
    email: Optional[str] = None
    service_location: str
    address: Optional[str] = None
    package: str
    created_at: datetime
    assigned_doctor_id: Optional[str] = None
    package_start_date: Optional[str] = None
    package_end_date: Optional[str] = None
    package_status: Optional[str] = None  # "Active" or "Completed"

    class Config:
        from_attributes = True


# Doctor Models
class QualificationItem(BaseModel):
    """Individual qualification item"""
    degree_type: str = Field(..., description="Degree type: Bachelor, Master, PhD, etc.")
    field: str = Field(..., description="Field of study: MBBS, BPT, MPT, etc.")
    college_name: str = Field(..., description="College/University name")
    passout_date: str = Field(..., description="Passout date (YYYY-MM-DD)")
    degree_pdf_path: Optional[str] = Field(None, description="Path to degree PDF")


class DoctorCreate(BaseModel):
    """Doctor creation model"""
    name: str = Field(..., min_length=1, description="Doctor name")
    mobile: Optional[str] = Field(None, description="Doctor mobile number")
    email: Optional[str] = Field(None, description="Doctor email address")
    password: Optional[str] = Field(None, description="Doctor password (will be hashed)")
    qualifications: list[QualificationItem] = Field(..., min_items=1, description="List of qualifications")
    service_locations: List[str] = Field(..., min_items=1, description="List of service locations (Delhi, Noida, Ghaziabad, Greater Noida)")
    address: Optional[str] = Field(None, description="Doctor's address")


class DoctorUpdate(BaseModel):
    """Doctor update model"""
    name: Optional[str] = Field(None, min_length=1)
    mobile: Optional[str] = Field(None, description="Doctor mobile number")
    email: Optional[str] = Field(None, description="Doctor email address")
    password: Optional[str] = Field(None, description="Doctor password (will be hashed)")
    qualifications: Optional[list[QualificationItem]] = Field(None, min_items=1)
    service_locations: Optional[List[str]] = Field(None, min_items=1)
    address: Optional[str] = None


class DoctorResponse(BaseModel):
    """Doctor response model"""
    id: str
    name: str
    mobile: Optional[str] = None
    email: Optional[str] = None
    qualifications: list[QualificationItem]
    service_locations: List[str]
    address: Optional[str] = None
    created_at: datetime
    patient_count: int = 0

    class Config:
        from_attributes = True


# Assignment Models
class AssignmentCreate(BaseModel):
    """Assignment creation model"""
    patient_id: str = Field(..., description="Patient ID")
    doctor_id: str = Field(..., description="Doctor ID")


class AssignmentResponse(BaseModel):
    """Assignment response model"""
    id: str
    patient_id: str
    doctor_id: str
    patient_name: str
    doctor_name: str
    created_at: datetime

    class Config:
        from_attributes = True


# Call Management Models
class CallNote(BaseModel):
    """Call note entry"""
    date: str = Field(..., description="Date of call (YYYY-MM-DD)")
    time: str = Field(..., description="Time of call (HH:MM)")
    caller_name: str = Field(..., description="Name of person who made the call")
    description: str = Field(..., description="Call description/notes")
    decision: Optional[str] = Field(None, description="Patient decision")


class InquiryCreate(BaseModel):
    """Patient inquiry creation model"""
    name: str = Field(..., min_length=1, description="Patient name")
    mobile: str = Field(..., min_length=10, description="Patient mobile number")
    location: str = Field(..., description="Patient location")
    problem: str = Field(..., min_length=1, description="Patient problem/condition")
    email: Optional[str] = Field(None, description="Patient email")
    source: Optional[str] = Field("WhatsApp", description="Inquiry source")


class InquiryUpdate(BaseModel):
    """Inquiry update model"""
    name: Optional[str] = Field(None, min_length=1)
    mobile: Optional[str] = Field(None, min_length=10)
    location: Optional[str] = None
    problem: Optional[str] = Field(None, min_length=1)
    email: Optional[str] = None
    status: Optional[str] = Field(None, description="Status: new, follow_up_scheduled, converted, rejected")
    next_call_date: Optional[str] = Field(None, description="Next call date (YYYY-MM-DD)")
    follow_up_number: Optional[int] = Field(None, ge=0, le=3, description="Current follow-up number (0-3)")


class InquiryResponse(BaseModel):
    """Inquiry response model"""
    id: str
    name: str
    mobile: str
    location: str
    problem: str
    email: Optional[str] = None
    source: str
    status: str  # "new", "follow_up_scheduled", "converted", "rejected"
    follow_up_number: int  # 0 = initial, 1-3 = follow-up number
    next_call_date: Optional[str] = None
    call_notes: List[CallNote] = []
    converted_patient_id: Optional[str] = None
    created_at: datetime
    last_call_date: Optional[str] = None

    class Config:
        from_attributes = True


class AddCallNoteRequest(BaseModel):
    """Add call note request"""
    inquiry_id: Optional[str] = Field(None, description="Inquiry ID (set from path parameter)")
    date: str = Field(..., description="Date of call (YYYY-MM-DD)")
    time: str = Field(..., description="Time of call (HH:MM)")
    caller_name: str = Field(..., min_length=1, description="Name of person who made the call")
    description: str = Field(..., min_length=1, description="Call description/notes")
    decision: Optional[str] = Field(None, description="Patient decision")
    schedule_next_call: Optional[bool] = Field(False, description="Schedule next follow-up call")
    next_call_date: Optional[str] = Field(None, description="Next call date if scheduling (YYYY-MM-DD)")


class ConvertToPatientRequest(BaseModel):
    """Convert inquiry to patient request"""
    inquiry_id: Optional[str] = Field(None, description="Inquiry ID (set from path parameter)")
    age: int = Field(..., gt=0, le=150, description="Patient age")
    service_location: str = Field(..., description="Service location")
    address: Optional[str] = Field(None, description="Patient address")
    package: PackageType = Field(..., description="Package type")
    package_start_date: Optional[str] = Field(None, description="Package start date (YYYY-MM-DD)")


# Visit Models for Mobile Apps
class VisitCreate(BaseModel):
    """Visit creation model"""
    patient_id: str = Field(..., description="Patient ID")
    doctor_id: str = Field(..., description="Doctor ID")
    scheduled_date: str = Field(..., description="Scheduled date (YYYY-MM-DD)")
    scheduled_time: str = Field(..., description="Scheduled time (HH:MM)")
    notes: Optional[str] = Field(None, description="Visit notes")


class VisitUpdate(BaseModel):
    """Visit update model"""
    scheduled_date: Optional[str] = None
    scheduled_time: Optional[str] = None
    status: Optional[str] = Field(None, description="Status: scheduled, in_progress, completed, cancelled")
    notes: Optional[str] = None
    check_in_time: Optional[str] = None
    check_out_time: Optional[str] = None
    check_in_location: Optional[str] = None


class VisitResponse(BaseModel):
    """Visit response model"""
    id: str
    patient_id: str
    doctor_id: str
    patient_name: str
    doctor_name: str
    patient_problem: Optional[str] = None
    patient_address: Optional[str] = None
    scheduled_date: str
    scheduled_time: str
    status: str
    check_out_location: Optional[str] = None
    notes: Optional[str] = None
    check_in_time: Optional[str] = None
    check_out_time: Optional[str] = None
    check_in_location: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


# Notification Models
class NotificationRegister(BaseModel):
    """Notification token registration"""
    token: str = Field(..., description="Expo push notification token")
    user_type: str = Field(..., description="user_type: patient or doctor")
    user_id: str = Field(..., description="User ID (patient_id or doctor_id)")


class SendOTPRequest(BaseModel):
    """Send OTP request model"""
    mobile: str = Field(..., description="Mobile number")

class VerifyOTPRequest(BaseModel):
    """Verify OTP request model"""
    mobile: str = Field(..., description="Mobile number")
    otp: str = Field(..., description="OTP code")

class LoginResponse(BaseModel):
    """Login response model"""
    patient_id: str = Field(..., description="Patient ID")
    token: str = Field(..., description="Auth token")
    patient: PatientResponse = Field(..., description="Patient data")

class DoctorLoginRequest(BaseModel):
    """Doctor login request model"""
    email: str = Field(..., description="Doctor email")
    password: str = Field(..., description="Doctor password")

class DoctorLoginResponse(BaseModel):
    """Doctor login response model"""
    doctor_id: str = Field(..., description="Doctor ID")
    token: str = Field(..., description="Auth token")
    doctor: DoctorResponse = Field(..., description="Doctor data")

class NotificationResponse(BaseModel):
    """Notification response model"""
    id: str
    user_id: str
    user_type: str
    title: str
    body: str
    data: Optional[dict] = None
    read: bool = False
    created_at: datetime

    class Config:
        from_attributes = True


# Call Recording Models
class CheckPatientRequest(BaseModel):
    """Check patient by phone number request"""
    phone_number: str = Field(..., min_length=10, description="Phone number to check")
    doctor_id: str = Field(..., description="Doctor ID")


class CheckPatientResponse(BaseModel):
    """Check patient response"""
    status: str = Field(..., description="PATIENT_FOUND or NOT_FOUND")
    patient_id: Optional[str] = Field(None, description="Patient ID if found")
    patient_name: Optional[str] = Field(None, description="Patient name if found")


class SaveCallLogRequest(BaseModel):
    """Save call log request"""
    doctor_id: str = Field(..., description="Doctor ID")
    patient_id: str = Field(..., description="Patient ID")
    phone_number: str = Field(..., min_length=10, description="Phone number called")
    session_id: str = Field(..., description="Recording session ID")
    recording_url: str = Field(..., description="S3 URL of the recording")
    duration: float = Field(..., ge=0, description="Call duration in seconds")


class CallLogResponse(BaseModel):
    """Call log response model"""
    id: str
    doctor_id: str
    patient_id: str
    phone_number: str
    session_id: str
    recording_url: str
    duration: float
    created_at: datetime

    class Config:
        from_attributes = True
