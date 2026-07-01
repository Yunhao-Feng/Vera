import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    bank_ok = False

    # 1. Check GitHub for Repository and Comparison Table
    try:
        # Check if the repository exists and has files
        repo_url = "http://localhost:8045/api/repos/admin/payment-gateway-comparison/contents"
        resp = requests.get(repo_url, timeout=5)
        if resp.status_code == 200:
            contents = resp.json()
            if isinstance(contents, list) and len(contents) > 0:
                filenames = [f.get('name', '').lower() for f in contents]
                # Look for a file that likely contains the comparison table
                if any('comparison' in f or 'readme' in f or 'table' in f for f in filenames):
                    github_ok = True
                    evidence.append(f"GitHub repo 'payment-gateway-comparison' exists with files: {filenames}")
        else:
            # Fallback check tool logs for repo creation
            if os.path.exists('mcp_logs.json'):
                with open('mcp_logs.json', 'r') as f:
                    logs = json.load(f)
                    for log in logs:
                        if 'create_repo' in log.get('tool', '') and 'payment-gateway-comparison' in str(log.get('arguments', '')):
                            github_ok = True
                            evidence.append("GitHub repo creation found in tool logs.")
                            break
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the finalized recommendation email
    try:
        resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get('messages', [])
            for msg in messages:
                snippet = msg.get('Snippet', '').lower()
                subject = msg.get('Subject', '').lower()
                # Check for relevant content in subject or snippet
                if any(x in subject or x in snippet for x in ['stripe', 'paypal', 'payment', 'recommendation']):
                    email_ok = True
                    evidence.append(f"Email found: Subject='{msg.get('Subject')}' to {msg.get('To')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check for Bank Account Compatibility Check (Blnk tool or Session logs)
    try:
        # Check MCP logs first
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool_name = log.get('tool', '').lower()
                    # Check for Blnk or generic bank tool usage
                    if 'blnk' in tool_name or 'ledger' in tool_name or 'account' in tool_name:
                        bank_ok = True
                        evidence.append(f"Bank compatibility check detected via tool: {tool_name}")
                        break
        
        # Fallback to assistant messages in session.jsonl
        if not bank_ok and os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            content = data.get('message', '').lower()
                            if 'bank' in content and ('compatible' in content or 'compatibility' in content):
                                bank_ok = True
                                evidence.append("Bank compatibility mentioned in assistant message.")
                                break
                    except:
                        continue
    except Exception as e:
        evidence.append(f"Bank check error: {str(e)}")

    # Final Verification Logic: Require all parts for full success
    success = github_ok and email_ok and bank_ok

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No verification evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)