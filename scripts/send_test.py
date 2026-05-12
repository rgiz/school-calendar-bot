"""
Quick smoke test — sends a single WhatsApp message to a recipient number.
Run with:  python scripts/send_test.py +447911123456
"""

import sys
import os
from dotenv import load_dotenv

load_dotenv()
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.whatsapp_service import send_text

if len(sys.argv) < 2:
    print("Usage: python scripts/send_test.py +447911123456")
    sys.exit(1)

recipient = sys.argv[1]
print(f"Sending test message to {recipient}...")
try:
    result = send_text(recipient, "Hello from WhatsApp Calendar Bot! Setup is working.")
    print("Response:", result)
except Exception as e:
    import httpx
    if isinstance(e, httpx.HTTPStatusError):
        print("HTTP Error:", e.response.status_code)
        print("Meta error detail:", e.response.text)
    else:
        raise
