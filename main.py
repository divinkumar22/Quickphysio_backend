"""
FastAPI main application
"""
from fastapi import FastAPI, HTTPException, status, UploadFile, File, Form, Query, Request, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from database import connect_to_mongo, close_mongo_connection
from models import (
    PatientCreate, PatientUpdate, PatientResponse,
    DoctorCreate, DoctorUpdate, DoctorResponse,
    AssignmentCreate, AssignmentResponse,
    InquiryCreate, InquiryUpdate, InquiryResponse,
    AddCallNoteRequest, ConvertToPatientRequest,
    VisitCreate, VisitUpdate, VisitResponse,
    NotificationRegister, NotificationResponse,
    SendOTPRequest, VerifyOTPRequest, LoginResponse,
    DoctorLoginRequest, DoctorLoginResponse,
    CheckPatientRequest, CheckPatientResponse,
    SaveCallLogRequest, CallLogResponse
)
from services import patient_service, doctor_service, assignment_service, call_service, visit_service, call_log_service, s3_service
from typing import Optional, List
from datetime import datetime, timedelta
import os
import shutil
from pathlib import Path
import random
import secrets
import bcrypt

app = FastAPI(title="QuickPhysio API", version="1.0.0")

# Create uploads directory if it doesn't exist
UPLOAD_DIR = Path("uploads/degrees")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# Serve uploaded files
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

# CORS middleware for React frontend and Mobile apps
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:3001",
        "http://localhost:3003",
        "http://192.168.31.193:8000",  # Backend URL
        "exp://192.168.31.193:19000",  # Expo development URL
        "exp://192.168.31.193:8081",  # Expo patient app
        "exp://192.168.31.193:8082",  # Expo doctor app
        "exp://localhost:19000",
        "*",  # Allow all origins for mobile apps
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup_event():
    """Connect to MongoDB on startup"""
    connect_to_mongo()


@app.on_event("shutdown")
async def shutdown_event():
    """Close MongoDB connection on shutdown"""
    close_mongo_connection()


# ==================== AUTHENTICATION ENDPOINTS ====================

# In-memory OTP storage (production mein Redis use karo)
otp_storage = {}

