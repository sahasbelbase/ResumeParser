import re
from transformers import pipeline

# --- Load the AI Model (do this once when the app starts) ---
print("Loading Text Enhancement model (t5-base)...")
enhancer_pipeline = pipeline(
    "text2text-generation",
    model="t5-base",
    max_length=1024,
)
print("Enhancement model loaded.")


def clean_description_with_regex(description: str) -> str:
    """
    (The Cleaner) - Fast, rule-based text cleaning.
    """
    if not description:
        return ""
    # Replace various bullet point markers with a standard one ('• ')
    description = re.sub(r'^\s*[-*▪▫]\s*', '• ', description, flags=re.MULTILINE)
    # Ensure there's a newline before each bullet point for consistent formatting
    description = re.sub(r'(?<=\w)\s*(•\s)', r'\n\1', description)
    # Remove leading/trailing whitespace from each line and join them back
    lines = [line.strip() for line in description.split('\n') if line.strip()]
    return "\n".join(lines)


def enhance_description_with_ai(raw_text: str) -> str:
    """
    (The Enhancer) - Slower, AI-based grammar correction and rewriting.
    """
    if not raw_text or not raw_text.strip():
        return ""

    prompt = f"""
    Correct the grammar and rewrite the following professional experience as a concise list of bullet points.
    Each bullet point should start with a dash (-).

    Original Text:
    "{raw_text}"

    Cleaned Bullet Points:
    """
    try:
        result = enhancer_pipeline(prompt)
        cleaned_text = result[0]['generated_text']
        return cleaned_text.strip()
    except Exception as e:
        print(f"Error during AI text enhancement: {e}")
        # Fallback to the raw text if the model fails
        return raw_text