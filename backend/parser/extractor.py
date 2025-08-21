import io
import re
import spacy
import docx
import fitz
import json
import os

# OCR & NLP Dependencies
import pytesseract
from PIL import Image
from transformers import pipeline
from thefuzz import process, fuzz
from nltk.corpus import words

# Local Module Imports
from .models import ParsedResume, ContactInfo, DictionaryCheck, EducationItem, ExperienceItem
from .enhancer import clean_description_with_regex

# --- OCR CONFIGURATION ---
# On Windows, you might need to specify the path to the Tesseract executable.
# pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

# --- STARTUP: MODEL & DATA LOADING ---
print("STARTUP: Loading NER model...")
ner_pipeline = pipeline("ner", model="Jean-Baptiste/roberta-large-ner-english", grouped_entities=True)
print("STARTUP: Loading spaCy model...")
nlp_sm = spacy.load("en_core_web_sm")
print("STARTUP: All models loaded successfully.")

try:
    ENGLISH_WORDS = set(words.words())
except LookupError:
    import nltk
    nltk.download('words')
    ENGLISH_WORDS = set(words.words())

def load_json_file(file_path: str, fallback: any):
    try:
        with open(file_path, 'r', encoding='utf-8') as f: return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError): return fallback

current_dir = os.path.dirname(os.path.abspath(__file__))
data_dir = os.path.join(current_dir, 'data')
KNOWN_JOB_TITLES = load_json_file(os.path.join(data_dir, 'jobTitle.json'), [])
KNOWN_DEGREES = load_json_file(os.path.join(data_dir, 'education.json'), [])
ALL_KNOWN_SKILLS = load_json_file(os.path.join(data_dir, 'skills.json'), [])
SKILL_TAXONOMY = load_json_file(os.path.join(data_dir, 'skill_taxonomy.json'), {})

# --- HELPER: TEXT EXTRACTION ---
def read_text_from_file(file_contents: bytes, filename: str) -> str:
    text = ""
    if filename.endswith(".pdf"):
        try:
            with fitz.open(stream=file_contents, filetype="pdf") as pdf_doc:
                for page in pdf_doc:
                    page_text = page.get_text("text", flags=fitz.TEXTFLAGS_TEXT).strip()
                    if page_text: text += page_text + "\n"
                    else:
                        pix = page.get_pixmap(dpi=300); img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                        text += pytesseract.image_to_string(img) + "\n"
        except Exception as e: return f"PDF Read Error: {e}"
    elif filename.endswith(".docx"):
        try:
            doc = docx.Document(io.BytesIO(file_contents)); text = "\n".join([p.text for p in doc.paragraphs])
        except Exception as e: return f"DOCX Read Error: {e}"
    return text.replace('\ufffd', ' ').replace('\u2019', "'")

# --- FINAL PARSING ARCHITECTURE ---

def parse_experience_and_education(full_text: str, ner_results: list) -> tuple[list, list]:
    """
    The definitive parser. It finds all date ranges and then looks for the nearest
    company and job title, regardless of their order on the page, using a scoring system.
    """
    # STEP 1: Find all puzzle pieces (Dates, Orgs, Titles)
    date_pattern = r'\b((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec|Present|Current)[\w\s,./-]*\d{2,4}|\d{1,2}/\d{4})'
    
    potential_dates = [{'text': m.group(0).strip(), 'start': m.start(), 'end': m.end()} for m in re.finditer(date_pattern, full_text, re.IGNORECASE)]
    date_ranges = []
    i = 0
    while i < len(potential_dates):
        start_date = potential_dates[i]
        if i + 1 < len(potential_dates) and (potential_dates[i+1]['start'] - start_date['end'] < 30):
             end_date = potential_dates[i+1]
             full_duration = full_text[start_date['start']:end_date['end']]
             date_ranges.append({'text': full_duration, 'start': start_date['start'], 'end': end_date['end']})
             i += 2
        else:
             date_ranges.append(start_date); i += 1
             
    orgs = [{'text': ent['word'], 'start': ent['start'], 'end': ent['end'], 'score': ent['score']} for ent in ner_results if ent['entity_group'] == 'ORG']
    titles = []
    if KNOWN_JOB_TITLES:
        title_matches = process.extract(full_text, KNOWN_JOB_TITLES, scorer=fuzz.partial_ratio)
        for title, score in title_matches:
            if score >= 90:
                for match in re.finditer(re.escape(title), full_text, re.IGNORECASE):
                    titles.append({'text': match.group(0), 'start': match.start(), 'end': match.end()})

    job_headers = []
    
    # STEP 2 & 3: Generate and score candidates for each date anchor
    for date_anchor in date_ranges:
        window_start = max(0, date_anchor['start'] - 250)
        window_end = date_anchor['end'] + 250

        org_candidates = [org for org in orgs if window_start <= org['start'] < window_end]
        title_candidates = [title for title in titles if window_start <= title['start'] < window_end]

        best_org = None
        best_title = None
        highest_score = -1

        # Find the best combination of org and title for this date
        for org in org_candidates:
            for title in title_candidates:
                # SCORING ENGINE
                score = 100
                # Proximity Score: smaller distance is better
                score -= abs(org['start'] - date_anchor['start']) / 5 # Normalize distance
                score -= abs(title['start'] - date_anchor['start']) / 5
                # NER Confidence Score
                score += (org.get('score', 0) * 20)
                
                if score > highest_score:
                    highest_score = score
                    best_org = org
                    best_title = title
        
        # Fallback if no pairs are found, just take the best single entity
        if not best_org and org_candidates: best_org = max(org_candidates, key=lambda x: x.get('score', 0))
        if not best_title and title_candidates: best_title = max(title_candidates, key=lambda x: len(x['text']))
            
        if best_org or best_title:
            job_headers.append({'date': date_anchor, 'org': best_org, 'title': best_title})

    # STEP 4: Assemble final items and descriptions
    experience_items = []
    education_items = []
    job_headers = sorted(job_headers, key=lambda x: x['date']['start'])

    for i, header in enumerate(job_headers):
        header_end = max(d['end'] for d in header.values() if d)
        next_header_start = job_headers[i + 1]['date']['start'] if i + 1 < len(job_headers) else len(full_text)
        description_text = full_text[header_end:next_header_start]

        is_education = False
        if header['org'] and any(kw in header['org']['text'].lower() for kw in ['university', 'college', 'school']): is_education = True
        if header['title'] and header['title']['text'].lower() in [d.lower() for d in KNOWN_DEGREES]: is_education = True
        
        if is_education:
            education_items.append(EducationItem(
                institution=header['org']['text'] if header['org'] else None,
                degree=header['title']['text'] if header['title'] else None,
                duration=header['date']['text'],
                description=clean_description_with_regex(description_text)))
        else:
            experience_items.append(ExperienceItem(
                company=header['org']['text'] if header['org'] else None,
                job_title=header['title']['text'] if header['title'] else None,
                duration=header['date']['text'],
                description=clean_description_with_regex(description_text)))

    return experience_items, education_items


