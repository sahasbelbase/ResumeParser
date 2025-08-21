import pandas as pd
import json
import os

# --- CONFIGURATION ---
# This script assumes 'skills.xlsx' is in the same directory.
INPUT_EXCEL_PATH = 'skills.xlsx'

# This defines where the clean JSON file will be saved.
# It's set up to place it correctly inside your backend's parser directory.
OUTPUT_JSON_PATH = os.path.join('..', 'backend', 'parser', 'data', 'skills.json')

# This is the name of the column in your Excel file that contains the skill names.
# Based on your image, it is 'Element Name'.
SKILL_COLUMN_NAME = 'Element Name'

def clean_and_generate_skills_json():
    """
    Reads the O*NET skills Excel file, extracts unique skills from the
    specified column, cleans them, and saves them to a JSON file for the
    main application to use.
    """
    print("--- Starting Skill Preprocessing ---")

    # --- 1. Read the Excel File ---
    print(f"Reading skills from: {INPUT_EXCEL_PATH}")
    try:
        df = pd.read_excel(INPUT_EXCEL_PATH)
    except FileNotFoundError:
        print(f"\n[ERROR] File not found: '{INPUT_EXCEL_PATH}'")
        print("Please make sure your Excel file is named correctly and is in the 'scripts/' directory.")
        return

    # --- 2. Verify the Column Exists ---
    if SKILL_COLUMN_NAME not in df.columns:
        print(f"\n[ERROR] Column not found: '{SKILL_COLUMN_NAME}'")
        print(f"The Excel file contains these columns: {df.columns.tolist()}")
        print("Please update the SKILL_COLUMN_NAME variable in this script.")
        return

    # --- 3. Extract, Clean, and Unify the Skills ---
    # .dropna() -> Removes any empty cells
    # .unique() -> Gets only the unique skill names, removing all duplicates
    unique_skills = df[SKILL_COLUMN_NAME].dropna().unique()

    # Convert every skill to lowercase and strip leading/trailing whitespace
    # This is critical for accurate matching in the resume parser.
    # The 'sorted()' function is used to keep the list in a consistent order.
    cleaned_skills = sorted([str(skill).lower().strip() for skill in unique_skills])



    # --- 4. Save the Cleaned List to a JSON File ---
    # Ensure the output directory (e.g., backend/parser/data) exists
    output_dir = os.path.dirname(OUTPUT_JSON_PATH)
    os.makedirs(output_dir, exist_ok=True)

    # Write the Python list to the JSON file
    with open(OUTPUT_JSON_PATH, 'w') as f:
        # indent=2 makes the JSON file nicely formatted and human-readable
        json.dump(cleaned_skills, f, indent=2)





# This makes the script runnable from the command line
if __name__ == "__main__":
    clean_and_generate_skills_json()