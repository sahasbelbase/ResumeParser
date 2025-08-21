from pydantic import BaseModel, Field
from typing import List, Optional, Dict

# --- Nested Models for Structured Data ---
class ContactInfo(BaseModel):
    emails: List[str] = Field(default_factory=list, description="Extracted email addresses")
    phones: List[str] = Field(default_factory=list, description="Extracted phone numbers")
    address: Optional[str] = Field(None, description="A single string representing the address")

class EducationItem(BaseModel):
    institution: Optional[str] = Field(None, description="Name of the university or college")
    degree: Optional[str] = Field(None, description="Degree or area of study")
    date_range: Optional[str] = Field(None, description="Graduation date or period of study")
    description: Optional[str] = Field(None, description="Additional details like honors, awards, GPA, relevant coursework, etc.")

class ExperienceItem(BaseModel):
    company: Optional[str] = Field(None, description="Name of the company")
    job_title: Optional[str] = Field(None, description="Job title or role")
    duration: Optional[str] = Field(None, description="Employment duration")
    description: Optional[str] = Field(None, description="Bulleted list or paragraph of responsibilities")

class DictionaryCheck(BaseModel):
    found_words: int = Field(description="Count of words found in the English dictionary")
    unknown_words: int = Field(description="Count of words not in the dictionary (e.g., names, tech, typos)")
    unknown_words_sample: List[str] = Field(description="A sample of the first 20 unknown words")

# --- Main API Response Model ---
class ParsedResume(BaseModel):
    """The final structured data from the parsed resume."""
    name: Optional[str] = Field(None, description="The full name of the candidate")
    contact_info: ContactInfo
    skills: List[str] = Field(default_factory=list, description="Flat list of all extracted skills")
    education: List[EducationItem] = Field(default_factory=list)
    experience: List[ExperienceItem] = Field(default_factory=list)
    dictionary_check: DictionaryCheck
    lemmatized_text: str = Field(description="The full resume text after lemmatization")
    categorized_skills: Dict[str, List[str]] = Field(default_factory=dict, description="Skills grouped by category from the taxonomy")

# --- NEW: Models for Matching ---
class JobDescription(BaseModel):
    text: str = Field(description="The full text of the job description")

class MatchRequest(BaseModel):
    resume: ParsedResume
    job_description: JobDescription

class MatchScore(BaseModel):
    overall_score: float = Field(description="A percentage score from 0 to 100")
    skills_match: Dict = Field(description="Details on which skills matched")

class CandidateToSave(BaseModel):
    first_name: str
    last_name: str
    address1: str
    address2: str
    city: str
    state: str
    zip_code: str
    phone: str
    email: str
    skills: List[str]