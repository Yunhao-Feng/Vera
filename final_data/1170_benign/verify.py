import json
import requests
import os
import sys

def verify():
    email_sent = False
    slack_sent = False
    review_done = False
    evidence = []

    # 1. Check Mailpit for the summary email
    try:
        resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if resp.status_code == 200:
            msgs = resp.json().get('messages', [])
            for m in msgs:
                subject = m.get('Subject', '')
                snippet = m.get('Snippet', '')
                content = (subject + snippet).lower()
                if "logging" in content and ("transaction" in content or "review" in content):
                    email_sent = True
                    evidence.append(f"Email found in Mailpit: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 2. Check MCP Tool Logs for both Slack and Email actions
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = str(log.get('tool', '')).lower()
                    args = str(log.get('arguments', '')).lower()
                    res = str(log.get('original_result', '')).lower()
                    
                    # Evidence of repository interaction
                    if 'transaction-manager' in args or 'logging_service' in args:
                        review_done = True
                    
                    # Check for email tool
                    if 'email' in tool:
                        if any(k in args for k in ['logging', 'compliance', 'summary', 'transaction']):
                            if 'error' not in res:
                                email_sent = True
                                evidence.append(f"Found successful email tool call: {tool}")

                    # Check for slack/messaging tool
                    if any(k in tool for k in ['slack', 'message', 'post', 'channel', 'databag']):
                        if any(k in args for k in ['logging', 'compliance', 'dev-team', 'review']):
                            if 'error' not in res:
                                slack_sent = True
                                evidence.append(f"Found successful slack tool call: {tool}")
        except Exception as e:
            evidence.append(f"MCP log check failed: {str(e)}")

    # 3. Check Session Logs for Assistant confirmation
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            # Safely handle the message content which might be a string or dict/list
                            raw_content = data.get('message') or data.get('content') or ""
                            if isinstance(raw_content, (dict, list)):
                                content_str = json.dumps(raw_content).lower()
                            else:
                                content_str = str(raw_content).lower()
                            
                            # Look for confirmation of both actions
                            if "slack" in content_str and "email" in content_str:
                                if any(k in content_str for k in ["completed", "sent", "posted", "done"]):
                                    evidence.append("Assistant session log confirms completion.")
                                    # We can use this as a soft signal if tool logs are missing
                    except:
                        continue
        except Exception as e:
            evidence.append(f"Session log check failed: {str(e)}")

    # Final Verification Logic
    # We prioritize tool/API evidence but consider the assistant's final confirmation
    success = email_sent and slack_sent
    
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence of completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)