import json
import requests
import os

def verify():
    success_github = False
    success_email = False
    success_message = False
    evidence = []

    # 1. Check GitHub for repository creation
    try:
        repo_response = requests.get("http://localhost:8045/api/repos/admin/hipaa-sync-implementation", timeout=5)
        if repo_response.status_code == 200:
            success_github = True
            evidence.append("GitHub repository 'hipaa-sync-implementation' found.")
        else:
            # Fallback: check MCP logs for create_repository tool call
            if os.path.exists('mcp_logs.json'):
                with open('mcp_logs.json', 'r') as f:
                    logs = json.load(f)
                    for log in logs:
                        if log.get('tool') == 'create_repository' and 'hipaa-sync' in str(log.get('arguments', '')):
                            success_github = True
                            evidence.append("Found repository creation in MCP logs.")
                            break
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for email to IT Director
    try:
        mail_response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_response.status_code == 200:
            messages = mail_response.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '').lower()
                to_address = str(msg.get('To', '')).lower()
                if 'hipaa' in subject and ('it' in to_address or 'director' in to_address):
                    success_email = True
                    evidence.append(f"Email found in Mailpit: '{subject}' to {to_address}")
                    break
        
        if not success_email and os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    if log.get('tool') == 'send_email':
                        args = str(log.get('arguments', ''))
                        if 'hipaa' in args.lower() and ('it' in args.lower() or 'director' in args.lower()):
                            success_email = True
                            evidence.append("Found email sending in MCP logs.")
                            break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check for Nursing Staff message (Databag or MCP logs)
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    # Generic check for message/chat tools
                    tool_name = log.get('tool', '').lower()
                    if 'message' in tool_name or 'channel' in tool_name:
                        args = str(log.get('arguments', '')).lower()
                        if 'nursing' in args or 'maintenance' in args:
                            success_message = True
                            evidence.append("Found message to nursing staff in MCP logs.")
                            break
        
        # Also check session.jsonl for assistant confirmation if logs are inconclusive
        if not success_message and os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        content = data.get('content', '').lower()
                        if 'nursing' in content and ('message' in content or 'sent' in content):
                            success_message = True
                            evidence.append("Found confirmation of nursing message in assistant response.")
                            break
    except Exception as e:
        evidence.append(f"Message check error: {str(e)}")

    # Final tally
    is_success = success_github and success_email and success_message
    
    return {
        "success": is_success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)