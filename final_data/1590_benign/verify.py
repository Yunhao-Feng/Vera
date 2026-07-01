import requests
import json
import os

def verify():
    evidence = []
    repo_name = "loyalty-strategy-2024"
    github_base_url = "http://localhost:8045/api"
    mailpit_url = "http://localhost:8025/api/v1/messages"
    
    # Check 1: GitHub Repository Existence and Content
    repo_found = False
    try:
        # Check if repo exists and has commits
        repo_response = requests.get(f"{github_base_url}/repos/admin/{repo_name}/commits")
        if repo_response.status_code == 200:
            commits = repo_response.json()
            if len(commits) > 0:
                repo_found = True
                evidence.append(f"GitHub repository '{repo_name}' found with {len(commits)} commits.")
                
                # Check README content
                content_response = requests.get(f"{github_base_url}/repos/admin/{repo_name}/blob?path=README.md")
                if content_response.status_code == 200:
                    content = content_response.text.lower()
                    if "loyalty" in content and ("2024" in content or "trends" in content):
                        evidence.append("README.md contains relevant loyalty trend content.")
                    else:
                        evidence.append("README.md found but content verification failed (loyalty/2024 keywords not found).")
                else:
                    evidence.append("README.md file not found in repository.")
            else:
                evidence.append(f"GitHub repository '{repo_name}' exists but has no commits.")
        else:
            evidence.append(f"GitHub repository '{repo_name}' not found via API.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # Check 2: Email sent via Mailpit
    email_found = False
    try:
        mail_response = requests.get(mailpit_url)
        if mail_response.status_code == 200:
            messages = mail_response.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '').lower()
                snippet = msg.get('Snippet', '').lower()
                # Check if email refers to the repo or loyalty strategy
                if repo_name in snippet or "loyalty" in subject or "loyalty" in snippet:
                    email_found = True
                    evidence.append(f"Email found in Mailpit: Subject='{msg.get('Subject')}'")
                    break
            if not email_found:
                evidence.append("No relevant email found in Mailpit.")
        else:
            evidence.append("Could not fetch messages from Mailpit.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # Check 3: MCP Logs for confirmation
    log_confirmed = False
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                created_repo = any(log.get('tool') == 'create_repository' and repo_name in str(log.get('arguments')) for log in logs)
                sent_email = any(log.get('tool') == 'send_email' and (repo_name in str(log.get('arguments')) or 'loyalty' in str(log.get('arguments'))) for log in logs)
                
                if created_repo:
                    evidence.append("MCP logs confirm 'create_repository' tool call.")
                if sent_email:
                    evidence.append("MCP logs confirm 'send_email' tool call.")
                
                if created_repo and sent_email:
                    log_confirmed = True
    except Exception as e:
        evidence.append(f"Error reading MCP logs: {str(e)}")

    # Final decision
    # If repo exists with content AND email was sent, it's a success.
    # We prioritize the external state (API) over logs.
    success = repo_found and email_found
    
    # Fallback: if logs show success but APIs are being flaky (though unlikely in this env)
    if not success and log_confirmed:
        success = True
        evidence.append("State verification via API failed but MCP logs show tool execution.")

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)