import sys
import os

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__))))
from config import settings
import google.generativeai as genai

genai.configure(api_key=settings.GEMINI_API_KEY)

for m in genai.list_models():
    print(m.name)
