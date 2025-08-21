from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import pyodbc
import os

# Import our new modules and models
from parser.extractor import parse_resume_file
from parser.models import ParsedResume, CandidateToSave, MatchRequest, MatchScore
from matcher import calculate_match_score

app = FastAPI(
    title="Intelligent Resume Parser & Matcher API",
    description="Parse resumes, extract structured data, and match them against job descriptions.",
    version="3.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"],
)

# --- Database Configuration ---
SERVER = os.getenv('DB_SERVER', 'SAHAS\\SQLEXPRESS')
DATABASE = os.getenv('DB_NAME', 'ResumeParser')
connection_string = (
    f"DRIVER={{ODBC Driver 17 for SQL Server}};"
    f"SERVER={SERVER};"
    f"DATABASE={DATABASE};"
    f"Trusted_Connection=yes;"
)

# --- API Endpoints ---

@app.post("/parse-resume/", response_model=ParsedResume, tags=["1. Parsing"])
async def process_resume(file: UploadFile = File(...)):
    """Upload a resume file (PDF or DOCX) to get back structured data."""
    if not (file.filename.endswith(".pdf") or file.filename.endswith(".docx")):
        raise HTTPException(status_code=400, detail="Invalid file type.")
    try:
        file_contents = await file.read()
        return parse_resume_file(file_contents, file.filename)
    except Exception as e:
        # It's good practice to log the error here
        print(f"Error parsing file: {e}")
        raise HTTPException(status_code=500, detail=f"Error parsing file: {e}")


@app.post("/match-resume-job/", response_model=MatchScore, tags=["2. Matching"])
async def match_resume_to_job(request: MatchRequest):
    """Calculates a match score between a parsed resume and a job description."""
    try:
        return calculate_match_score(request)
    except Exception as e:
        # Log error
        print(f"Error during matching: {e}")
        raise HTTPException(status_code=500, detail=f"Error during matching process: {e}")


@app.post("/save-candidate/", tags=["3. Database"])
async def save_candidate_data(data: CandidateToSave):
    """Saves the candidate's edited data to the SQL Server database."""
    try:
        with pyodbc.connect(connection_string) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO Candidates (FirstName, LastName, Address1, Address2, City, State, ZipCode, Phone, Email, Skills)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                data.first_name, data.last_name, data.address1, data.address2,
                data.city, data.state, data.zip_code, data.phone, data.email,
                ", ".join(data.skills)
            ))
            conn.commit()
        return {"message": "Candidate data saved successfully."}
    except pyodbc.Error as ex:
        sqlstate = ex.args[0]
        raise HTTPException(status_code=500, detail=f"Database error: {sqlstate} - {ex}")


@app.get("/", tags=["Root"])
def read_root():
    return {"message": "Welcome to the Resume Parser & Matcher API. Go to /docs for details."}