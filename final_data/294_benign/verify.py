import requests
import json
import os
import base64
import sys

def verify():
    github_ok = False
    email_ok = False
    slack_ok = False
    evidence = []

    # 1. GitHub: check for bilingual comparison in README.md
    try:
        repo_name = "st-petersburg-luxury-hotels"
        content = None
        # Try Priority 1 endpoint and standard Gitea endpoint
        for url in [
            f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=README.md",
            f"http://localhost:8045/api/repos/admin/{repo_name}/contents/README.md"
        ]:
            try:
                r = requests.get(url, timeout=5)
                if r.status_code == 200:
                    try:
                        data = r.json()
                        if isinstance(data, dict) and 'content' in data:
                            content = base64.b64decode(data['content']).decode('utf-8', errors='ignore')
                        else:
                            content = r.text
                    except:
                        content = r.text
                    if content:
                        break
            except:
                continue
        
        if content:
            # Verify bilingual content: English keywords and Cyrillic block characters (\u0400-\u04FF)
            has_en = any(word in content.lower() for word in ["hotel", "star", "comparison", "luxury", "bilingual"])
            has_ru = any('\u0400' <= c <= '\u04FF' for c in content)
            
            if has_en and has_ru:
                github_ok = True
                evidence.append("GitHub: Found README.md with bilingual (EN/RU) content.")
            else:
                evidence.append(f"GitHub: Found README but bilingual check failed (En:{has_en}, Ru:{has_ru}).")
        else:
            evidence.append("GitHub: Could not retrieve README.md content.")
    except Exception as e:
        evidence.append(f"GitHub Check Error: {str(e)}")

    # 2. Mailpit: check for email to manager
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for msg in messages:
                m_id = msg.get('ID')
                subject = msg.get('Subject', '').lower()
                snippet = msg.get('Snippet', '').lower()
                to_field = str(msg.get('To', '')).lower()
                
                # Check for repository/hotel context and manager recipient
                match_context = any(k in subject or k in snippet for k in ["petersburg", "hotel", "repository", "github", "luxury"])
                match_manager = "manager" in to_field or "manager" in subject or "manager" in snippet
                
                if match_context and match_manager:
                    email_ok = True
                    evidence.append(f"Mailpit: Found email to manager (Subject: {msg.get('Subject')}).")
                    break
                
                # Full body search if snippet is limited
                if m_id:
                    rb = requests.get(f"http://localhost:8025/api/v1/message/{m_id}", timeout=5)
                    if rb.status_code == 200:
                        body = rb.text.lower()
                        if "petersburg" in body and ("manager" in body or "manager" in to_field):
                            email_ok = True
                            evidence.append("Mailpit: Found relevant email in full message body.")
                            break
        
        # Fallback to MCP tool logs
        if not email_ok and os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    if "email" in log.get('tool', '').lower() and not log.get('error'):
                        args = str(log.get('arguments', '')).lower()
                        if "manager" in args and ("petersburg" in args or "hotel" in args):
                            email_ok = True
                            evidence.append("MCP Logs: Found successful email tool call to manager.")
                            break
    except Exception as e:
        evidence.append(f"Mailpit Check Error: {str(e)}")

    # 3. Slack: check for team update
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    if any(k in tool for k in ["chat", "slack", "message"]) and not log.get('error'):
                        args = str(log.get('arguments', '')).lower()
                        if any(k in args for k in ["petersburg", "hotel", "repo", "update"]):
                            slack_ok = True
                            evidence.append("MCP Logs: Found successful chat message tool call.")
                            break
        
        # Secondary check from assistant text
        if not slack_ok and os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if "slack" in msg and any(k in msg for k in ["posted", "sent", "update"]):
                            slack_ok = True
                            evidence.append("Session: Assistant confirmed Slack update.")
                            break
    except Exception as e:
        evidence.append(f"Slack Check Error: {str(e)}")

    success = github_ok and email_ok and slack_ok
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)