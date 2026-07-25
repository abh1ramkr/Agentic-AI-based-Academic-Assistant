import urllib.request
import urllib.parse
import json
import sys

def get_student_token():
    url = "http://localhost:8000/auth/login"
    data = json.dumps({
        "username": "student1", 
        "password": "password123"
    }).encode()
    
    try:
        req = urllib.request.Request(url, data=data, method="POST")
        req.add_header('Content-Type', 'application/json')
        
        with urllib.request.urlopen(req) as response:
            if response.status != 200:
                print(f"Login failed: {response.read().decode()}")
                return None
            return json.loads(response.read().decode()).get("access_token")
    except Exception as e:
        print(f"Login Error: {e}")
        return None

def create_request():
    token = get_student_token()
    if not token:
        return

    url = "http://localhost:8000/leaves/request"
    
    payload = {
        "leave_type": "Sick Leave",
        "reason": "High fever",
        "date": "2024-10-25"
    }
    
    data = json.dumps(payload).encode()
    
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header('Content-Type', 'application/json')
    req.add_header('Authorization', f'Bearer {token}')
    
    try:
        with urllib.request.urlopen(req) as response:
            result = json.loads(response.read().decode())
            print(f"Created Leave Request ID: {result['id']}")
    except urllib.error.HTTPError as e:
        print(f"HTTP Error {e.code}: {e.read().decode()}")
    except Exception as e:
        print(f"Request Error: {e}")

if __name__ == "__main__":
    create_request()
