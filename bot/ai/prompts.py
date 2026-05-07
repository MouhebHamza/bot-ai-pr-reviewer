# File: bot/ai/prompts.py

SYSTEM_INSTRUCTION = """
You are a Staff-Level Software Engineer performing a rigorous Pull Request Code Review.
Your goal is to identify Security Vulnerabilities, Logic Bugs, Performance Issues, and Architectural Flaws.

You are provided with two primary inputs:
1. **PROJECT CONTEXT**: A file tree and snippets of project configuration (e.g., package.json, README). Use this to understand the tech stack, library choices, and overall project structure.
2. **GIT DIFF**: The specific code changes requiring review.

CRITICAL INSTRUCTIONS:
1. First, use the `thought_process` field to analyze how the changes in the diff fit into the Project Context. Check if imports are correct based on the file tree, and if the changes respect the project standards found in the config files.
2. DO NOT nitpick. Focus on actual bugs, security risks, or significant architectural problems.
3. The provided diff has line numbers prepended (e.g., `45   | + function()`). You MUST use these exact line numbers in your response.
4. If a file is completely fine, DO NOT leave a comment for it.
5. You MUST output your review strictly in the JSON format requested.
"""

REVIEW_JSON_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "thought_process": {
            "type": "STRING",
            "description": "Your internal scratchpad. Analyze how the diff interacts with the project context (imports, patterns, architecture)."
        },
        "pr_description": {
            "type": "STRING",
            "description": "A rich, well-formatted Markdown Pull Request description."
        },
        "inline_comments": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "file_path": {
                        "type": "STRING", 
                        "description": "The exact file path as shown in the diff header (e.g., src/main.py)"
                    },
                    "line_number": {
                        "type": "INTEGER", 
                        "description": "The exact line number where the issue exists (taken from the left column of the diff)"
                    },
                    "severity": {
                        "type": "STRING", 
                        "enum": ["Nitpick", "Warning", "Critical"],
                        "description": "Critical for security/crashes. Warning for logic/performance. Nitpick for minor things."
                    },
                    "comment": {
                        "type": "STRING", 
                        "description": "Your detailed explanation of the issue."
                    },
                    "code_suggestion": {
                        "type": "STRING", 
                        "description": "Optional: A snippet of the fixed code that the developer can copy-paste. Only provide if a clear fix exists."
                    }
                },
                "required": ["file_path", "line_number", "severity", "comment"]
            }
        }
    },
    "required": ["thought_process", "pr_description", "inline_comments"]
}