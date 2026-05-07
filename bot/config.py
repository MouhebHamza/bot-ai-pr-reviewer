# File: bot/config.py
import os
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))

# --- Authentication ---
# AI Auth uses Vertex AI strictly via service account JSON
GCP_CREDENTIALS_PATH = os.path.join(BASE_DIR, 'gcp_credentials.json')

# GitHub Token for CI/CD and fetching PRs
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")