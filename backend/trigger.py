import httpx
import asyncio

async def main():
    async with httpx.AsyncClient(timeout=None) as client:
        # login as student
        resp = await client.post("http://127.0.0.1:8000/auth/login", data={"username":"student1", "password":"password"})
        token = resp.json()["access_token"]
        print("Logged in student1")
        
        # trigger a leave request
        chat_req = {"query": "request a sick leave for 2026-04-01 because I am unwell"}
        headers = {"Authorization": f"Bearer {token}"}
        resp = await client.post("http://127.0.0.1:8000/chat", json=chat_req, headers=headers)
        print("Chat response:", resp.json())

if __name__ == "__main__":
    asyncio.run(main())
