# File: bot/ai/model_config.py

class ModelConfig:
    """
    Centralized configuration for the AI PR Reviewer model selections, 
    timeouts, temperatures, and dynamic failover queues.
    """

    # ==========================================
    # 1. PRIMARY REVIEWER
    # ==========================================
    # Role: Reads the git diff, identifies logic/security flaws, and outputs strict JSON.
    # Needs: Large context window, strong reasoning, and strict schema adherence.
    
    REVIEWER_MODEL: str = 'gemini-3.1-pro-preview'
    
    # Low temperature (0.2) is critical so the model doesn't hallucinate line numbers or break the JSON schema.
    REVIEWER_TEMP: float = 0.2
    
    # Timeouts (Connect, Read). Large diffs take time to process, so we give it 90 seconds.
    REVIEWER_TIMEOUT: tuple = (15, 90) 
    
    # ==========================================
    # 2. FAILOVER QUEUE
    # ==========================================
    # If the primary model hits a rate limit (HTTP 429) or times out, the client 
    # will automatically pop the next model from this list and retry.
    
    FALLBACK_MODELS: list[str] = [
        'gemini-3.1-flash-lite-preview',        
        'gemini-2.5-flash-lite',  # Cheaper, faster fallback
    ]