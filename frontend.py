import streamlit as st
import requests
import json
from io import BytesIO
import os
os.environ['HTTPS_PROXY'] = 'http://192.168.0.100:8080'
os.environ['HTTP_PROXY'] = 'http://192.168.0.100:8080'


# Backend API base URL
API_BASE_URL = "http://localhost:8000"

def sign_in_section():
    st.title("Smart Job Application Tracker & AI Prep Assistant")
    st.subheader("Sign in with your Google Account")

    if st.button("Sign in with Google"):
        auth_url = f"{API_BASE_URL}/auth/google-login"
        st.write("Redirecting to Google login...")
        st.markdown(f"[Click here to continue]({auth_url})", unsafe_allow_html=True)

def dashboard_section(user_email):
    st.sidebar.title("Dashboard")
    page = st.sidebar.radio("Navigation", ["Home", "Resume Compatibility", "AI Interview Prep", "Calendar Overview"])
    
    if page == "Home":
        st.title(f"Welcome, {user_email}")
        st.write("Monitor your job applications and interviews seamlessly.")

    elif page == "Resume Compatibility":
        resume_upload_ui(user_email)

    elif page == "AI Interview Prep":
        interview_prep_ui(user_email)

    elif page == "Calendar Overview":
        show_calendar_events(user_email)

def resume_upload_ui(user_email):
    st.header("Resume Compatibility Test")
    uploaded_file = st.file_uploader("Upload your resume (PDF or DOCX)", type=["pdf", "docx"])

    job_description = st.text_area("Paste job description here")

    if st.button("Analyze Resume"):
        if uploaded_file and job_description:
            files = {'resume': uploaded_file.getvalue()}
            payload = {'email': user_email, 'job_description': job_description}
            response = requests.post(f"{API_BASE_URL}/ai/analyze-resume", data=payload, files=files)
            
            if response.status_code == 200:
                result = response.json()
                st.success("Analysis Complete!")
                st.write("**Match Score:** ", result.get("match_score"))
                st.write("**Missing Keywords:** ", ", ".join(result.get("missing_keywords", [])))
                st.write("**Improvement Areas:** ", ", ".join(result.get("improvement_areas", [])))
            else:
                st.error("Analysis failed. Please try again.")
        else:
            st.warning("Please upload your resume and provide a job description.")

def interview_prep_ui(user_email):
    st.header("AI Interview Preparation Assistant")
    st.write("Prepare for your next interview using the AI-based Q&A generator.")

    role = st.text_input("Enter job title or role you're applying for")

    if st.button("Generate Questions"):
        if role:
            response = requests.post(f"{API_BASE_URL}/ai/generate-questions", json={"email": user_email, "role": role})
            if response.status_code == 200:
                questions = response.json().get("questions", [])
                st.session_state['questions'] = questions
                st.success(f"{len(questions)} questions generated for role: {role}")
            else:
                st.error("Could not generate questions. Try again later.")
        else:
            st.warning("Please specify a job title or role.")

    if 'questions' in st.session_state:
        st.subheader("Practice Questions:")
        for idx, question in enumerate(st.session_state['questions']):
            st.markdown(f"**Q{idx+1}:** {question}")
            if st.button(f"Show Answer {idx+1}", key=idx):
                ans_response = requests.post(f"{API_BASE_URL}/ai/get-answer", json={"question": question})
                if ans_response.status_code == 200:
                    answer = ans_response.json().get("answer")
                    st.write(answer)
                else:
                    st.error("Failed to retrieve answer.")

def show_calendar_events(user_email):
    st.header("Upcoming Interviews & Events")
    response = requests.get(f"{API_BASE_URL}/calendar/events", params={"email": user_email})
    
    if response.status_code == 200:
        events = response.json().get("events", [])
        if events:
            for event in events:
                st.markdown(f"**{event['summary']}** — {event['start']} to {event['end']}")
        else:
            st.info("No upcoming events found.")
    else:
        st.error("Failed to load Google Calendar events.")

# Streamlit entrypoint
def main():
    if 'user_email' not in st.session_state:
        sign_in_section()
    else:
        dashboard_section(st.session_state['user_email'])

if __name__ == "__main__":
    main()
