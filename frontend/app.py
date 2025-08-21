import streamlit as st
import requests
import os
import pandas as pd

# Configure the backend URL
BACKEND_URL = os.getenv('BACKEND_URL', 'http://localhost:8000')

st.set_page_config(layout="wide")
st.title("📄 Resume Parser")

# File uploader
uploaded_file = st.file_uploader("Upload Your Resume (PDF or DOCX)", type=["pdf", "docx"])

if uploaded_file:
    with st.spinner("Parsing resume... This may take a moment."):
        files = {"file": (uploaded_file.name, uploaded_file, uploaded_file.type)}
        try:
            response = requests.post(f"{BACKEND_URL}/parse-resume/", files=files)
            response.raise_for_status()
            result = response.json()

            st.success("Resume Parsed Successfully!")

            col1, col2 = st.columns(2)

            # ---------------- LEFT COLUMN ----------------
            with col1:
                st.subheader("📝 Extracted Information")
                
                with st.expander("Edit Candidate Details", expanded=True):
                    # --- FORM DEFINITION ---
                    with st.form("candidate_form"):
                        st.markdown("##### Basic Info")
                        name_parts = result.get('name', ' ').split()
                        first_name = st.text_input("First Name", value=name_parts[0] if name_parts else '')
                        last_name = st.text_input("Last Name", value=" ".join(name_parts[1:]) if len(name_parts) > 1 else '')
                        
                        st.markdown("##### Contact Info")
                        contact_info = result.get('contact_info', {})
                        
                        # Handle cases where email/phone lists can be empty from the backend
                        email_list = contact_info.get('emails', [])
                        phone_list = contact_info.get('phones', [])
                        
                        email = st.text_input("Email", value=email_list[0] if email_list else "")
                        phone = st.text_input("Phone", value=phone_list[0] if phone_list else "")
                        
                        address = st.text_area("Address", value=contact_info.get('address', '') or '', height=100)

                        st.markdown("##### Skills")
                        skills_str = st.text_area(
                            "Skills (comma-separated)", 
                            value=", ".join(result.get('skills', [])), 
                            height=150
                        )

                        # --- Work Experience & Education moved here ---
                        st.markdown("##### Work Experience")
                        experience_data = result.get('experience')
                        if experience_data:
                            st.table(pd.DataFrame(experience_data))
                        else:
                            st.info("No work experience found.")

                        st.markdown("##### Education")
                        education_data = result.get('education')
                        if education_data:
                            st.table(pd.DataFrame(education_data))
                        else:
                            st.info("No education details found.")
                        # ------------------------------------------------

                        submitted = st.form_submit_button("Save to Database")
                    
                    # --- LOGIC AFTER SUBMISSION ---
                    if submitted:
                        with st.spinner("Saving data..."):
                            skills_list = [skill.strip() for skill in skills_str.split(',') if skill.strip()]
                            
                            addr_parts = [part.strip() for part in address.split(',')] if address else []
                            city = addr_parts[1] if len(addr_parts) > 1 else ""
                            state_zip = addr_parts[2].split() if len(addr_parts) > 2 else ["", ""]
                            
                            save_data = {
                                "first_name": first_name, "last_name": last_name,
                                "email": email, "phone": phone,
                                "address1": addr_parts[0] if len(addr_parts) > 0 else "", "address2": "",
                                "city": city, "state": state_zip[0] if len(state_zip) > 0 else "",
                                "zip_code": state_zip[1] if len(state_zip) > 1 else "", "skills": skills_list
                            }
                            try:
                                save_resp = requests.post(f"{BACKEND_URL}/save-candidate/", json=save_data)
                                save_resp.raise_for_status()
                                st.success("Data saved to the database!")
                            except requests.exceptions.RequestException as e:
                                st.error(f"Error saving data: {e}")
                                if e.response: 
                                    st.json(e.response.json())

            # ---------------- RIGHT COLUMN ----------------
            with col2:
                st.subheader("🔬 NLP Analysis & Sections")
                
                st.markdown("**Dictionary Check**")
                dict_check = result.get('dictionary_check', {})
                st.metric("Dictionary Words", value=dict_check.get('found_words', 0))
                st.metric("Unknown/Jargon Words", value=dict_check.get('unknown_words', 0))
                with st.expander("View sample of unknown words"):
                    st.info(f"{', '.join(dict_check.get('unknown_words_sample', []))}")

            # ---------------- Full Text ----------------
            with st.expander("View Full Text"):
                st.subheader("Lemmatized Text")
                st.text_area("Lemmatized", result.get('lemmatized_text', ''), height=200)
                st.subheader("Full JSON Response (for debugging)")
                st.json(result)

        except requests.exceptions.RequestException as e:
            st.error(f"Network error: Could not connect to backend at {BACKEND_URL}")
            if e.response: 
                st.error(f"Backend Error: {e.response.json().get('detail', 'No details')}")
        except Exception as e:
            st.error(f"An unexpected error occurred: {e}")
else:
    st.info("Awaiting resume upload...")
