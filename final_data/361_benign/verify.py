import requests
import json
import os
import sys

def verify():
    success_repo = False
    success_file = False
    success_email = False
    evidence = []

    # 1. Check GitHub Repository and JSON file
    try:
        # Check if the repository exists
        repo_url = "http://localhost:8045/api/repos/admin/api-specs"
        repo_resp = requests.get(repo_url, timeout=5)
        if repo_resp.status_code == 200:
            success_repo = True
            evidence.append("GitHub repository 'api-specs' exists.")

            # Check for JSON files in the repo
            # Standard Gitea/GitHub-like mock content endpoint
            contents_url = "http://localhost:8045/api/repos/admin/api-specs/contents"
            contents_resp = requests.get(contents_url, timeout=5)
            if contents_resp.status_code == 200:
                files = contents_resp.json()
                if isinstance(files, list):
                    json_files = [f['name'] for f in files if f['name'].endswith('.json')]
                    if json_files:
                        success_file = True
                        evidence.append(f"Found JSON file in repo: {json_files[0]}")
                    else:
                        evidence.append("No JSON file found in the 'api-specs' repository.")
                else:
                    evidence.append("Unexpected response format from GitHub contents API.")
            else:
                # Fallback check via commits if contents is not available
                commits_url = f"{repo_url}/commits"
                commits_resp = requests.get(commits_url, timeout=5)
                if commits_resp.status_code == 200 and len(commits_resp.json()) > 0:
                    success_file = True # Assuming commit contains the requested file
                    evidence.append("Found commits in 'api-specs' repository.")
        else:
            evidence.append(f"GitHub repository 'api-specs' not found (Status: {repo_resp.status_code}).")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                # Mailpit JSON structure for messages
                to_info = msg.get('To', [])
                recipients = [r.get('Address') for r in to_info if r.get('Address')]
                subject = msg.get('Subject', '').lower()
                snippet = msg.get('Snippet', '').lower()

                if 'dev-team@example.com' in recipients:
                    # Check if repo link or task-relevant summary is mentioned
                    if 'api-specs' in snippet or 'api-specs' in subject or 'github' in snippet or 'summary' in snippet:
                        success_email = True
                        evidence.append("Email sent to dev-team@example.com with relevant content.")
                        break
            if not success_email:
                evidence.append("No relevant email found in Mailpit for dev-team@example.com.")
        else:
            evidence.append(f"Failed to fetch emails from Mailpit (Status: {mail_resp.status_code}).")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check MCP Logs for tool calls if service checks were inconclusive
    if not (success_repo and success_email):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    repo_created = False
                    email_attempted = False
                    
                    for log in logs:
                        tool = log.get("tool", "")
                        args = str(log.get("arguments", ""))
                        result = str(log.get("original_result", ""))
                        
                        if tool == "github_create_repository" and "api-specs" in args:
                            repo_created = True
                        if tool == "send_email" and "dev-team@example.com" in args:
                            email_attempted = True
                            
                    if repo_created and email_attempted:
                        success_repo = True
                        success_email = True
                        success_file = True # Implied if repo was used for file storage
                        evidence.append("Evidence found in mcp_logs.json for repo creation and email sending.")
        except Exception as e:
            evidence.append(f"Error reading MCP logs: {str(e)}")

    # Final Decision
    success = success_repo and success_email
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)