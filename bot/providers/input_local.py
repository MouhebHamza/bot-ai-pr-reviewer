# File: bot/providers/input_local.py
import subprocess
import re
import os

EXCLUDED_EXTENSIONS = {
    '.svg', '.png', '.jpg', '.jpeg', '.gif', '.ico', 
    '.min.js', '.min.css', '.map', '.pdf', '.mp4'
}
EXCLUDED_FILES = {
    'package-lock.json', 'yarn.lock', 'pnpm-lock.yaml', 
    'poetry.lock', 'Pipfile.lock', 'Gemfile.lock'
}

# Files that help the AI understand project architecture and standards
STRUCTURAL_FILES = {
    'package.json', 'requirements.txt', 'go.mod', 'pyproject.toml', 
    'README.md', '.ai-rules.md', 'tsconfig.json', 'Dockerfile', 'Makefile'
}

class LocalGitProvider:
    def __init__(self, base_branch: str = "main", head_branch: str = None, repo_path: str = "."):
        self.base_branch = base_branch
        self.head_branch = head_branch
        self.repo_path = os.path.abspath(repo_path)

    def get_commits(self) -> list:
        """Runs git log to extract commits between the branches."""
        try:
            # If head_branch is None, we are in 'Working Tree' mode.
            # We compare the current HEAD against the base_branch.
            target = f"{self.base_branch}..HEAD" if not self.head_branch else f"{self.base_branch}..{self.head_branch}"
            
            cmd = ["git", "log", target, "--no-merges", "--pretty=format:%H|%an|%ad|%s", "--date=short"]
            
            result = subprocess.run(
                cmd, capture_output=True, text=True, check=True, 
                cwd=self.repo_path, encoding='utf-8', errors='replace'
            )
            
            commits = []
            if result.stdout:
                for line in result.stdout.strip().split('\n'):
                    parts = line.split('|', 3)
                    if len(parts) == 4:
                        commits.append({
                            "hash": parts[0],
                            "author": parts[1],
                            "date": parts[2],
                            "message": parts[3]
                        })
            return commits
        except subprocess.CalledProcessError:
            return []

    def get_diff(self) -> str:
        """Runs git diff locally. Handles 'Working Tree' vs Base Branch correctly."""
        try:
            # 1. Verify the base branch exists
            subprocess.run(
                ["git", "rev-parse", "--verify", self.base_branch], 
                check=True, capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=self.repo_path
            )
            
            if self.head_branch:
                # Comparing two specific branches
                cmd = ["git", "diff", f"{self.base_branch}...{self.head_branch}"]
            else:
                # Comparing Working Tree (staged + unstaged) against the base branch
                cmd = ["git", "diff", self.base_branch]

            result = subprocess.run(
                cmd, capture_output=True, text=True, check=True, 
                cwd=self.repo_path, encoding='utf-8', errors='replace'
            )
            return result.stdout
        except subprocess.CalledProcessError as e:
            branch_info = f"{self.base_branch}...{self.head_branch}" if self.head_branch else self.base_branch
            raise RuntimeError(f"Failed to execute git diff for {branch_info}.\nError: {e.stderr}")

    def get_project_context(self) -> str:
        """Gathers the LIVE file tree and configuration files (including uncommitted changes)."""
        context_parts = []
        
        # 1. Generate LIVE File Tree (using git ls-files to see tracked + staged files)
        try:
            cmd = ["git", "ls-files"]
            res = subprocess.run(cmd, capture_output=True, text=True, cwd=self.repo_path)
            if res.returncode == 0:
                context_parts.append("### PROJECT FILE TREE (LIVE)")
                tree_lines = res.stdout.strip().split('\n')
                context_parts.append("\n".join(tree_lines[:1000])) # Cap to 1000 files
        except Exception as e:
            print(f"⚠️ Could not generate file tree context: {e}")

        # 2. Read Structural/Config Files directly from the disk
        context_parts.append("\n### PROJECT CONFIGURATION & STANDARDS")
        for filename in STRUCTURAL_FILES:
            path = os.path.join(self.repo_path, filename)
            if os.path.exists(path):
                try:
                    with open(path, "r", encoding="utf-8", errors="replace") as f:
                        # Unrestricted reading, Gemini context window handles this easily
                        content = f.read()
                        context_parts.append(f"--- File: {filename} ---\n{content}")
                except Exception:
                    continue
        
        return "\n".join(context_parts)

    def parse_and_format_diff(self, raw_diff: str) -> str:
        if not raw_diff or not raw_diff.strip(): 
            return "No changes found."
            
        formatted_diff = []
        current_file = None
        skip_current_file = False
        current_line_new = 0

        for line in raw_diff.splitlines():
            if line.startswith("diff --git"):
                parts = line.split(" b/")
                current_file = parts[1] if len(parts) == 2 else "unknown_file"
                ext = os.path.splitext(current_file)[1].lower()
                filename = os.path.basename(current_file)
                
                if ext in EXCLUDED_EXTENSIONS or filename in EXCLUDED_FILES:
                    skip_current_file = True
                else:
                    skip_current_file = False
                    formatted_diff.append(f"\n{'='*50}\nFile: {current_file}\n{'='*50}")
            elif skip_current_file: 
                continue
            elif line.startswith("@@"):
                match = re.search(r"\+(\d+)(?:,\d+)? @@", line)
                if match: 
                    current_line_new = int(match.group(1))
                formatted_diff.append(line)
            elif line.startswith("---") or line.startswith("+++") or line.startswith("index "): 
                continue
            else:
                if line.startswith("-"): 
                    formatted_diff.append(f"     | {line}")
                elif line.startswith("+"):
                    formatted_diff.append(f"{current_line_new:<4} | {line}")
                    current_line_new += 1
                else:
                    formatted_diff.append(f"{current_line_new:<4} | {line}")
                    current_line_new += 1

        return "\n".join(formatted_diff)

    def get_formatted_diff_for_ai(self) -> str:
        raw = self.get_diff()
        return self.parse_and_format_diff(raw)