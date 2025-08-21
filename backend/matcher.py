from sentence_transformers import SentenceTransformer, util
from parser.models import MatchRequest, MatchScore # Import models from your parser directory

# --- Load the Semantic Search Model ---
# This model is excellent for understanding the meaning of sentences.
print("Loading Semantic Matching model (all-MiniLM-L6-v2)...")
match_model = SentenceTransformer('all-MiniLM-L6-v2')
print("Matching model loaded.")

def calculate_match_score(request: MatchRequest) -> MatchScore:
    """Calculates the match score between a resume and a job description."""
    
    resume_data = request.resume
    job_text = request.job_description.text

    if not resume_data.skills:
        return MatchScore(overall_score=0.0, skills_match={"matched": [], "unmatched": []})

    # 1. Encode both the job description and the resume skills
    job_embedding = match_model.encode(job_text, convert_to_tensor=True)
    skill_embeddings = match_model.encode(resume_data.skills, convert_to_tensor=True)

    # 2. Calculate Cosine Similarity
    similarities = util.pytorch_cos_sim(job_embedding, skill_embeddings)[0].cpu().numpy()

    # 3. Analyze the results
    matched_skills = []
    unmatched_skills = []
    
    # A threshold to decide if a skill is relevant. Can be tuned.
    MATCH_THRESHOLD = 0.2 
    
    for i, skill in enumerate(resume_data.skills):
        if similarities[i] > MATCH_THRESHOLD:
            matched_skills.append(skill)
        else:
            unmatched_skills.append(skill)
            
    # 4. Calculate the final score
    overall_score = (len(matched_skills) / len(resume_data.skills)) * 100 if resume_data.skills else 0.0
        
    return MatchScore(
        overall_score=round(overall_score, 2),
        skills_match={
            "matched_skills": matched_skills,
            "unmatched_skills": unmatched_skills,
            "match_count": len(matched_skills),
            "total_resume_skills": len(resume_data.skills)
        }
    )