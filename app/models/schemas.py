from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import Column, String, Integer, Text, DateTime, JSON, ForeignKey
from sqlalchemy.orm import relationship
from app.core.database import Base

# ==========================================================
# SQLAlchemy ORM MODELS
# ==========================================================

class User(Base):
    """
    ORM model for registered users authenticated via Google.
    """
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    name = Column(String(255))
    picture = Column(String(500))
    created_at = Column(DateTime, default=datetime.utcnow)
    
    resumes = relationship("Resume", back_populates="owner")
    analyses = relationship("JobAnalysis", back_populates="user")


class Resume(Base):
    """
    Stores uploaded resumes and metadata for each user.
    """
    __tablename__ = "resumes"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    filename = Column(String(255))
    file_path = Column(String(500))
    uploaded_at = Column(DateTime, default=datetime.utcnow)

    owner = relationship("User", back_populates="resumes")


class JobAnalysis(Base):
    """
    AI-generated resume-job match analyses.
    """
    __tablename__ = "job_analyses"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    job_title = Column(String(255))
    job_description = Column(Text)
    match_score = Column(Integer)
    missing_keywords = Column(JSON)
    improvement_areas = Column(JSON)
    ai_summary = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="analyses")


class InterviewQuestion(Base):
    """
    Stores AI-generated interview questions per user/role for practice sessions.
    """
    __tablename__ = "interview_questions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    role = Column(String(255))
    question = Column(Text)
    answer = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


# ==========================================================
# PYDANTIC SCHEMAS
# ==========================================================

# ---- User Schemas ----
class UserBase(BaseModel):
    email: EmailStr
    name: Optional[str] = None
    picture: Optional[str] = None

class UserCreate(UserBase):
    pass

class UserOut(UserBase):
    id: int
    created_at: datetime

    class Config:
        orm_mode = True


# ---- Resume Schemas ----
class ResumeBase(BaseModel):
    filename: str
    file_path: str

class ResumeCreate(ResumeBase):
    user_id: int

class ResumeOut(ResumeBase):
    id: int
    uploaded_at: datetime

    class Config:
        orm_mode = True


# ---- Job Analysis Schemas ----
class JobAnalysisBase(BaseModel):
    job_title: str
    job_description: str

class JobAnalysisCreate(JobAnalysisBase):
    user_id: int
    match_score: int
    missing_keywords: List[str]
    improvement_areas: List[str]
    ai_summary: str

class JobAnalysisOut(JobAnalysisBase):
    id: int
    match_score: int
    missing_keywords: List[str]
    improvement_areas: List[str]
    ai_summary: str
    created_at: datetime

    class Config:
        orm_mode = True


# ---- Interview Prep Schemas ----
class InterviewQuestionBase(BaseModel):
    role: str
    question: str
    answer: Optional[str] = None

class InterviewQuestionCreate(InterviewQuestionBase):
    user_id: int

class InterviewQuestionOut(InterviewQuestionBase):
    id: int
    created_at: datetime

    class Config:
        orm_mode = True
