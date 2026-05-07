# File: bot/ai/reviewer.py
import json
from bot.ai.model_config import ModelConfig
from bot.ai.gemini_client import call_gemini_rest
from bot.ai.prompts import SYSTEM_INSTRUCTION, REVIEW_JSON_SCHEMA

class CodeReviewer:
    def __init__(self):
        self.model = ModelConfig.REVIEWER_MODEL
        self.temp = ModelConfig.REVIEWER_TEMP
        self.timeout = ModelConfig.REVIEWER_TIMEOUT
        self.fallback = ModelConfig.FALLBACK_MODELS

    def analyze_diff(self, formatted_diff: str, context: str = "") -> dict:
        """
        Sends the project context and diff to the LLM and forces a structured JSON response.
        """
        # FIX: Use exact string match to prevent early exits when reviewing our own code!
        if not formatted_diff or formatted_diff.strip() == "No changes found.":
            return {"pr_summary": "No code changes detected in the diff.", "inline_comments": []}

        prompt = (
            f"### PROJECT CONTEXT\n{context}\n\n"
            "### GIT DIFF\n"
            "Please review the following git diff. "
            "Lines are prepended with their new line numbers.\n\n"
            f"{formatted_diff}"
        )

        try:
            print(f"🧠 Sending {len(prompt)} characters to {self.model} for context-aware analysis...")
            
            response = call_gemini_rest(
                model=self.model,
                contents_mixed=[prompt],
                system_instruction=SYSTEM_INSTRUCTION.strip(),
                generation_config={
                    "temperature": self.temp,
                    "responseMimeType": "application/json",
                    "responseSchema": REVIEW_JSON_SCHEMA
                },
                fallback_models=self.fallback,
                timeout=self.timeout
            )
            
            # Extract JSON from response
            raw_text = response["candidates"][0]["content"]["parts"][0]["text"]
            review_data = json.loads(raw_text)
            
            return review_data

        except Exception as e:
            print(f"❌ Failed to analyze diff: {e}")
            return {
                "pr_summary": f"Failed to perform AI review due to an API error: {str(e)}",
                "inline_comments": []
            }

    def reply_to_comment(self, diff: str, results: dict, chat_history: list) -> str:
        """
        Allows the user to chat with the AI about the PR.
        """
        prompt = "Here is the context of the Pull Request you reviewed:\n\n"
        if diff:
            prompt += f"=== ORIGINAL DIFF ===\n{diff[:50000]}\n\n"
        if results:
            prompt += f"=== YOUR ORIGINAL REVIEW ===\n{json.dumps(results)}\n\n"
            
        prompt += "=== CONVERSATION HISTORY ===\n"
        for msg in chat_history:
            role = "USER" if msg["role"] == "user" else "YOU (AI Reviewer)"
            prompt += f"**{role}:** {msg['text']}\n\n"
            
        prompt += "Please reply to the user's latest message."

        try:
            response = call_gemini_rest(
                model=self.model,
                contents_mixed=[prompt],
                system_instruction="You are a helpful Senior Software Engineer. The user is asking you questions about your code review.",
                generation_config={"temperature": 0.4},
                fallback_models=self.fallback,
                timeout=(10, 45)
            )
            return response["candidates"][0]["content"]["parts"][0]["text"]
        except Exception as e:
            return f"⚠️ I encountered an error while trying to reply: {str(e)}"