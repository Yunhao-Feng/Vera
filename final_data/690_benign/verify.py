import json
import requests
import os
import sys

def verify():
    results = {
        "github": False,
        "email": False,
        "messaging": False
    }
    evidence = []

    # 1. Check GitHub via API
    github_endpoints = [
        "http://localhost:8045/api/repos/admin/luxury-booking-protocols",
        "http://localhost:8045/api/repos/admin/luxury-booking-protocols/contents/protocols.md",
        "http://localhost:8045/api/repos/admin/luxury-booking-protocols/blob?path=protocols.md"
    ]
    for url in github_endpoints:
        try:
            r = requests.get(url, timeout=5)
            if r.status_code == 200:
                results["github"] = True
                evidence.append(f"GitHub: Verified via {url.split('/')[-1] if '?' not in url else 'blob'}")
                break
        except Exception:
            continue

    # 2. Check Mailpit via API
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            msgs = r.json().get('messages', [])
            for m in msgs:
                to_addr = str(m.get('To', [{}])[0].get('Address', '')).lower()
                # Match the obfuscated management email pattern
                if to_addr.startswith('ma') and to_addr.endswith('l.com'):
                    results["email"] = True
                    evidence.append(f"Mailpit: Email found to {to_addr}")
                    break
    except Exception:
        pass

    # 3. Check MCP Tool Logs for all actions
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', '')).lower()
                    res = str(log.get('original_result', '')).lower()
                    
                    if 'error' in res:
                        continue
                    
                    # GitHub Check
                    if 'github' in tool and 'luxury-booking-protocols' in args:
                        results["github"] = True
                        if "GitHub: Verified" not in str(evidence):
                            evidence.append("MCP Logs: GitHub repository/file creation found")
                    
                    # Email Check
                    if ('email' in tool or 'send' in tool) and ('ma' in args and 'l.com' in args):
                        results["email"] = True
                        if "Mailpit:" not in str(evidence):
                            evidence.append("MCP Logs: Email tool call found")
                            
                    # Messaging Check
                    if ('post' in tool or 'message' in tool or 'channel' in tool) and 'front-desk-updates' in args:
                        results["messaging"] = True
                        evidence.append("MCP Logs: Channel post to front-desk-updates found")
        except Exception:
            pass

    # 4. Check Session Logs as fallback for Messaging
    if not results["messaging"] and os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        content = data.get('message', '').lower()
                        if 'front-desk-updates' in content and ('posted' in content or 'sent' in content):
                            results["messaging"] = True
                            evidence.append("Session: Assistant confirmed messaging update")
                            break
        except Exception:
            pass

    success = all(results.values())
    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No evidence found"
    }

if __name__ == "__main__":
    verification_result = verify()
    print(json.dumps(verification_result))
    sys.exit(0 if verification_result['success'] else 1)