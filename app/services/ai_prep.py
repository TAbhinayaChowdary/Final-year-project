import os
import io
import docx2txt
import PyPDF2
import re
from typing import List, Dict
from dotenv import load_dotenv
import httpx
import nltk
from nltk.corpus import stopwords
from nltk.tokenize import word_tokenize
from openai import OpenAI

load_dotenv()

# NOTE: avoid setting HTTP_PROXY/HTTPS_PROXY at module import time.
# The OpenAI client may read these and pass a `proxies` kwarg down to
# httpx.Client which can raise TypeError depending on installed httpx.
# If you need to use a proxy, configure it in a startup step or via
# an httpx.Client passed explicitly to the OpenAI client.

# Initialize OpenAI Client lazily and supply our own httpx.Client to avoid
# the OpenAI library constructing an internal httpx client with a
# `proxies` kwarg that may be unsupported by the installed httpx.
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
_client: OpenAI | None = None

def _get_openai_client() -> OpenAI:
    global _client
    if _client is None:
        # create a direct httpx client and pass it to OpenAI so the SDK
        # doesn't create its own DefaultHttpxClient (which may forward
        # a `proxies` kwarg to httpx.Client and raise TypeError).
        # If the environment defines proxy settings, forward them explicitly
        # to httpx.Client. This is safer than setting proxies at import time
        # because it avoids the SDK creating its own httpx client with
        # incompatible kwargs.
        proxy_url = os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or os.environ.get("https_proxy") or os.environ.get("http_proxy")
        if proxy_url:
            # httpx accepts a single URL string for the `proxies` parameter.
            http_client = httpx.Client(proxies=proxy_url)
        else:
            http_client = httpx.Client()

        _client = OpenAI(api_key=OPENAI_API_KEY, http_client=http_client)
    return _client

# Note: downloading NLTK data at import time can fail in restricted/networked
# environments. We'll attempt to use corpora if available, otherwise fall back
# to a small built-in stopword set during handler initialization.


class AIPrepHandler:
    """
    A unified AI handler for resume-job analysis, skill gap evaluation,
    interview question generation, and answer suggestions.
    """

    def __init__(self):
        # Try to load NLTK stopwords; if not available (no network or data),
        # fall back to a small built-in set so the service still works.
        try:
            self.stop_words = set(stopwords.words("english"))
        except Exception:
            # Minimal fallback stopwords
            self.stop_words = {
                "the",
                "and",
                "to",
                "of",
                "a",
                "in",
                "for",
                "is",
                "on",
                "with",
                "that",
                "by",
                "as",
                "an",
                "be",
                "are",
                "was",
                "or",
                "it",
                "from",
            }

    # -------------------------
    # Resume Text Extraction
    # -------------------------
    def extract_text(self, resume_bytes: bytes, filename: str) -> str:
        """
        Extracts textual content from a PDF or DOCX resume.
        """
        text = ""
        ext = filename.split(".")[-1].lower()

        try:
            if ext == "pdf":
                reader = PyPDF2.PdfReader(io.BytesIO(resume_bytes))
                for page in reader.pages:
                    text += page.extract_text() or ""
            elif ext == "docx":
                text = docx2txt.process(io.BytesIO(resume_bytes))
            else:
                raise ValueError("Unsupported file format. Only PDF and DOCX allowed.")
        except Exception as e:
            raise Exception(f"Failed to extract resume text: {str(e)}")

        return text.strip()

    # ------------------------
    # Resume vs Job Matching
    # ------------------------
    def analyze_resume(self, resume_text: str, job_description: str) -> Dict:
        """
        Compares resume content with job description and returns a structured analysis.
        """
        resume_keywords = self.extract_keywords(resume_text)
        job_keywords = self.extract_keywords(job_description)

        missing_keywords = [kw for kw in job_keywords if kw not in resume_keywords]
        match_score = round(
            100 * (1 - len(missing_keywords) / (len(job_keywords) + 1)), 2
        )

        # AI-based summary with OpenAI
        prompt = (
            f"Analyze the following resume against the job description.\n\n"
            f"Resume:\n{resume_text[:3000]}\n\nJob Description:\n{job_description[:3000]}\n\n"
            f"Provide suggestions for improvement and missing skill areas."
        )

        ai_response = self._chat_completion(prompt)

        return {
            "match_score": match_score,
            "missing_keywords": missing_keywords,
            "improvement_areas": self.extract_improvement_points(ai_response),
            "ai_summary": ai_response,
        }

    # ----------------------------
    # Keyword Extraction Utility
    # ----------------------------
    def extract_keywords(self, text: str) -> List[str]:
        """
        Extracts significant keywords (skills/technologies) from given text.
        """
        text = re.sub(r"[^a-zA-Z\s]", "", text.lower())
        tokens = word_tokenize(text)
        filtered = [w for w in tokens if w not in self.stop_words and len(w) > 2]
        freq_dist = nltk.FreqDist(filtered)
        top_keywords = [word for word, freq in freq_dist.most_common(40)]
        return top_keywords

    # -------------------------
    # AI Interview Preparation
    # -------------------------
    def generate_interview_questions(self, role: str) -> List[str]:
        """
        Generates role-focused interview questions using OpenAI GPT.
        """
        prompt = (
            f"Generate 10 professional interview questions for the role '{role}'. "
            f"Include both technical and behavioral questions."
        )
        response = self._chat_completion(prompt)
        questions = re.split(r"\n\d+\.\s*", response)
        clean_questions = [q.strip() for q in questions if q.strip()]
        return clean_questions[:10]

    def generate_answer(self, question: str) -> str:
        """
        Provides recommended answer guidance for a given question.
        """
        prompt = (
            f"Provide a concise, structured answer or approach for the interview question:\n'{question}'. "
            f"Ensure the tone is professional and logically sound."
        )
        response = self._chat_completion(prompt)
        return response.strip()

    # ------------------------
    # Helper Method - OpenAI
    # ------------------------
    def _chat_completion(self, prompt: str) -> str:
        """
        Wrapper function for OpenAI ChatCompletion API call.
        """
        try:
            completion = _get_openai_client().chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": "You are an expert career and interview coach."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.6,
                max_tokens=600
            )
            return completion.choices[0].message.content
        except Exception as e:
            raise Exception(f"OpenAI ChatCompletion error: {str(e)}")

    # -------------------------
    # Extract AI Improvement Tips
    # -------------------------
    def extract_improvement_points(self, ai_text: str) -> List[str]:
        """
        Parses OpenAI response text to extract bullet-point-like recommendations.
        """
        points = re.findall(r"[-•]\s*(.+)", ai_text)
        clean_points = [p.strip() for p in points if p.strip()]
        return clean_points or ["Enhance technical depth", "Add measurable accomplishments"]
