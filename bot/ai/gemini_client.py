# File: bot/ai/gemini_client.py
import os
import time
import random
import threading
import requests

from google.oauth2 import service_account
from google.auth.transport.requests import Request as GoogleAuthRequest
from google.auth.exceptions import TransportError

from bot.config import GCP_CREDENTIALS_PATH
from bot.utils.cost_tracker import track_cost

api_semaphore = threading.Semaphore(4)
rate_limit_lock = threading.Lock()
last_request_time = 0.0
MIN_DELAY_BETWEEN_REQUESTS = 0.1  

class TimeoutSession(requests.Session):
    def request(self, *args, **kwargs):
        kwargs.setdefault('timeout', 15)
        return super().request(*args, **kwargs)

auth_session = TimeoutSession()
REGION = "global"

# Setup Auth (Strictly Vertex AI)
if not os.path.exists(GCP_CREDENTIALS_PATH):
    raise FileNotFoundError(f"❌ CRITICAL ERROR: Vertex AI credentials not found at {GCP_CREDENTIALS_PATH}")

try:
    credentials = service_account.Credentials.from_service_account_file(
        GCP_CREDENTIALS_PATH,
        scopes=['https://www.googleapis.com/auth/cloud-platform']
    )
    PROJECT_ID = credentials.project_id
    print(f"✅ Loaded Vertex AI Enterprise Credentials for project: {PROJECT_ID}")
except Exception as e:
    raise RuntimeError(f"❌ Failed to load Vertex AI Credentials. Error: {e}")


def prepare_gemini_contents(mixed_parts: list) -> list:
    parts = []
    for item in mixed_parts:
        if isinstance(item, str):
            parts.append({"text": item})
        else:
            raise ValueError(f"Unsupported type in contents: {type(item)}")
    return [{"role": "user", "parts": parts}]


def call_gemini_rest(model: str, contents_mixed: list, system_instruction: str = None,
                     generation_config: dict = None, max_retries: int = 6,
                     fallback_models: list = None, timeout: tuple = (15, 30)):
    
    global last_request_time
    
    payload = {"contents": prepare_gemini_contents(contents_mixed)}
    if system_instruction: 
        payload["systemInstruction"] = {"parts": [{"text": system_instruction}]}
    if generation_config: 
        payload["generationConfig"] = generation_config
        
    current_model = model
    fallback_queue = list(fallback_models) if fallback_models else []

    for attempt in range(max_retries):
        
        # Vertex AI Endpoint Formatting
        endpoint_prefix = f"{REGION}-" if REGION != "global" else ""
        url = f"https://{endpoint_prefix}aiplatform.googleapis.com/v1/projects/{PROJECT_ID}/locations/{REGION}/publishers/google/models/{current_model}:generateContent"

        try:
            credentials.refresh(GoogleAuthRequest(session=auth_session))
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {credentials.token}"
            }
            
            with api_semaphore:
                with rate_limit_lock:
                    now = time.time()
                    time_since_last = now - last_request_time
                    if time_since_last < MIN_DELAY_BETWEEN_REQUESTS:
                        time.sleep(MIN_DELAY_BETWEEN_REQUESTS - time_since_last)
                    last_request_time = time.time()

                response = requests.post(url, headers=headers, json=payload, timeout=timeout)
                response.raise_for_status()
                data = response.json()
            
            # Track Costs
            usage = data.get("usageMetadata", {})
            in_tokens = usage.get("promptTokenCount", 0)
            out_tokens = usage.get("candidatesTokenCount", 0)
            track_cost(current_model, in_tokens, out_tokens)
            
            return data
            
        except (requests.exceptions.RequestException, TransportError) as e:
            is_retryable = False
            error_label = "Network Error"
            
            if isinstance(e, (requests.exceptions.Timeout, requests.exceptions.ConnectionError, TransportError)):
                is_retryable = True
                error_label = "Timeout/Connection Drop"
            elif isinstance(e, requests.exceptions.HTTPError) and e.response is not None:
                try: error_details = e.response.json().get("error", {}).get("message", "")
                except: error_details = ""
                
                if e.response.status_code in [429, 500, 503]:
                    is_retryable = True
                    error_label = f"HTTP {e.response.status_code}"
                else:
                    print(f"\n[FATAL API ERROR] HTTP {e.response.status_code}: {error_details}")
            
            if is_retryable and attempt < max_retries - 1:
                if fallback_queue:
                    next_model = fallback_queue.pop(0)
                    fallback_queue.append(current_model)
                    
                    wait_time = 1.0
                    print(f"\n    ⚠️ {error_label} on {current_model}. Failing over to {next_model}...", end="", flush=True)
                    current_model = next_model
                else:
                    base_delay = 2 ** attempt
                    wait_time = min(15.0, base_delay + random.uniform(0.5, 1.5))
                    print(f"\n    ⚠️ {error_label} on {current_model}. Retrying in {wait_time:.1f}s...", end="", flush=True)
                
                time.sleep(wait_time)
            else:
                raise