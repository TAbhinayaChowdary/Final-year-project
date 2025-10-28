import os
import requests

# Clear any proxy settings
os.environ.pop('HTTP_PROXY', None)
os.environ.pop('HTTPS_PROXY', None)
os.environ.pop('http_proxy', None)
os.environ.pop('https_proxy', None)

print("Current proxy-related env vars:")
for k, v in os.environ.items():
    if 'PROXY' in k.upper():
        print(f"{k}={v}")

print("\nTesting connection to Google OAuth endpoint...")
try:
    response = requests.get(
        'https://oauth2.googleapis.com/', 
        timeout=10,
        proxies=None,
        verify=True
    )
    print(f"Connection successful! Status code: {response.status_code}")
except Exception as e:
    print(f"Connection failed: {str(e)}")

print("\nTesting connection with session (to check for session-level proxies)...")
with requests.Session() as session:
    session.proxies.clear()  # Ensure no proxies in session
    try:
        response = session.get(
            'https://oauth2.googleapis.com/',
            timeout=10,
            verify=True
        )
        print(f"Session connection successful! Status code: {response.status_code}")
    except Exception as e:
        print(f"Session connection failed: {str(e)}")