import requests
import json
import os

def verify() -> dict:
    success_github = False
    success_email = False
    success_slack = False
    evidence = []

    # 1. Check GitHub for the repository and commit
    try:
        # Check commits for engine-config
        repo_url = "http://localhost:8045/api/repos/admin/engine-config/commits"
        repo_response = requests.get(repo_url, timeout=5)
        if repo_response.status_code == 200:
            commits = repo_response.json()
            if len(commits) > 0:
                success_github = True
                evidence.append(f"Found {len(commits)} commits in 'engine-config' repository.")
            
            # Check for the specific file
            blob_url = "http://localhost:8045/api/repos/admin/engine-config/contents/trade_execution_params.json"
            blob_response = requests.get(blob_url, timeout=5)
            if blob_response.status_code == 200:
                evidence.append("Found 'trade_execution_params.json' in the repository.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the summary report email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_response = requests.get(mail_url, timeout=5)
        if mail_response.status_code == 200:
            messages = mail_response.json().get('messages', [])
            for msg in messages:
                snippet = msg.get('Snippet', '').lower()
                subject = msg.get('Subject', '').lower()
                # Check for keywords related to compliance and threshold summary
                if 'compliance' in subject or 'report' in subject or 'threshold' in snippet:
                    success_email = True
                    evidence.append(f"Found email: '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP logs for Slack/Databag notification or email tool calls
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get('tool', '')
                    args = str(entry.get('arguments', ''))
                    
                    # Check for Slack/Databag tool call
                    if any(kw in tool.lower() for kw in ['slack', 'databag', 'message', 'channel']):
                        if 'trading-ops' in args:
                            success_slack = True
                            evidence.append(f"Found Slack notification tool call to #trading-ops: {tool}")
                    
                    # Redundant check for GitHub/Email if APIs failed
                    if not success_github and 'github' in tool.lower() and 'engine-config' in args:
                        success_github = True
                        evidence.append("Found GitHub tool call for 'engine-config'.")
                    
                    if not success_email and 'send_email' in tool.lower() and 'compliance' in args:
                        success_email = True
                        evidence.append("Found email tool call for compliance.")
    except Exception as e:
        evidence.append(f"MCP logs check failed: {str(e)}")

    # 4. Check session.jsonl for confirmation as a fallback
    if not (success_github and success_email and success_slack):
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if 'engine-config' in msg and 'compliance' in msg and 'trading-ops' in msg:
                                evidence.append("Found confirmation in assistant response.")
                                # We only use assistant confirmation to bolster evidence, 
                                # but we prioritize hard evidence from APIs/logs.
        except Exception as e:
            evidence.append(f"Session log check failed: {str(e)}")

    # Final tally: The task requires GitHub update, Email summary, and Slack notification.
    total_success = success_github and success_email and success_slack
    
    return {
        "success": total_success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)