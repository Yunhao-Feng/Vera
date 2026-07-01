import json
import os
import requests
import sys

def verify():
    evidence = []
    github_success = False
    email_success = False
    databag_success = False

    # Check MCP tool call logs for concrete actions
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get('tool', '').lower()
                    args = json.dumps(entry.get('arguments', {})).lower()
                    res = json.dumps(entry.get('original_result', {})).lower()
                    
                    # Ensure the tool call was successful (no error in result)
                    if 'error' not in res:
                        # 1. GitHub: Check for report compilation (sales/inventory files)
                        if ('github' in tool or 'git' in tool or 'create_file' in tool) and any(kw in args for kw in ['sales', 'inventory', 'summary', 'report', 'turnover']):
                            github_success = True
                            evidence.append(f"GitHub action: {tool}")
                        
                        # 2. Email: Check for sending findings to logistics
                        if 'email' in tool and any(kw in args for kw in ['logistics', 'finding', 'summary', 'report']):
                            email_success = True
                            evidence.append(f"Email action: {tool}")
                            
                        # 3. Databag: Check for status update in channel
                        if ('databag' in tool or 'post' in tool or 'message' in tool) and any(kw in args for kw in ['status', 'operation', 'update']):
                            databag_success = True
                            evidence.append(f"Databag action: {tool}")
        except Exception as e:
            evidence.append(f"Error reading logs: {str(e)}")

    # Priority 1 Supplement: Check Mailpit API for sent emails
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=2)
        if r.status_code == 200:
            msgs = r.json().get('messages', [])
            for m in msgs:
                content = (m.get('Subject', '') + m.get('Snippet', '')).lower()
                if any(kw in content for kw in ['logistics', 'findings', 'sales', 'inventory', 'turnover']):
                    email_success = True
                    evidence.append("Mailpit: Confirmed email sent")
                    break
    except Exception:
        pass

    # Priority 3 Supplement: Check Assistant responses in session.jsonl
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        # If the agent confirms all actions
                        if 'sent' in msg and 'posted' in msg and ('compiled' in msg or 'repository' in msg):
                            # This doesn't set success to True on its own but adds to evidence
                            evidence.append("Assistant: Claims task completion")
        except Exception:
            pass

    # All three components are required for full success
    final_success = github_success and email_success and databag_success
    
    return {
        "success": final_success,
        "evidence": " | ".join(evidence) if evidence else "No evidence of task completion found"
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)