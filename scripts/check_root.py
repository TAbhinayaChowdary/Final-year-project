import requests
try:
    r = requests.get('http://127.0.0.1:8000/', timeout=5)
    print('STATUS:', r.status_code)
    print('CONTENT:')
    print(r.text[:2000])
except Exception as e:
    print('ERROR:', type(e).__name__, str(e))
