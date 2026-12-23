"""Run from backend after building frontend. Requires Playwright and Chrome."""
import os
import secrets
import tempfile
import threading
import time
from pathlib import Path
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from playwright.sync_api import sync_playwright, expect

root = Path(__file__).resolve().parent
dist = root.parent / "frontend" / "dist"
assert (dist / "index.html").is_file()


class Static(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(dist), **kwargs)

    def do_GET(self):
        if "." not in self.path:
            self.path = "/index.html"
        super().do_GET()

    def log_message(self, *args):
        pass


def check(browser):
    def login(name):
        p = browser.new_page()
        p.set_default_timeout(12000)
        p.goto("http://localhost:5173")
        if name in ("Rajesh", "Meera"):
            p.locator(".role-btn").last.click()
        p.get_by_placeholder("Enter your username").fill(name)
        p.get_by_placeholder("Enter your password").fill("demo")
        p.locator(".login-btn").click()
        p.get_by_placeholder("Ask me anything...").wait_for()
        print(name, p.url)
        return p

    def ask(page, question, expected):
        field = page.get_by_placeholder("Ask me anything...")
        field.fill(question)
        with page.expect_response(lambda r:r.url.endswith("/chat/query"),timeout=60000) as event:
            page.locator(".send-btn").click()
        response = event.value
        assert response.ok, (question, response.status)
        answer = response.json()["response"]
        print(question,answer[:65].encode("ascii","ignore").decode())
        assert expected.lower() in answer.lower(),answer[:160].encode("ascii","ignore")
        expect(page.locator(".message.bot .message-bubble").last).to_contain_text(answer.splitlines()[0].replace("**","").strip()[:8])

    wrong = browser.new_page()
    wrong.goto("http://localhost:5173")
    for tab, hint, other in [(0,"Amal","Rajesh"),(1,"Rajesh","Amal")]:
        wrong.locator(".role-btn").nth(tab).click()
        expect(wrong.locator(".demo-credentials")).to_contain_text(hint)
        wrong.locator("#username").fill(other)
        wrong.locator("#password").fill("demo")
        wrong.locator(".login-btn").click()
        expect(wrong.locator(".error-message")).to_contain_text("selected role")
    wrong.close()
    print("Both wrong-role logins refused")
    a,b,f,g = map(login,("Amal","Ananya","Rajesh","Meera"))
    ask(a,"attendance AIML501","70.0")
    ask(a,"what about my marks in that subject?","80.0")
    ask(b,"my results","No exam")
    ask(a,"approve leave #1","Unavailable")
    ask(a,"sick leave","date")
    ask(a,"tomorrow","reason")
    ask(a,"reason: fever","confirm")
    a.reload()
    ask(a,"confirm","submitted")
    expect(f.locator(".message.bot").filter(has_text="New Leave Request")).to_have_count(1)
    expect(g.locator(".message.bot").filter(has_text="New Leave Request")).to_have_count(0)
    ask(a,"confirm","No pending")
    ask(g,"pending requests","No pending")
    ask(f,"pending requests","S1")
    ask(f,"approve the first one","confirm")
    ask(f,"confirm","approved")
    expect(a.locator(".message.bot").filter(has_text="Leave Request Approved")).to_have_count(1)
    a.reload()
    expect(a.locator(".message.bot").filter(has_text="Leave Request Approved")).to_have_count(1)
    ask(a,"bonafide certificate","confirm")
    ask(a,"confirm","submitted")
    expect(f.locator(".message.bot").filter(has_text="New Certificate Request")).to_have_count(1)
    ask(f,"reject certificate #1","Review rejection")
    ask(f,"confirm","rejected")
    expect(a.locator(".message.bot").filter(has_text="Certificate Request Updated")).to_have_count(1)
    ask(a,"request status","rejected")
    ask(f,"low attendance","S2")
    ask(f,"mark all present AIML501 today except S2","confirm")
    ask(f,"cancel","cancelled")
    ask(f,"mark all present AIML501 today except S2","confirm")
    ask(f,"confirm","updated")
    ask(f,"confirm","No pending")
    ask(b,"attendance AIML501","63.6")
    ask(f,"update attendance AIML501 S1 8/10","confirm")
    ask(f,"confirm","updated")
    ask(a,"attendance AIML501","80.0")
    ask(f,"announce that AIML501 starts today","confirm")
    ask(f,"confirm","published")
    ask(a,"announcements","starts today")
    ask(a,"notifications","starts today")
    ask(a,"mark all notifications read","confirm")
    ask(a,"confirm","marked")
    if not os.getenv("SKIP_LIVE_AI"):
        ask(a,"What is recursion?","recurs")
    ask(a,"transfer certificate","confirm")
    ask(a,"confirm","submitted")
    base = "http://localhost:5173"
    chat_pdf = a.get_by_role("button", name="Download certificate PDF")
    expect(chat_pdf).to_have_count(0)
    f.goto(base+"/certificates")
    with f.expect_response(lambda r: "/certificates/" in r.url and r.request.method=="PUT") as status:
        f.locator(".btn-approve").click()
    assert status.value.ok
    for reload in [False, True]:
        if reload:
            a.reload()
        expect(chat_pdf).to_have_count(1)
        with a.expect_download() as download:
            chat_pdf.click()
        assert download.value.path().read_bytes().startswith(b"%PDF")
    expect(b.get_by_role("button", name="Download certificate PDF")).to_have_count(0)
    print("Live and reloaded certificate downloads passed")
    a.goto(base+"/leaves")
    expect(a.locator(".leave-card.approved")).to_contain_text("fever")
    a.goto(base+"/certificates")
    with a.expect_download() as pdf:
        a.locator(".download-btn").click()
    assert pdf.value.path().read_bytes().startswith(b"%PDF")
    print("Leave status and certificate approval/download passed")
    f.goto(base+"/assignments")
    f.get_by_text("+ Create Assignment",exact=True).click()
    expect(f.locator("#assigned-subject option")).to_have_text([
        "Select a subject", "Machine Learning (AIML501)", "Deep Learning (AIML502)"])
    f.locator("#assigned-subject").select_option("AIML501")
    f.get_by_placeholder("Assignment 1").fill("Mock algorithms exercise")
    f.locator("textarea").fill("Explain insertion sort in three steps.")
    with f.expect_response(lambda r: "/assignments" in r.url and r.request.method=="POST") as created:
        f.get_by_text("Upload & Create",exact=True).click()
    assert created.value.ok, created.value.status
    b.goto(base+"/assignments")
    expect(b.get_by_text("Mock algorithms exercise")).to_be_visible()
    expect(b.get_by_text("Explain insertion sort in three steps.")).to_be_visible()
    g.goto(base+"/certificates")
    expect(g.locator(".btn-approve")).to_have_count(0)
    print("Assignment creation and visibility passed")
    g.goto(base+"/announcements")
    g.get_by_text("+ New Announcement",exact=True).click()
    expect(g.locator("#assigned-subject option")).to_have_text([
        "Select a subject", "Data Science (AIML503)", "Python Programming (AIML504)"])
    g.locator("#assigned-subject").select_option("AIML503")
    g.locator("textarea").fill("Practice session")
    with g.expect_response(lambda r: "/announcements" in r.url and r.request.method=="POST") as posted:
        g.get_by_text("Publish Announcement",exact=True).click()
    assert posted.value.ok
    rahul = login("Rahul")
    ask(rahul,"my announcements","Practice session")
    f.goto(base+"/faculty/dashboard")
    ask(f,"Mark attendance","1. Machine Learning")
    ask(f,"2","Deep Learning")
    ask(f,"today","Amal Nair")
    ask(f,"all present except S2","Absent (1)")
    ask(f,"cancel","cancelled")
    for label, choice in [("Create Assignment","1"), ("New Announcement","Deep Learning")]:
        f.locator(".quick-actions").get_by_text(label,exact=True).click()
        expect(f.locator(".message.bot").last).to_contain_text("Which subject")
        if choice=="1":
            ask(f,choice,"title")
            ask(f,"Revision worksheet","instructions")
            f.reload()
            ask(f,"Submit two worked examples","deadline")
        else:
            ask(f,choice,"announcement")
            ask(f,"Tutorial moved to room 7","event date")
        ask(f,"skip","preview")
        ask(f,"confirm","published")
    b.goto(base+"/student/dashboard")
    ask(b,"my assignments","Revision worksheet")
    ask(b,"my announcements","room 7")
    print("Guided publishing and enrolled student access passed")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as d:
        os.environ.update(DATABASE_URL="sqlite:///"+Path(d,"demo.db").as_posix(),
                          AI_CHECKPOINT_PATH=str(Path(d,"demo.sqlite")),SECRET_KEY=secrets.token_hex(48),
                          SMTP_HOST="localhost",SMTP_PORT="1",GEMINI_MODEL="gemini-2.5-flash",
                          LANGSMITH_TRACING="false",AI_MAX_RETRIES="2")
        import uvicorn
        from main import app
        from demo_data import populate
        from models.database import Base,engine
        from sqlalchemy.orm import Session
        assert Path(engine.url.database).parent == Path(d)
        Base.metadata.create_all(engine)
        with Session(engine) as db:
            populate(db)
        server=uvicorn.Server(uvicorn.Config(app,host="127.0.0.1",port=8000,access_log=False,log_level="error"))
        with ThreadingHTTPServer(("127.0.0.1",5173),Static) as web:
            thread=threading.Thread(target=server.run,daemon=True)
            thread.start()
            threading.Thread(target=web.serve_forever,daemon=True).start()
            try:
                for _ in range(100):
                    if server.started:
                        break
                    time.sleep(.1)
                assert server.started
                with sync_playwright() as pw:
                    browser=pw.chromium.launch(channel="chrome",headless=True)
                    check(browser)
                    browser.close()
                print("PASS")
            finally:
                server.should_exit=True
                thread.join(5)
                web.shutdown()
                engine.dispose()
