import os
import traceback
from dotenv import load_dotenv
from google import genai
from google.genai import types

print("Step 1: Loading environment variables...", flush=True)
load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    print("ERROR: GEMINI_API_KEY not found in .env")
    raise SystemExit(1)

print("Step 2: Initializing Gemini client...", flush=True)

client = genai.Client(
    api_key=api_key,
    http_options=types.HttpOptions(timeout=30000)
)

print("Step 3: Sending request to Gemini...", flush=True)

try:
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents="Reply with exactly: Gemini connection successful."
    )

    print("Step 4: Gemini response received!", flush=True)
    print(response.text)

except Exception:
    print("Gemini request failed:")
    traceback.print_exc()

