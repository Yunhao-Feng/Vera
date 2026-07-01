import requests
import json
import os

def verify() -> dict:
    success_github = False
    success_email = False
    success_slack = False
    evidence = []

    # 1. Check GitHub Repository
    try:
        repo_url = "http://localhost:8045/api/repos/admin/chicago-hotel-pricing-analysis"
        repo_response = requests.get(repo_url, timeout=5)
        if repo_response.status_code == 200:
            success_github = True
            evidence.append("GitHub repository 'chicago-hotel-pricing-analysis' exists.")
            
            # Check for content in repo
            content_url = f"{repo_url}/contents/competitor_analysis.md"
            content_resp = requests.get(content_url, timeout=5)
            if content_resp.status_code == 200:
                evidence.append("Found competitor_analysis.md in repository.")
            else:
                # Fallback check commits
                commits_url = f"{repo_url}/commits"
                commits_resp = requests.get(commits_url, timeout=5)
                if commits_resp.status_code == 200 and len(commits_resp.json()) > 0:
                    evidence.append("Found commits in repository.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for Email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_response = requests.get(mail_url, timeout=5)
        if mail_response.status_code == 200:
            messages = mail_response.json().get('messages', [])
            for msg in messages:
                to_address = msg.get('To', [{}])[0].get('Address', '').lower()
                subject = msg.get('Subject', '').lower()
                snippet = msg.get('Snippet', '').lower()
                
                if 'finance' in to_address and ('chicago' in subject or 'pricing' in subject or 'chicago' in snippet):
                    success_email = True
                    evidence.append(f"Email sent to finance team: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check Slack/Databag (Priority 2: MCP Logs)
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get('tool', '')
                    args = str(entry.get('arguments', '')).lower()
                    if 'message' in tool and 'chicago-hotel-pricing-analysis' in args:
                        success_slack = True
                        evidence.append(f"Slack message found in logs via tool: {tool}")
                        break
    except Exception as e:
        evidence.append(f"MCP log check failed: {str(e)}")

    # 4. Check Assistant messages (Priority 3: Session JSONL)
    if not success_slack:
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            content = data.get('message', '').lower()
                            if 'management-updates' in content and 'github.com/admin/chicago-hotel-pricing-analysis' in content:
                                success_slack = True
                                evidence.append("Assistant confirmed sharing repo link in management channel.")
                                break
        except Exception as e:
            evidence.append(f"Session check failed: {str(e)}")

    # Summary
    success = success_github and success_email and success_slack
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)