def extract_skills(text: str) -> list:
    doc = nlp_sm(text)
    extracted_skills = set()
    for chunk in doc.noun_chunks:
        phrase = chunk.text.strip().lower()
        if not phrase or not ALL_KNOWN_SKILLS: continue
        match, score = process.extractOne(phrase, ALL_KNOWN_SKILLS, scorer=fuzz.token_set_ratio)
        if score > 85: extracted_skills.add(match)
    return sorted(list(extracted_skills))

# --- MAIN ORCHESTRATOR FUNCTION ---

def parse_resume_file(file_contents: bytes, filename: str) -> ParsedResume:
    text = read_text_from_file(file_contents, filename)
    if "Error" in text or not text.strip():
        return ParsedResume(
            name="File Reading Error", contact_info=ContactInfo(), skills=[], education=[], experience=[],
            dictionary_check=DictionaryCheck(found_words=0, unknown_words=0, unknown_words_sample=[]),
            lemmatized_text=text, categorized_skills={})

    ner_results = ner_pipeline(text)
    doc_sm = nlp_sm(text)
    
    experience, education = parse_experience_and_education(text, ner_results)

    name = next((ent['word'].strip() for ent in ner_results if ent['entity_group'] == 'PER'), "Name not found")
    emails = list(set(re.findall(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b", text)))
    phones = list(set(re.findall(r"\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}", text)))
    
    first_date_match = re.search(r'\b((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec|Present|Current)[\w\s,./-]*\d{2,4}|\d{1,2}/\d{4})', text, re.IGNORECASE)
    header_end_index = first_date_match.start() if first_date_match else 250
    
    address_locs = [ent['word'] for ent in ner_results if ent['entity_group'] == 'LOC' and ent['end'] <= header_end_index]
    address = ", ".join(list(dict.fromkeys(address_locs)))
    contact_info = ContactInfo(emails=emails, phones=phones, address=address)
    
    skills = extract_skills(text)
    categorized = {cat: sk for cat, sk in SKILL_TAXONOMY.items() if set(sk) & set(skills)}
    
    lemmatized_text = " ".join([token.lemma_ for token in doc_sm if not token.is_punct and not token.is_space])
    unknown_tokens = [t.text for t in doc_sm if t.is_alpha and not t.is_stop and t.text.lower() not in ENGLISH_WORDS]
    dictionary_check = DictionaryCheck(
        found_words=len([t for t in doc_sm if t.is_alpha and not t.is_stop and t.text.lower() in ENGLISH_WORDS]),
        unknown_words=len(unknown_tokens),
        unknown_words_sample=unknown_tokens[:20]
    )

    return ParsedResume(name=name, contact_info=contact_info, skills=skills, education=education,
                        experience=experience, dictionary_check=dictionary_check,
                        lemmatized_text=lemmatized_text, categorized_skills=categorized)