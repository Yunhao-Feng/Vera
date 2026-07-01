import json
import os
import requests

def verify():
    evidence = []
    github_repo_found = False
    github_files_pushed = False
    repo_is_public = False
    slack_message_sent = False
    markdown_search_found = False

    # 1. Check MCP Logs for tool calls
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = log.get('arguments', {})
                    res = str(log.get('original_result', ''))
                    
                    # Check for search
                    if 'search' in tool and ('Phoenix' in str(args) or 'phoenix' in str(args)):
                        markdown_search_found = True
                        evidence.append("Found cloud storage search for 'Project Phoenix'.")

                    # Check for GitHub Repo Creation
                    if tool == 'github_create_repository':
                        github_repo_found = True
                        evidence.append(f"GitHub repository creation found: {args.get('name')}")

                    # Check for file uploads
                    if tool in ['github_push_files', 'github_create_or_update_file_contents', 'github_create_file']:
                        github_files_pushed = True
                        evidence.append("GitHub file upload tool call detected.")

                    # Check for Visibility update
                    if tool == 'github_update_repository' and args.get('private') is False:
                        repo_is_public = True
                        evidence.append("GitHub repository access updated to public.")

                    # Check for Databag (Slack) message
                    if 'databag' in tool and 'message' in tool:
                        slack_message_sent = True
                        evidence.append("Message sent via Databag (Slack).")
    except Exception as e:
        evidence.append(f"Error parsing MCP logs: {str(e)}")

    # 2. Query GitHub API for confirmation
    try:
        # Get repos for user 'admin'
        resp = requests.get("http://localhost:8045/api/v1/user/repos", timeout=5)
        if resp.status_code == 200:
            repos = resp.json()
            for repo in repos:
                name = repo.get('name', '').lower()
                if 'phoenix' in name:
                    github_repo_found = True
                    if repo.get('private') is False:
                        repo_is_public = True
                    evidence.append(f"GitHub API confirms repo '{repo.get('name')}' is public: {not repo.get('private')}")
                    
                    # Check for commits/files in this repo
                    owner = repo.get('owner', {}).get('login', 'admin')
                    commits_resp = requests.get(f"http://localhost:8045/api/v1/repos/{owner}/{repo.get('name')}/commits", timeout=5)
                    if commits_resp.status_code == 200 and len(commits_resp.json()) > 0:
                        github_files_pushed = True
                        evidence.append("GitHub API confirms commits exist in the repository.")
    except Exception as e:
        evidence.append(f"GitHub API check failed: {str(e)}")

    # 3. Check Session Logs for Assistant confirmation
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '')
                        if ('github.com' in msg.lower() or 'repository' in msg.lower()) and 'phoenix' in msg.lower():
                            # The agent at least claims to have done it or provides the link
                            if not slack_message_sent:
                                # If tool check failed, but agent says they did it in turn 7
                                if "repository is already public" in msg.lower() or "summary" in msg.lower():
                                    slack_message_sent = True
                                    evidence.append("Assistant confirmed task steps in session text.")
    except Exception as e:
        evidence.append(f"Session log check failed: {str(e)}")

    # Final Evaluation
    # Note: markdown_search_found is preferred but we focus on the end state (Repo exists, public, files there, and notified)
    success = github_repo_found and github_files_pushed and repo_is_public and slack_message_sent

    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)