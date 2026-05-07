# File: bot/utils/ai_pricing.py

MODEL_PRICING = {
    # =========================
    # Gemini 3.1
    # =========================
    "gemini-3.1-pro": {
        "type": "text",
        "description": "Top-tier multimodal reasoning model (preview).",
        "tiers": [
            {"up_to_tokens": 200000, "input": 2.00, "output": 12.00, "cache": 0.20},
            {"up_to_tokens": float('inf'), "input": 4.00, "output": 18.00, "cache": 0.40}
        ]
    },
    "gemini-3.1-flash-lite": {
        "type": "text",
        "input": 0.25,
        "output": 1.50,
        "cache": 0.025
    },
    "gemini-3-flash": {
        "type": "text",
        "input": 0.50,
        "output": 3.00,
        "cache": 0.05
    },
    # =========================
    # Gemini 2.5
    # =========================
    "gemini-2.5-pro": {
        "type": "text",
        "tiers": [
            {"up_to_tokens": 200000, "input": 1.25, "output": 10.00, "cache": 0.125},
            {"up_to_tokens": float('inf'), "input": 2.50, "output": 15.00, "cache": 0.25}
        ]
    },
    "gemini-2.5-flash": {
        "type": "text",
        "input": 0.30,
        "output": 2.50,
        "cache": 0.03
    },
    "gemini-2.5-flash-lite": {
        "type": "text",
        "input": 0.10,
        "output": 0.40,
        "cache": 0.01
    },
    # =========================
    # Gemini 2.0
    # =========================
    "gemini-2.0-flash": {
        "type": "text",
        "input": 0.10,
        "output": 0.40,
        "cache": 0.025
    },
    "gemini-2.0-flash-lite": {
        "type": "text",
        "input": 0.075,
        "output": 0.30
    },
}

API_MODEL_TO_PRICING_KEY = {
    "gemini-3.1-pro-preview": "gemini-3.1-pro",
    "gemini-3.1-flash-lite-preview": "gemini-3.1-flash-lite",
    "gemini-3-flash-preview": "gemini-3-flash",
    "gemini-2.5-pro": "gemini-2.5-pro",
    "gemini-2.5-flash": "gemini-2.5-flash",
    "gemini-2.5-flash-lite": "gemini-2.5-flash-lite",
    "gemini-2.0-flash": "gemini-2.0-flash",
    "gemini-2.0-flash-lite": "gemini-2.0-flash-lite",
}