@app.post("/api/auth/send-otp")
async def send_otp(request: SendOTPRequest):
    """Send OTP to mobile number"""
    try:
        from database import get_database
        db = get_database()
        if db is None:
            raise Exception("Database not connected")
        
        # Check if patient exists with this mobile
        patient = db.patients.find_one({"mobile": request.mobile})
        if not patient:
            raise HTTPException(
                status_code=404, 
                detail="Patient not found with this mobile number"
            )
        
        # Generate 4-digit OTP
        otp = str(random.randint(1000, 9999))
        
        # Store OTP with expiry (5 minutes)
        otp_storage[request.mobile] = {
            "otp": otp,
            "expires_at": datetime.now() + timedelta(minutes=5),
            "patient_id": str(patient["_id"])
        }
        
        # Development: Print OTP to console (production mein SMS send karo)
        print(f"🔐 OTP for {request.mobile}: {otp}")
        
        return {
            "message": "OTP sent successfully",
            "otp": otp  # Development ke liye - production mein remove karo
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/auth/verify-otp", response_model=LoginResponse)
async def verify_otp(request: VerifyOTPRequest):
    """Verify OTP and login patient"""
    try:
        from database import get_database
        db = get_database()
        if db is None:
            raise Exception("Database not connected")
        
        # Check if OTP exists
        otp_data = otp_storage.get(request.mobile)
        if not otp_data:
            raise HTTPException(status_code=400, detail="OTP not found. Please request a new OTP.")
        
        # Check if OTP expired
        if datetime.now() > otp_data["expires_at"]:
            del otp_storage[request.mobile]
            raise HTTPException(status_code=400, detail="OTP expired. Please request a new OTP.")
        
        # Verify OTP
        if otp_data["otp"] != request.otp:
            raise HTTPException(status_code=400, detail="Invalid OTP")
        
        # Get patient data
        patient_id = otp_data["patient_id"]
        patient = patient_service.get_patient_by_id(patient_id)
        if not patient:
            raise HTTPException(status_code=404, detail="Patient not found")
        
        # Generate auth token (simple token for now)
        token = secrets.token_urlsafe(32)
        
        # Store token in database (optional)
        db.auth_tokens.update_one(
            {"patient_id": patient_id},
            {"$set": {"token": token, "created_at": datetime.now()}},
            upsert=True
        )
        
        # Remove OTP after successful verification
        del otp_storage[request.mobile]
        
        return LoginResponse(
            patient_id=patient_id,
            token=token,
            patient=patient
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/auth/doctor/login", response_model=DoctorLoginResponse)
async def doctor_login(request: DoctorLoginRequest):
    """Doctor login with email and password"""
    try:
        from database import get_database
        db = get_database()
        if db is None:
            raise Exception("Database not connected")
        
        # Find doctor by email
        doctor = db.doctors.find_one({"email": request.email})
        if not doctor:
            raise HTTPException(status_code=404, detail="Doctor not found with this email")
        
        # Check if password is set
        if "password" not in doctor or not doctor["password"]:
            raise HTTPException(status_code=400, detail="Password not set. Please contact admin.")
        
        # Verify password
        if not bcrypt.checkpw(request.password.encode('utf-8'), doctor["password"].encode('utf-8')):
            raise HTTPException(status_code=401, detail="Invalid email or password")
        
        # Get doctor data
        doctor_id = str(doctor["_id"])
        doctor_data = doctor_service.get_doctor_by_id(doctor_id)
        if not doctor_data:
            raise HTTPException(status_code=404, detail="Doctor not found")
        
        # Generate auth token
        token = secrets.token_urlsafe(32)
        
        # Store token in database
        db.auth_tokens.update_one(
            {"doctor_id": doctor_id},
            {"$set": {"token": token, "created_at": datetime.now()}},
            upsert=True
        )
        
        return DoctorLoginResponse(
            doctor_id=doctor_id,
            token=token,
            doctor=doctor_data
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


# ==================== PATIENT ENDPOINTS ====================

@app.get("/api/patients", response_model=List[PatientResponse])
async def get_all_patients():
    """Get all patients"""
    try:
        patients = patient_service.get_all_patients()
        return patients
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/patients/{patient_id}", response_model=PatientResponse)
async def get_patient(patient_id: str):
    """Get patient by ID"""
    patient = patient_service.get_patient_by_id(patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    return patient


@app.post("/api/patients", response_model=PatientResponse, status_code=status.HTTP_201_CREATED)
async def create_patient(patient_data: PatientCreate):
    """Create a new patient"""
    try:
        patient = patient_service.create_patient(patient_data)
        return patient
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.put("/api/patients/{patient_id}", response_model=PatientResponse)
async def update_patient(patient_id: str, patient_data: PatientUpdate):
    """Update patient"""
    try:
        patient = patient_service.update_patient(patient_id, patient_data)
        if not patient:
            raise HTTPException(status_code=404, detail="Patient not found")
        return patient
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.delete("/api/patients/{patient_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_patient(patient_id: str):
    """Delete patient"""
    success = patient_service.delete_patient(patient_id)
    if not success:
        raise HTTPException(status_code=404, detail="Patient not found")


# ==================== DOCTOR ENDPOINTS ====================

@app.get("/api/doctors", response_model=List[DoctorResponse])
async def get_all_doctors(location: Optional[str] = Query(None)):
    """Get all doctors, optionally filtered by service location"""
    try:
        doctors = doctor_service.get_all_doctors()
        if location:
            doctors = [d for d in doctors if location in d.get("service_locations", []) or d.get("location") == location]
        return doctors
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/doctors/{doctor_id}", response_model=DoctorResponse)
async def get_doctor(doctor_id: str):
    """Get doctor by ID"""
    doctor = doctor_service.get_doctor_by_id(doctor_id)
    if not doctor:
        raise HTTPException(status_code=404, detail="Doctor not found")
    return doctor


@app.get("/api/doctors/{doctor_id}/patients", response_model=List[PatientResponse])
async def get_doctor_patients(doctor_id: str):
    """Get all patients assigned to a doctor"""
    try:
        patients = patient_service.get_patients_by_doctor(doctor_id)
        return patients
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/doctors", response_model=DoctorResponse, status_code=status.HTTP_201_CREATED)
async def create_doctor(
    name: str = Form(...),
    mobile: str = Form(None),
    email: str = Form(None),
    password: str = Form(None),
    qualifications: str = Form(...),
    service_locations: str = Form(...),
    address: str = Form(None),
    degree_pdfs: list[UploadFile] = File([])
):
    """Create a new doctor with structured qualifications"""
    try:
        import json
        from models import QualificationItem
        
        # Parse qualifications JSON
        try:
            qual_data = json.loads(qualifications)
            if not isinstance(qual_data, list):
                raise ValueError("Qualifications must be a list")
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Invalid qualifications format: {str(e)}")
        
        # Parse service locations
        try:
            locations_data = json.loads(service_locations)
            if not isinstance(locations_data, list):
                raise ValueError("Service locations must be a list")
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Invalid service locations format: {str(e)}")
        
        # Process qualifications with PDFs
        qual_list = []
        for idx, qual in enumerate(qual_data):
            pdf_path = None
            if idx < len(degree_pdfs) and degree_pdfs[idx]:
                pdf_file = degree_pdfs[idx]
                # Save PDF
                filename = f"{name.replace(' ', '_').lower()}_{qual.get('field', '').lower()}_{idx}_{pdf_file.filename}"
                file_path = UPLOAD_DIR / filename
                with open(file_path, "wb") as buffer:
                    shutil.copyfileobj(pdf_file.file, buffer)
                pdf_path = f"uploads/degrees/{filename}"
            
            qual_item = QualificationItem(
                degree_type=qual.get("degree_type", ""),
                field=qual.get("field", ""),
                college_name=qual.get("college_name", ""),
                passout_date=qual.get("passout_date", ""),
                degree_pdf_path=pdf_path
            )
            qual_list.append(qual_item)
        
        # Hash password if provided
        hashed_password = None
        if password:
            hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        
        doctor_data = DoctorCreate(
            name=name,
            mobile=mobile,
            email=email,
            password=hashed_password,
            qualifications=qual_list,
            service_locations=locations_data,
            address=address
        )
        
        doctor = doctor_service.create_doctor(doctor_data)
        return doctor
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.put("/api/doctors/{doctor_id}", response_model=DoctorResponse)
async def update_doctor(
    doctor_id: str,
    name: str = Form(None),
    mobile: str = Form(None),
    email: str = Form(None),
    password: str = Form(None),
    qualifications: str = Form(None),
    service_locations: str = Form(None),
    address: str = Form(None),
    degree_pdfs: list[UploadFile] = File([])
):
    """Update doctor with structured qualifications"""
    try:
        import json
        from models import QualificationItem
        
        update_data = {}
        if name is not None:
            update_data["name"] = name
        if qualifications is not None and qualifications.strip():
            try:
                qual_data = json.loads(qualifications)
                if not isinstance(qual_data, list):
                    raise ValueError("Qualifications must be a list")
            except Exception as e:
                raise HTTPException(status_code=400, detail=f"Invalid qualifications format: {str(e)}")
            
            # Process qualifications with PDFs
            qual_list = []
            for idx, qual in enumerate(qual_data):
                pdf_path = qual.get('degree_pdf_path')  # Keep existing if not updating
                if idx < len(degree_pdfs) and degree_pdfs[idx]:
                    pdf_file = degree_pdfs[idx]
                    # Save PDF
                    filename = f"{name.replace(' ', '_').lower()}_{qual.get('field', '').lower()}_{idx}_{pdf_file.filename}"
                    file_path = UPLOAD_DIR / filename
                    with open(file_path, "wb") as buffer:
                        shutil.copyfileobj(pdf_file.file, buffer)
                    pdf_path = f"uploads/degrees/{filename}"
                
                qual_item = QualificationItem(
                    degree_type=qual.get("degree_type", ""),
                    field=qual.get("field", ""),
                    college_name=qual.get("college_name", ""),
                    passout_date=qual.get("passout_date", ""),
                    degree_pdf_path=pdf_path
                )
                qual_list.append(qual_item)
            
            update_data["qualifications"] = qual_list
        
        if service_locations is not None and service_locations.strip():
            try:
                locations_data = json.loads(service_locations)
                if not isinstance(locations_data, list):
                    raise ValueError("Service locations must be a list")
                update_data["service_locations"] = locations_data
            except Exception as e:
                raise HTTPException(status_code=400, detail=f"Invalid service locations format: {str(e)}")
        
        if mobile is not None:
            update_data["mobile"] = mobile
        if email is not None:
            update_data["email"] = email
        if address is not None:
            update_data["address"] = address
        if password is not None and password.strip():
            # Hash password
            hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
            update_data["password"] = hashed_password
        
        doctor_update = DoctorUpdate(**update_data)
        doctor = doctor_service.update_doctor(doctor_id, doctor_update)
        if not doctor:
            raise HTTPException(status_code=404, detail="Doctor not found")
        return doctor
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.delete("/api/doctors/{doctor_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_doctor(doctor_id: str):
    """Delete doctor"""
    success = doctor_service.delete_doctor(doctor_id)
    if not success:
        raise HTTPException(status_code=404, detail="Doctor not found")


# ==================== ASSIGNMENT ENDPOINTS ====================

@app.get("/api/assignments", response_model=List[AssignmentResponse])
async def get_all_assignments():
    """Get all assignments"""
    try:
        assignments = assignment_service.get_all_assignments()
        return assignments
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/assignments", response_model=AssignmentResponse, status_code=status.HTTP_201_CREATED)
async def create_assignment(assignment_data: AssignmentCreate):
    """Create a new assignment"""
    try:
        assignment = assignment_service.create_assignment(assignment_data)
        if not assignment:
            raise HTTPException(status_code=400, detail="Invalid patient or doctor ID")
        return assignment
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.delete("/api/assignments/{assignment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_assignment(assignment_id: str):
    """Delete assignment"""
    success = assignment_service.delete_assignment(assignment_id)
    if not success:
        raise HTTPException(status_code=404, detail="Assignment not found")


# ==================== CALL MANAGEMENT ENDPOINTS ====================

@app.post("/api/inquiries", response_model=InquiryResponse, status_code=status.HTTP_201_CREATED)
async def create_inquiry(inquiry_data: InquiryCreate):
    """Create a new patient inquiry"""
    try:
        inquiry = call_service.create_inquiry(inquiry_data)
        return inquiry
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/inquiries", response_model=List[InquiryResponse])
async def get_all_inquiries(status: Optional[str] = Query(None)):
    """Get all inquiries, optionally filtered by status"""
    try:
        inquiries = call_service.get_all_inquiries(status)
        return inquiries
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/inquiries/follow-up-due", response_model=List[InquiryResponse])
async def get_follow_up_due():
    """Get inquiries with follow-up due today"""
    try:
        inquiries = call_service.get_follow_up_due_today()
        return inquiries
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/inquiries/{inquiry_id}", response_model=InquiryResponse)
async def get_inquiry(inquiry_id: str):
    """Get inquiry by ID"""
    inquiry = call_service.get_inquiry_by_id(inquiry_id)
    if not inquiry:
        raise HTTPException(status_code=404, detail="Inquiry not found")
    return inquiry


@app.put("/api/inquiries/{inquiry_id}", response_model=InquiryResponse)
async def update_inquiry(inquiry_id: str, inquiry_data: InquiryUpdate):
    """Update inquiry"""
    try:
        inquiry = call_service.update_inquiry(inquiry_id, inquiry_data)
        if not inquiry:
            raise HTTPException(status_code=404, detail="Inquiry not found")
        return inquiry
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/inquiries/{inquiry_id}/call-note")
async def add_call_note(inquiry_id: str, note_data: AddCallNoteRequest):
    """Add a call note to an inquiry"""
    try:
        note_data.inquiry_id = inquiry_id
        inquiry = call_service.add_call_note(note_data)
        if not inquiry:
            raise HTTPException(status_code=404, detail="Inquiry not found")
        return inquiry
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/inquiries/{inquiry_id}/convert", response_model=PatientResponse)
async def convert_to_patient(inquiry_id: str, patient_data: ConvertToPatientRequest):
    """Convert an inquiry to a patient"""
    try:
        patient_data.inquiry_id = inquiry_id
        patient_dict = patient_data.model_dump()
        patient = call_service.convert_to_patient(inquiry_id, patient_dict)
        if not patient:
            raise HTTPException(status_code=404, detail="Inquiry not found")
        return patient
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/inquiries/{inquiry_id}/reject", response_model=InquiryResponse)
async def reject_inquiry(inquiry_id: str):
    """Mark an inquiry as rejected"""
    try:
        inquiry = call_service.reject_inquiry(inquiry_id)
        if not inquiry:
            raise HTTPException(status_code=404, detail="Inquiry not found")
        return inquiry
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.delete("/api/inquiries/{inquiry_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_inquiry(inquiry_id: str):
    """Delete inquiry"""
    success = call_service.delete_inquiry(inquiry_id)
    if not success:
        raise HTTPException(status_code=404, detail="Inquiry not found")


# ==================== VISIT ENDPOINTS (Mobile Apps) ====================

@app.post("/api/visits", response_model=VisitResponse, status_code=status.HTTP_201_CREATED)
async def create_visit(visit_data: VisitCreate):
    """Create a new visit"""
    try:
        visit = visit_service.create_visit(visit_data)
        if not visit:
            raise HTTPException(status_code=400, detail="Invalid patient or doctor ID")
        return visit
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/visits/patient/{patient_id}", response_model=List[VisitResponse])
async def get_patient_visits(patient_id: str):
    """Get all visits for a patient"""
    try:
        visits = visit_service.get_visits_by_patient(patient_id)
        return visits
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/visits/doctor/{doctor_id}", response_model=List[VisitResponse])
async def get_doctor_visits(doctor_id: str):
    """Get all visits for a doctor"""
    try:
        visits = visit_service.get_visits_by_doctor(doctor_id)
        return visits
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/visits/doctor/{doctor_id}/today", response_model=List[VisitResponse])
async def get_today_visits(doctor_id: str):
    """Get today's visits for a doctor"""
    try:
        visits = visit_service.get_today_visits_by_doctor(doctor_id)
        return visits
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/visits/{visit_id}", response_model=VisitResponse)
async def get_visit(visit_id: str):
    """Get visit by ID"""
    visit = visit_service.get_visit_by_id(visit_id)
    if not visit:
        raise HTTPException(status_code=404, detail="Visit not found")
    return visit


@app.put("/api/visits/{visit_id}", response_model=VisitResponse)
async def update_visit(visit_id: str, visit_data: VisitUpdate):
    """Update visit"""
    try:
        visit = visit_service.update_visit(visit_id, visit_data)
        if not visit:
            raise HTTPException(status_code=404, detail="Visit not found")
        return visit
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/visits/{visit_id}/checkin", response_model=VisitResponse)
async def check_in_visit(visit_id: str, request: Request):
    """Check in for a visit"""
    try:
        # Handle both JSON and Form data
        content_type = request.headers.get("content-type", "")
        
        if "application/json" in content_type:
            # JSON body
            body = await request.json()
            location = body.get("location", "Current Location")
        else:
            # Form data
            form_data = await request.form()
            location = form_data.get("location", "Current Location")
        
        if not location:
            location = "Current Location"
            
        visit = visit_service.check_in_visit(visit_id, location)
        if not visit:
            raise HTTPException(status_code=404, detail="Visit not found")
        return visit
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/visits/{visit_id}/checkout", response_model=VisitResponse)
async def check_out_visit(
    visit_id: str,
    notes: str = Form(...),
    location: str = Form(None),
    photos: List[UploadFile] = File([])
):
    """Check out from a visit"""
    try:
        photo_paths = []
        for photo in photos:
            filename = f"visit_{visit_id}_{datetime.now().timestamp()}_{photo.filename}"
            file_path = Path("uploads/visits") / filename
            file_path.parent.mkdir(parents=True, exist_ok=True)
            with open(file_path, "wb") as buffer:
                shutil.copyfileobj(photo.file, buffer)
            photo_paths.append(f"uploads/visits/{filename}")
        
        visit = visit_service.check_out_visit(visit_id, notes, photo_paths, location)
        if not visit:
            raise HTTPException(status_code=404, detail="Visit not found")
        return visit
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/patients/{patient_id}/progress")
async def get_patient_progress(patient_id: str):
    """Get patient progress statistics"""
    try:
        progress = visit_service.get_patient_progress(patient_id)
        return progress
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== CALL RECORDING ENDPOINTS ====================

@app.post("/api/calls/check-patient", response_model=CheckPatientResponse)
async def check_patient(request: CheckPatientRequest):
    """Check if phone number belongs to a patient assigned to the doctor"""
    try:
        result = call_log_service.check_patient_by_phone(
            request.phone_number,
            request.doctor_id
        )
        return CheckPatientResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/calls/upload-recording")
async def upload_call_recording(
    file: UploadFile = File(...),
    session_id: str = Form(...),
    doctor_id: str = Form(...)
):
    """Upload call recording file to S3"""
    try:
        # Save file temporarily
        temp_dir = Path("uploads/temp")
        temp_dir.mkdir(parents=True, exist_ok=True)
        temp_file_path = temp_dir / f"{session_id}_{datetime.now().timestamp()}.mp3"
        
        with open(temp_file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        # Upload to S3
        s3_url = s3_service.upload_call_recording(str(temp_file_path), session_id)
        
        # Delete temp file
        if temp_file_path.exists():
            temp_file_path.unlink()
        
        if not s3_url:
            raise HTTPException(status_code=500, detail="Failed to upload to S3")
        
        return {"recording_url": s3_url, "session_id": session_id}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/calls/save-log", response_model=CallLogResponse)
async def save_call_log(request: SaveCallLogRequest):
    """Save call log with recording URL"""
    try:
        log_data = {
            "doctor_id": request.doctor_id,
            "patient_id": request.patient_id,
            "phone_number": request.phone_number,
            "session_id": request.session_id,
            "recording_url": request.recording_url,
            "duration": request.duration
        }
        
        call_log = call_log_service.save_call_log(log_data)
        if not call_log:
            raise HTTPException(status_code=500, detail="Failed to save call log")
        
        return CallLogResponse(**call_log)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/calls/logs/doctor/{doctor_id}", response_model=List[CallLogResponse])
async def get_doctor_call_logs(doctor_id: str, limit: int = Query(50, le=100)):
    """Get call logs for a doctor"""
    try:
        logs = call_log_service.get_call_logs_by_doctor(doctor_id, limit)
        return [CallLogResponse(**log) for log in logs]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/calls/logs/patient/{patient_id}", response_model=List[CallLogResponse])
async def get_patient_call_logs(patient_id: str, limit: int = Query(50, le=100)):
    """Get call logs for a patient"""
    try:
        logs = call_log_service.get_call_logs_by_patient(patient_id, limit)
        return [CallLogResponse(**log) for log in logs]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== NOTIFICATION ENDPOINTS ====================

@app.post("/api/notifications/register")
async def register_notification_token(data: NotificationRegister):
    """Register push notification token"""
    try:
        from database import get_database
        db = get_database()
        if db is None:
            raise Exception("Database not connected")
        
        # Store token in database
        token_data = {
            "token": data.token,
            "user_type": data.user_type,
            "user_id": data.user_id,
            "created_at": datetime.now()
        }
        
        # Update or insert token
        db.notification_tokens.update_one(
            {"user_id": data.user_id, "user_type": data.user_type},
            {"$set": token_data},
            upsert=True
        )
        
        return {"message": "Token registered successfully"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/notifications/{user_id}", response_model=List[NotificationResponse])
async def get_notifications(user_id: str):
    """Get notifications for a user"""
    try:
        from database import get_database
        db = get_database()
        if db is None:
            return []
        
        notifications = list(db.notifications.find({"user_id": user_id}).sort("created_at", -1).limit(50))
        for notif in notifications:
            notif["id"] = str(notif["_id"])
            del notif["_id"]
        
        return notifications
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.put("/api/notifications/{notification_id}/read")
async def mark_notification_read(notification_id: str):
    """Mark notification as read"""
    try:
        from database import get_database
        from bson import ObjectId
        db = get_database()
        if db is None:
            raise Exception("Database not connected")
        
        db.notifications.update_one(
            {"_id": ObjectId(notification_id)},
            {"$set": {"read": True}}
        )
        
        return {"message": "Notification marked as read"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
