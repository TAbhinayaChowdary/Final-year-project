from fastapi import FastAPI, UploadFile, Form, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
import uvicorn
import io

from app.services.auth import router as auth_router
from app.services.gmail_calendar import GmailCalendarHandler
from app.services.ai_prep import AIPrepHandler
# from app.core.config import settings
# from app.core.database import get_db

# Avoid forcing HTTP(S)_PROXY at module import time; setting these here can
# cause libraries (like the OpenAI SDK) to pick them up and pass a
# `proxies` kwarg to underlying HTTP clients which may be incompatible with
# the installed httpx version. If you need a proxy, set it in the runtime
# environment or configure the http client explicitly.


app = FastAPI(
    title="Smart Job Application Tracker & AI Interview Assistant",
    version="1.0.0"
)

# CORS setup
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

# Include authentication routes
app.include_router(auth_router, prefix="/auth", tags=["Authentication"])

# Initialize handlers
gmail_calendar_handler = GmailCalendarHandler()
ai_prep_handler = AIPrepHandler()

# ------------------------
# Resume Analysis Endpoint
# ------------------------
@app.post("/ai/analyze-resume")
async def analyze_resume(
    email: str = Form(...),
    job_description: str = Form(...),
    resume: UploadFile = None
):
    try:
        if resume is None:
            raise HTTPException(status_code=400, detail="Resume file missing")

        contents = await resume.read()
        resume_text = ai_prep_handler.extract_text(contents, resume.filename)
        
        analysis_result = ai_prep_handler.analyze_resume(
            resume_text=resume_text,
            job_description=job_description
        )
        return JSONResponse(content=analysis_result)
    except Exception as e:
        print("Error in analyze_resume:", e)
        raise HTTPException(status_code=500, detail=str(e))

# -------------------------------
# AI Interview Question Generator
# -------------------------------
@app.post("/ai/generate-questions")
async def generate_questions(email: str, role: str):
    try:
        questions = ai_prep_handler.generate_interview_questions(role)
        return {"questions": questions}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ---------------------------
# AI Interview Answer Handler
# ---------------------------
@app.post("/ai/get-answer")
async def get_answer(data: dict):
    try:
        question = data.get("question")
        answer = ai_prep_handler.generate_answer(question)
        return {"question": question, "answer": answer}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# -----------------------
# Calendar Event Endpoint
# -----------------------
@app.get("/calendar/events")
async def get_calendar_events(email: str):
    try:
        events = gmail_calendar_handler.get_upcoming_events(email)
        return {"events": events}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Root endpoint
@app.get("/")
async def root():
    return {"message": "Smart Job Application Tracker API is running."}

# ------------------------
# Application entry point
# ------------------------
if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
