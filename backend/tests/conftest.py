import os
os.environ.update(SECRET_KEY="isolated-test-secret", GEMINI_API_KEY="", DATABASE_URL="sqlite://",
                  SMTP_HOST="", LANGSMITH_TRACING="false")
