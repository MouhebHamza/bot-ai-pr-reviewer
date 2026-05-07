# File: bot/utils/cost_tracker.py
import threading
from bot.utils import ai_pricing

session_token_usage = {}
session_total_cost = 0.0
cost_lock = threading.Lock()

def reset_session_cost():
    global session_token_usage, session_total_cost
    with cost_lock:
        session_token_usage = {}
        session_total_cost = 0.0

def track_cost(api_model: str, in_tokens: int, out_tokens: int):
    global session_token_usage, session_total_cost
    
    pricing_key = ai_pricing.API_MODEL_TO_PRICING_KEY.get(api_model, "gemini-2.5-flash-lite")
    pricing = ai_pricing.MODEL_PRICING.get(pricing_key)
    
    if not pricing:
        return

    cost = 0.0
    if "tiers" in pricing:
        for tier in pricing["tiers"]:
            if in_tokens <= tier["up_to_tokens"]:
                cost += (in_tokens / 1_000_000) * tier["input"]
                cost += (out_tokens / 1_000_000) * tier["output"]
                break
    else:
        cost += (in_tokens / 1_000_000) * pricing.get("input", 0)
        cost += (out_tokens / 1_000_000) * pricing.get("output", 0)
        
    with cost_lock:
        session_total_cost += cost
        if pricing_key not in session_token_usage:
            session_token_usage[pricing_key] = {"in": 0, "out": 0, "cost": 0.0}
        session_token_usage[pricing_key]["in"] += in_tokens
        session_token_usage[pricing_key]["out"] += out_tokens
        session_token_usage[pricing_key]["cost"] += cost

def print_session_cost():
    with cost_lock:
        print(f"\n" + "="*50)
        print("💰 SESSION COST BREAKDOWN")
        print("-" * 50)
        for m, d in session_token_usage.items():
            print(f" 🤖 {m}:")
            print(f"    - Input:  {d['in']:,} tokens")
            print(f"    - Output: {d['out']:,} tokens")
            print(f"    - Cost:   ${d['cost']:.5f}")
        print("-" * 50)
        print(f" 💵 TOTAL SESSION COST: ${session_total_cost:.5f}")
        print("="*50)