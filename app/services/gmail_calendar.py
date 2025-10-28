import os
import base64
import datetime
import re
from typing import List, Dict
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from dotenv import load_dotenv

load_dotenv()

os.environ['HTTPS_PROXY'] = 'http://192.168.0.100:8080'
os.environ['HTTP_PROXY'] = 'http://192.168.0.100:8080'

# Scopes required for email reading and calendar events
SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/calendar.events"
]

class GmailCalendarHandler:
    """
    Handles Gmail-Calendar pipeline:
    - Reads job-related emails.
    - Extracts interview details.
    - Adds them automatically to Google Calendar.
    """

    def __init__(self):
        self.api_service_name_gmail = "gmail"
        self.api_service_name_calendar = "calendar"
        self.api_version = "v3"

    # ==================================
    # AUTHENTICATION: Google Credentials
    # ==================================
    def _load_credentials(self, user_email: str) -> Credentials:
        """
        Load stored OAuth tokens for the user.
        In production, these would be securely stored in a DB or KV store.
        """
        token_path = f"tokens/{user_email}_token.json"
        if not os.path.exists(token_path):
            raise Exception("Google token not found. Please authenticate again.")

        creds = Credentials.from_authorized_user_file(token_path, SCOPES)
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
        return creds

    # =======================================
    # GMAIL API: Fetch Job-Related Email Data
    # =======================================
    def fetch_job_emails(self, user_email: str, max_results: int = 10) -> List[Dict]:
        """
        Fetches recent job-related emails based on subject or keywords.
        """
        try:
            creds = self._load_credentials(user_email)
            service = build(self.api_service_name_gmail, self.api_version, credentials=creds)

            query = 'subject:(interview OR job OR opportunity OR application)'
            results = service.users().messages().list(userId='me', q=query, maxResults=max_results).execute()
            messages = results.get("messages", [])

            email_list = []
            for msg in messages:
                message = service.users().messages().get(userId='me', id=msg["id"]).execute()
                payload = message.get("payload", {})
                headers = payload.get("headers", [])

                subject = next((h["value"] for h in headers if h["name"] == "Subject"), "")
                sender = next((h["value"] for h in headers if h["name"] == "From"), "")
                snippet = message.get("snippet", "")

                email_list.append({
                    "subject": subject,
                    "from": sender,
                    "snippet": snippet
                })

            return email_list

        except HttpError as error:
            raise Exception(f"Gmail API Error: {error}")

    # =======================================
    # CALENDAR API: Add New Interview Event
    # =======================================
    def create_calendar_event(self, user_email: str, subject: str, description: str, date_time: str) -> Dict:
        """
        Creates an event in user's Google Calendar with reminders.
        """
        try:
            creds = self._load_credentials(user_email)
            service = build(self.api_service_name_calendar, self.api_version, credentials=creds)

            # Convert date string into RFC3339 timestamp
            event_start = datetime.datetime.fromisoformat(date_time)
            event_end = event_start + datetime.timedelta(hours=1)

            event_body = {
                "summary": subject,
                "description": description,
                "start": {"dateTime": event_start.isoformat(), "timeZone": "Asia/Kolkata"},
                "end": {"dateTime": event_end.isoformat(), "timeZone": "Asia/Kolkata"},
                "reminders": {
                    "useDefault": False,
                    "overrides": [
                        {"method": "popup", "minutes": 10},
                        {"method": "email", "minutes": 30}
                    ],
                },
            }

            event = service.events().insert(calendarId="primary", body=event_body).execute()
            return {"event_id": event.get("id"), "htmlLink": event.get("htmlLink")}

        except HttpError as error:
            raise Exception(f"Calendar API Error: {error}")

    # ====================================
    # EVENT EXTRACTOR: From Email Content
    # ====================================
    def extract_event_details(self, email_data: Dict) -> Dict:
        """
        Attempts to extract basic event details (interview time/date/location) from email snippet or subject.
        """
        subject = email_data.get("subject", "")
        snippet = email_data.get("snippet", "")

        # Regex patterns for date & time extraction
        date_match = re.search(r"(\d{1,2}\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s*\d{4})", snippet, re.IGNORECASE)
        time_match = re.search(r"\b(\d{1,2}(:\d{2})?\s*(AM|PM)?)\b", snippet, re.IGNORECASE)

        date_str = date_match.group(1) if date_match else None
        time_str = time_match.group(1) if time_match else "10:00 AM"

        # Default to today if date missing
        if not date_str:
            date_time = datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
        else:
            try:
                parsed_date = datetime.datetime.strptime(date_str, "%d %b %Y")
                parsed_time = datetime.datetime.strptime(time_str, "%I:%M %p").time()
                full_dt = datetime.datetime.combine(parsed_date, parsed_time)
                date_time = full_dt.isoformat()
            except:
                date_time = datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")

        return {
            "subject": subject,
            "summary": snippet,
            "datetime": date_time
        }

    # ==================================
    # FETCH UPCOMING CALENDAR EVENTS API
    # ==================================
    def get_upcoming_events(self, user_email: str, max_results: int = 5) -> List[Dict]:
        """
        Retrieves next 5 upcoming interview events from Google Calendar.
        """
        try:
            creds = self._load_credentials(user_email)
            service = build(self.api_service_name_calendar, self.api_version, credentials=creds)

            now = datetime.datetime.utcnow().isoformat() + "Z"  # 'Z' indicates UTC time
            events_result = (
                service.events()
                .list(
                    calendarId="primary",
                    timeMin=now,
                    maxResults=max_results,
                    singleEvents=True,
                    orderBy="startTime"
                )
                .execute()
            )

            events = events_result.get("items", [])
            formatted_events = []
            for ev in events:
                formatted_events.append({
                    "summary": ev.get("summary"),
                    "start": ev["start"].get("dateTime", ev["start"].get("date")),
                    "end": ev["end"].get("dateTime", ev["end"].get("date")),
                    "link": ev.get("htmlLink")
                })
            return formatted_events

        except HttpError as error:
            raise Exception(f"Calendar API Error: {error}")
