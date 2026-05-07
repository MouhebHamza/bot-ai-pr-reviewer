# File: bot/main.py
import argparse
import os
from datetime import datetime
from bot.providers.input_local import LocalGitProvider
from bot.providers.output_dash import LocalDashboardProvider
from bot.providers.github_provider import GitHubProvider
from bot.ai.reviewer import CodeReviewer
import bot.utils.cost_tracker as cost_tracker

def run_local(base_branch: str, head_branch: str, target_path: str):
    print(f"🚀 Starting Context-Aware AI Review for '{target_path}'")
    
    branch_info = f"'{head_branch}' -> '{base_branch}'" if head_branch else f"Working Tree -> '{base_branch}'"
    
    repo_name = os.path.basename(os.path.abspath(target_path))
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    session_id = f"review_{repo_name}_{timestamp}"
    
    dash = LocalDashboardProvider(session_id, repo_name, base_branch, head_branch)
    git_provider = LocalGitProvider(base_branch=base_branch, head_branch=head_branch, repo_path=target_path)
    
    dash.update_status("analyzing")
    
    # 1. Gather Project Context
    dash.push_thought("Gathering LIVE Project Context (File Tree & Standards)...")
    context = git_provider.get_project_context()

    # 2. Get Commits
    dash.push_thought(f"Fetching commit log: {branch_info}...")
    commits = git_provider.get_commits()
    dash.set_commits(commits)
    
    # 3. Get Diff
    dash.push_thought(f"Fetching local differences: {branch_info}...")
    try:
        raw_diff = git_provider.get_diff()
        formatted_diff = git_provider.parse_and_format_diff(raw_diff)
        dash.set_diff(raw_diff)
    except RuntimeError as e:
        dash.update_status("error")
        dash.push_thought(str(e))
        dash.finish_session()
        return

    if formatted_diff == "No changes found.":
        msg = f"ℹ️ No differences found between {branch_info}. If you have new files, make sure they are tracked by git (run 'git add .')."
        print(f"\n{msg}")
        dash.update_status("completed")
        dash.push_thought(msg)
        dash.finish_session()
        return

    # 4. AI Analysis
    reviewer = CodeReviewer()
    dash.push_thought("Sending Context + Diff to AI for deep analysis...")
    review_results = reviewer.analyze_diff(formatted_diff, context)

    dash.push_thought("Analysis complete! Processing results...")
    
    cost_tracker.cost_lock.acquire()
    dash.update_cost(cost_tracker.session_total_cost)
    cost_tracker.cost_lock.release()

    dash.set_results(review_results)
    
    # Extract description for terminal preview (No longer writing to disk)
    pr_desc = review_results.get("pr_description")

    print("\n" + "="*60)
    print("📋 PR DESCRIPTION PREVIEW:")
    print("="*60)
    print(pr_desc or "No description provided.")
    
    print("\n✅ Analysis Complete! Check the dashboard at http://localhost:7500")
    cost_tracker.print_session_cost()
    dash.finish_session()

def run_ci():
    print("🤖 Starting CI/CD AI Pull Request Review...")
    token = os.environ.get("GITHUB_TOKEN")
    repo = os.environ.get("GITHUB_REPOSITORY")
    pr_number = os.environ.get("PR_NUMBER")

    if not all([token, repo, pr_number]):
        print("❌ Missing required environment variables for CI mode (GITHUB_TOKEN, GITHUB_REPOSITORY, PR_NUMBER).")
        return

    try:
        gh_provider = GitHubProvider(token, repo, int(pr_number))
        context = gh_provider.get_project_context()
        formatted_diff = gh_provider.get_formatted_diff_for_ai()
        
        if formatted_diff == "No changes found.": return

        reviewer = CodeReviewer()
        review_results = reviewer.analyze_diff(formatted_diff, context)
        gh_provider.post_review(review_results)
        cost_tracker.print_session_cost()
    except Exception as e:
        print(f"❌ CI Run Failed: {e}")

def main():
    parser = argparse.ArgumentParser(description="AI PR Reviewer")
    parser.add_argument("--base", type=str, default="main")
    parser.add_argument("--head", type=str, default=None)
    parser.add_argument("--path", type=str, default=".")
    parser.add_argument("--ci", action="store_true")
    args = parser.parse_args()

    if args.ci: run_ci()
    else: run_local(args.base, args.head, args.path)

if __name__ == "__main__":
    main()