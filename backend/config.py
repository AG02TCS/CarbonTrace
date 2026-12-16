import os
from pathlib import Path
from dotenv import load_dotenv

# Path to the single root .env file
ROOT_DIR = Path(__file__).resolve().parent.parent
DOTENV_PATH = ROOT_DIR / ".env"

load_dotenv(dotenv_path=DOTENV_PATH)

# Configuration variables with defaults
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
LANGFUSE_PUBLIC_KEY = os.getenv("LANGFUSE_PUBLIC_KEY", "")
LANGFUSE_SECRET_KEY = os.getenv("LANGFUSE_SECRET_KEY", "")
LANGFUSE_HOST = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com")

# SAP Document AI (Document Information Extraction)
SAP_DOX_URL = os.getenv("SAP_DOX_URL", "").rstrip("/")
SAP_DOX_UAA_URL = os.getenv("SAP_DOX_UAA_URL", "").rstrip("/")
SAP_DOX_CLIENT_ID = os.getenv("SAP_DOX_CLIENT_ID", "")
SAP_DOX_CLIENT_SECRET = os.getenv("SAP_DOX_CLIENT_SECRET", "")
SAP_DOX_CLIENT_NAME = os.getenv("SAP_DOX_CLIENT_NAME", "default")

# SAP Build Process Automation (SBPA)
SAP_SBPA_URL = os.getenv("SAP_SBPA_URL", "").rstrip("/")
SAP_SBPA_UAA_URL = os.getenv("SAP_SBPA_UAA_URL", "").rstrip("/")
SAP_SBPA_CLIENT_ID = os.getenv("SAP_SBPA_CLIENT_ID", "")
SAP_SBPA_CLIENT_SECRET = os.getenv("SAP_SBPA_CLIENT_SECRET", "")
SAP_SBPA_PROCESS_DEF_ID = os.getenv("SAP_SBPA_PROCESS_DEF_ID", "")
SAP_SBPA_CALLBACK_SECRET = os.getenv("SAP_SBPA_CALLBACK_SECRET", "")

# Direct Email Notifications (Brevo HTTPS API or SMTP)
BREVO_API_KEY = os.getenv("BREVO_API_KEY", "").strip()
SMTP_SENDER_EMAIL = os.getenv("SMTP_SENDER_EMAIL", "").strip()
SMTP_APP_PASSWORD = os.getenv("SMTP_APP_PASSWORD", "").strip()
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com").strip()
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))

PORT = int(os.getenv("PORT", "8000"))
HOST = os.getenv("HOST", "127.0.0.1")
SSL_VERIFY = os.getenv("SSL_VERIFY", "false" if os.name == "nt" else "true").lower() == "true"
ALLOWED_ORIGINS = [
    o.strip()
    for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")
    if o.strip()
]
