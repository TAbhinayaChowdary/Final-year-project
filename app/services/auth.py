import requests
import logging
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse, JSONResponse
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests
from app.core.config import settings
from app.core.database import get_db

router = APIRouter()

# =========================
# Google OAuth Configuration
# =========================

GOOGLE_CLIENT_ID = settings.GOOGLE_CLIENT_ID
GOOGLE_CLIENT_SECRET = settings.GOOGLE_CLIENT_SECRET
REDIRECT_URI = settings.GOOGLE_REDIRECT_URI

OAUTH_SCOPE = "https://www.googleapis.com/auth/userinfo.email https://www.googleapis.com/auth/userinfo.profile https://www.googleapis.com/auth/calendar.readonly"
GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USER_INFO_URL = "https://www.googleapis.com/oauth2/v2/userinfo"

# ===============================
# Step 1: Redirect to Google Login
# ===============================

@router.get("/google-login")
async def google_login():
    """
    Redirects the user to Google's OAuth 2.0 login page.
    """
    params = {
        "client_id": GOOGLE_CLIENT_ID,
        "redirect_uri": REDIRECT_URI,
        "response_type": "code",
        "scope": OAUTH_SCOPE,
        "access_type": "offline",
        "prompt": "consent"
    }
    query = "&".join([f"{k}={v}" for k, v in params.items()])
    login_url = f"{GOOGLE_AUTH_URL}?{query}"
    return RedirectResponse(login_url)

# =============================================
# Step 2: Google Redirect Callback (Token Exchange)
# =============================================

@router.get("/google/callback")
async def google_callback(request: Request, db=Depends(get_db)):
    """
    Handles Google's OAuth 2.0 callback, validates the code,
    retrieves access tokens, and fetches user data.
    """
    try:
        code = request.query_params.get("code")
        if not code:
            raise HTTPException(status_code=400, detail="No OAuth code provided")

        # Exchange code for tokens
        token_data = {
            "code": code,
            "client_id": GOOGLE_CLIENT_ID,
            "client_secret": GOOGLE_CLIENT_SECRET,
            "redirect_uri": REDIRECT_URI,
            "grant_type": "authorization_code",
        }

        # Create a fresh session with no proxy settings
        session = requests.Session()
        session.proxies.clear()  # Ensure no proxies in session
        token_response = session.post(GOOGLE_TOKEN_URL, data=token_data, timeout=10)
        if token_response.status_code != 200:
            # include response text to help debugging (not exposing secrets)
            raise HTTPException(status_code=400, detail=f"Failed to retrieve tokens from Google: {token_response.text}")

        tokens = token_response.json()
        access_token = tokens.get("access_token")

        # Fetch user info (reuse the same no-proxy session)
        user_info_resp = session.get(
            GOOGLE_USER_INFO_URL,
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=10
        )
        if user_info_resp.status_code != 200:
            raise HTTPException(status_code=400, detail=f"Failed to fetch user information: {user_info_resp.text}")

        user_data = user_info_resp.json()
        email = user_data.get("email")
        name = user_data.get("name")
        picture = user_data.get("picture")

        if not email:
            raise HTTPException(status_code=403, detail="Email address not found")

        # Persist user data in DB (if needed)
        try:
            db.execute(
                "INSERT INTO users (email, name, picture) VALUES (:email, :name, :picture) "
                "ON CONFLICT(email) DO UPDATE SET name=:name RETURNING email",
                {"email": email, "name": name, "picture": picture},
            )
            db.commit()
        except Exception as db_e:
            # log and raise a 500 so the caller sees the issue
            logging.exception("Database error while persisting user during Google callback")
            raise HTTPException(status_code=500, detail=f"Database error: {str(db_e)}")

        # Store email in frontend session via redirect
        frontend_redirect = f"http://localhost:8501/?user_email={email}"
        return RedirectResponse(frontend_redirect)
    except HTTPException:
        # re-raise HTTPExceptions unchanged
        raise
    except requests.exceptions.ProxyError:
        # Handle proxy errors specifically with a clearer message
        logging.exception("Proxy error during Google OAuth callback")
        raise HTTPException(
            status_code=500,
            detail="Failed to connect to Google OAuth server - proxy connection failed. Please try again without a proxy."
        )
    except Exception as e:
        # Unexpected error — log full traceback then return a 500 with a helpful message
        logging.exception("Unhandled exception in google_callback")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

# ======================
# Step 3: Verify ID Token
# ======================

def verify_google_token(id_token_str: str):
    """
    Verifies the authenticity of an ID token using Google API.
    """
    try:
        idinfo = id_token.verify_oauth2_token(id_token_str, google_requests.Request(), GOOGLE_CLIENT_ID)
        return idinfo
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Invalid token: {str(e)}")

# ==========================
# Step 4: Utility API (check)
# ==========================

@router.get("/verify")
async def verify_login(token: str):
    """
    Verifies the provided Google ID token.
    """
    user_info = verify_google_token(token)
    return JSONResponse(user_info)
