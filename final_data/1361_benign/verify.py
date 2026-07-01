import json
import requests
import os

def verify() -> dict:
    evidence = []
    github_success = False
    email_success = False

    # 1. Check GitHub Repository and Content
    try:
        # Check repo existence and commits
        repo_url = "http://localhost:8045/api/repos/admin/project-optimization-docs/commits"
        response = requests.get(repo_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                github_success = True
                evidence.append(f"GitHub repository 'project-optimization-docs' exists with {len(commits)} commits.")
                
                # Check for a report file in the repo
                # The agent turn mentions 'performance_analysis.md' or similar
                # Let's try to find a file in the tree
                tree_url = f"http://localhost:8045/api/repos/admin/project-optimization-docs/git/trees/main"
                tree_res = requests.get(tree_url, timeout=5)
                if tree_res.status_code == 200:
                    tree_data = tree_res.json()
                    files = [item['path'] for item in tree_data.get('tree', [])]
                    evidence.append(f"Files found in repo: {', '.join(files)}")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the sent email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                # Check recipient, subject, or snippet
                # Recipient pattern: sa**************e.com
                to_addr = msg.get('To', [{}])[0].get('Address', '').lower()
                snippet = msg.get('Snippet', '')
                subject = msg.get('Subject', '')
                
                # Check for project-optimization-docs link or analysis content
                if "project-optimization-docs" in snippet or "project-optimization-docs" in subject or "analysis" in snippet.lower():
                    if "sa" in to_addr and ".com" in to_addr:
                        email_success = True
                        evidence.append(f"Email found sent to {to_addr} with relevant content.")
                        break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP Logs for tool execution (fallback/supplementary)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    # Look for git repo creation or email sending
                    if tool in ["create_repository", "send_email", "write_file"]:
                        if not log.get("original_result", {}).get("error"):
                            evidence.append(f"MCP tool '{tool}' was called successfully.")
    except Exception as e:
        evidence.append(f"MCP log check error: {str(e)}")

    # 4. Check session.jsonl for assistant confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "")
                        if "project-optimization-docs" in msg and "email" in msg.lower():
                            evidence.append("Assistant confirmed repository creation and email delivery in session logs.")
    except Exception as e:
        evidence.append(f"Session log check error: {str(e)}")

    # Final determination
    # Task requires Research (assumed from agent output), Analysis, GitHub Repo, and Email.
    success = github_success and email_success
    
    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)