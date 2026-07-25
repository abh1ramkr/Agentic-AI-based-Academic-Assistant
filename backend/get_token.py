import requests
r = requests.post('http://127.0.0.1:8000/auth/login', data={'username':'hod_aids', 'password':'password'})
print(r.json()['access_token'])
