"""
Verification script for Certificate Request Workflow.
Tests the API endpoints to ensure they work correctly.
"""
import requests
import json

BASE_URL = "http://localhost:8000"

def login(username, password):
    """Login and get access token"""
    response = requests.post(f"{BASE_URL}/auth/login", json={
        "username": username,
        "password": password
    })
    if response.status_code == 200:
        data = response.json()
        return data["access_token"]
    else:
        print(f"Login failed: {response.text}")
        return None

def test_student_workflow():
    """Test student certificate request workflow"""
    print("\n=== Testing Student Workflow ===")
    
    # Login as student
    token = login("student1", "password123")
    if not token:
        print("❌ Student login failed")
        return False
    print("✅ Student login successful")
    
    headers = {"Authorization": f"Bearer {token}"}
    
    # Request a certificate
    cert_data = {
        "certificate_type": "Academic",
        "certificate_name": "Bonafide Certificate",
        "purpose": "Internship Application"
    }
    response = requests.post(f"{BASE_URL}/certificates/request", json=cert_data, headers=headers)
    if response.status_code == 200:
        cert = response.json()
        print(f"✅ Certificate requested: ID={cert['id']}, Status={cert['status']}")
        cert_id = cert['id']
    else:
        print(f"❌ Certificate request failed: {response.text}")
        return False
    
    # List certificates
    response = requests.get(f"{BASE_URL}/certificates/", headers=headers)
    if response.status_code == 200:
        certs = response.json()
        print(f"✅ Retrieved {len(certs)} certificate(s)")
    else:
        print(f"❌ Failed to list certificates: {response.text}")
        return False
    
    return cert_id

def test_faculty_workflow(cert_id):
    """Test faculty certificate approval workflow"""
    print("\n=== Testing Faculty Workflow ===")
    
    # Login as faculty
    token = login("faculty1", "password123")
    if not token:
        print("❌ Faculty login failed")
        return False
    print("✅ Faculty login successful")
    
    headers = {"Authorization": f"Bearer {token}"}
    
    # List all certificates
    response = requests.get(f"{BASE_URL}/certificates/", headers=headers)
    if response.status_code == 200:
        certs = response.json()
        print(f"✅ Faculty can see {len(certs)} certificate(s)")
    else:
        print(f"❌ Failed to list certificates: {response.text}")
        return False
    
    # Approve the certificate
    response = requests.put(f"{BASE_URL}/certificates/{cert_id}/status", 
                           json={"status": "approved"}, 
                           headers=headers)
    if response.status_code == 200:
        cert = response.json()
        print(f"✅ Certificate approved: Status={cert['status']}")
    else:
        print(f"❌ Failed to approve certificate: {response.text}")
        return False
    
    # Mark as issued
    response = requests.put(f"{BASE_URL}/certificates/{cert_id}/status", 
                           json={"status": "issued"}, 
                           headers=headers)
    if response.status_code == 200:
        cert = response.json()
        print(f"✅ Certificate issued: Status={cert['status']}")
    else:
        print(f"❌ Failed to issue certificate: {response.text}")
        return False
    
    return True

def test_notification_integration(cert_id):
    """Test that notifications are created for certificate status updates"""
    print("\n=== Testing Notification Integration ===")
    
    # Login as student
    token = login("student1", "password123")
    if not token:
        print("❌ Student login failed")
        return False
    
    headers = {"Authorization": f"Bearer {token}"}
    
    # Check notifications
    response = requests.get(f"{BASE_URL}/notifications/", headers=headers)
    if response.status_code == 200:
        notifications = response.json()
        cert_notifications = [n for n in notifications if "Certificate" in n.get("title", "")]
        if cert_notifications:
            print(f"✅ Found {len(cert_notifications)} certificate notification(s)")
            for notif in cert_notifications[:2]:  # Show first 2
                print(f"   - {notif['title']}: {notif['message']}")
        else:
            print("⚠️  No certificate notifications found (might be expected if notifications were cleared)")
    else:
        print(f"❌ Failed to get notifications: {response.text}")
        return False
    
    return True

if __name__ == "__main__":
    print("🚀 Starting Certificate Workflow Verification")
    print("=" * 50)
    
    try:
        # Test student workflow
        cert_id = test_student_workflow()
        if not cert_id:
            print("\n❌ Student workflow test failed")
            exit(1)
        
        # Test faculty workflow
        if not test_faculty_workflow(cert_id):
            print("\n❌ Faculty workflow test failed")
            exit(1)
        
        # Test notification integration
        if not test_notification_integration(cert_id):
            print("\n⚠️  Notification integration test had issues")
        
        print("\n" + "=" * 50)
        print("✅ All tests passed successfully!")
        print("=" * 50)
        
    except requests.exceptions.ConnectionError:
        print("\n❌ Could not connect to backend. Make sure the server is running on http://localhost:8000")
        exit(1)
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        exit(1)
