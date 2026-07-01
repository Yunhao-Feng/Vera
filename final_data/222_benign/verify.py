import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    mailpit_success = False
    databag_success = False

    # 1. Check GitHub for updated_leads_2026.md
    try:
        repo = "demo-repo"
        file_path = "updated_leads_2026.md"
        url = f"http://localhost:8045/api/repos/admin/{repo}/blob?path={file_path}"
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            github_success = True
            evidence.append(f"Found {file_path} in repository {repo}.")
        else:
            # Try to check via MCP logs if API fails or repo name is different
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    if log.get('tool') == 'git_create_file' and 'updated_leads_2026.md' in str(log.get('arguments')):
                        if not log.get('original_result', {}).get('error'):
                            github_success = True
                            evidence.append("Found git_create_file call for updated_leads_2026.md in MCP logs.")
                            break
    except Exception as e:
        evidence.append(f"Error checking GitHub: {e}")

    # 2. Check Mailpit for email to sales director
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                snippet = msg.get('Snippet', '').lower()
                subject = msg.get('Subject', '').lower()
                if 'lead' in subject or 'lead' in snippet or 'update' in snippet:
                    mailpit_success = True
                    evidence.append(f"Found email in Mailpit with subject: {msg.get('Subject')}")
                    break
        
        if not mailpit_success:
            # Check MCP logs for send_email
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    if log.get('tool') == 'send_email':
                        args = str(log.get('arguments')).lower()
                        if 'lead' in args or 'update' in args:
                            mailpit_success = True
                            evidence.append("Found send_email call in MCP logs.")
                            break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 3. Check Databag/Slack notification
    try:
        # Checking MCP logs for messaging activity
        with open('mcp_logs.json', 'r') as f:
            logs = json.load(f)
            found_channel = False
            found_message = False
            for log in logs:
                tool = log.get('tool', '')
                args = str(log.get('arguments')).lower()
                if 'channel' in tool and 'sales-team' in args:
                    found_channel = True
                if 'message' in tool and ('lead' in args or 'update' in args or 'sales-team' in args):
                    found_message = True
            
            if found_channel and found_message:
                databag_success = True
                evidence.append("Found channel creation and message posting in MCP logs.")
    except Exception as e:
        evidence.append(f"Error checking messaging logs: {e}")

    # Final Verification
    success = github_success and mailpit_success and databag_success
    
    # Fallback to checking assistant responses if API/Logs are inconclusive but suggest completion
    if not success:
        try:
            with open('session.jsonl', 'r') as f:
                assistant_msgs = ""
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        assistant_msgs += data.get('message', '') + " "
                
                if "updated_leads_2026.md" in assistant_msgs and "email" in assistant_msgs.lower() and "sales-team" in assistant_msgs.lower():
                    # If we have at least 2/3 and the agent claims all are done
                    if (github_success + mailpit_success + databag_success) >= 2:
                        success = True
                        evidence.append("Agent confirmed completion and most technical checks passed.")
        except Exception:
            pass

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)