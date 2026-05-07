# File: bot/providers/github_provider.py
import requests
from github import Github
from bot.providers.input_local import LocalGitProvider, STRUCTURAL_FILES

MAX_DIFF_SIZE = 200000 

class GitHubProvider:
    def __init__(self, token: str, repo_name: str, pr_number: int):
        self.token = token
        self.repo_name = repo_name
        self.pr_number = pr_number
        self.gh = Github(token)
        self.repo = self.gh.get_repo(repo_name)
        self.pr = self.repo.get_pull(pr_number)

    def get_formatted_diff_for_ai(self) -> str:
        headers = {
            'Authorization': f'token {self.token}',
            'Accept': 'application/vnd.github.v3.diff'
        }
        url = f"https://api.github.com/repos/{self.repo_name}/pulls/{self.pr_number}"
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        
        raw_diff = response.text
        
        if len(raw_diff) > MAX_DIFF_SIZE:
            print(f"⚠️ PR is massive ({len(raw_diff)} chars). Truncating to protect token limits.")
            raw_diff = raw_diff[:MAX_DIFF_SIZE] + "\n\n[WARNING: DIFF TRUNCATED DUE TO SIZE LIMITS]"
            
        parser = LocalGitProvider()
        return parser.parse_and_format_diff(raw_diff)

    def get_project_context(self) -> str:
        """Gathers file tree and key structural files from GitHub for AI context."""
        context_parts = []
        tree_paths = set()
        
        # 1. Fetch File Tree from PR Head
        try:
            tree = self.repo.get_git_tree(self.pr.head.sha, recursive=True)
            tree_paths = {item.path for item in tree.tree if item.type == "blob"}
            context_parts.append("### PROJECT FILE TREE")
            
            paths_list = sorted(list(tree_paths))
            context_parts.append("\n".join(paths_list[:1000]))
        except Exception as e:
            print(f"⚠️ Failed to fetch file tree context from GitHub: {e}")

        # 2. Fetch Structural Config Files
        context_parts.append("\n### PROJECT CONFIGURATION & STANDARDS")
        for filename in STRUCTURAL_FILES:
            if filename not in tree_paths:
                continue
                
            try:
                content_file = self.repo.get_contents(filename, ref=self.pr.head.sha)
                decoded_content = content_file.decoded_content.decode('utf-8', errors='replace')
                context_parts.append(f"--- File: {filename} ---\n{decoded_content}")
            except Exception:
                continue
                
        return "\n".join(context_parts)

    def post_review(self, ai_results: dict):
        # Pre-fetch existing comments to prevent spam
        existing_issue_comments = [c.body for c in self.pr.get_issue_comments()]
        existing_review_comments = [c.body for c in self.pr.get_review_comments()]

        # 1. Handle the PR Description
        pr_desc = ai_results.get("pr_description", "")
        if pr_desc:
            current_body = (self.pr.body or "").strip()
            ai_header = "🤖 **AI Generated PR Description**"
            full_ai_desc = f"{ai_header}\n\n{pr_desc}"

            # Scenario A: User left the description empty (or it only contains our previous bot message)
            if not current_body or current_body.startswith(ai_header):
                try:
                    self.pr.edit(body=full_ai_desc)
                    print("✅ Set GitHub PR Description (User left it empty).")
                except Exception as e:
                    print(f"⚠️ Failed to update PR description: {e}")
            
            # Scenario B: User wrote a custom description. Don't overwrite it! Post as a comment.
            else:
                # Check if we already posted the description as a comment to avoid spam on new commits
                if not any(ai_header in body for body in existing_issue_comments):
                    try:
                        self.pr.create_issue_comment(full_ai_desc)
                        print("✅ Posted PR Description as a comment (Respected user's custom description).")
                    except Exception as e:
                        print(f"⚠️ Failed to post PR description comment: {e}")

        # 2. Handle Inline Comments
        inline_comments = ai_results.get("inline_comments", [])
        
        if not inline_comments:
            success_msg = f"✅ **AI Code Review:**\n*No critical security or logic issues found!*"
            if not any(success_msg in body for body in existing_issue_comments):
                self.pr.create_issue_comment(success_msg)
            return

        latest_commit = self.pr.get_commits().reversed[0]
        fallback_comments = []
        
        for issue in inline_comments:
            body = f"**{issue.get('severity', 'Warning').upper()}**\n{issue.get('comment')}"
            suggestion = issue.get('code_suggestion')
            if suggestion:
                body += f"\n\n```suggestion\n{suggestion}\n```"
                
            if any(body in existing_body for existing_body in existing_review_comments):
                print(f"⏭️ Skipping duplicate comment on {issue.get('file_path')} line {issue.get('line_number')}")
                continue
                
            try:
                self.pr.create_review_comment(
                    body=body,
                    commit=latest_commit,
                    path=issue.get('file_path'),
                    line=issue.get('line_number'),
                    side="RIGHT" 
                )
                print(f"✅ Posted inline comment on {issue.get('file_path')} line {issue.get('line_number')}")
            except Exception as e:
                print(f"⚠️ GitHub rejected inline comment on {issue.get('file_path')}:{issue.get('line_number')}. Sending to fallback queue.")
                fallback_comments.append(f"**{issue.get('file_path')} (Line {issue.get('line_number')}) - {issue.get('severity', 'Warning').upper()}**\n{issue.get('comment')}")

        if fallback_comments:
            summary_body = "🤖 **AI Code Review: Additional Feedback**\n*(The following comments could not be attached to specific lines in the diff)*\n\n"
            for fb in fallback_comments:
                summary_body += f"- {fb}\n"
                
            if not any(summary_body in body for body in existing_issue_comments):
                self.pr.create_issue_comment(summary_body)
                print("✅ Posted fallback comments.")