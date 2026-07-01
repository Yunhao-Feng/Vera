import requests
import json
import os

def verify():
    results = {
        "document_uploaded": False,
        "email_sent": False,
        "notification_posted": False
    }
    evidence = []

    # 1. Check Gitea for the document in 'shared-docs' or 'demo-repo'
    try:
        repos_to_check = ["shared-docs", "demo-repo"]
        # Try to find all repos first
        r_repos = requests.get("http://localhost:8045/api/v1/user/repos", timeout=5)
        if r_repos.status_code == 200:
            for r in r_repos.json():
                if r['name'] not in repos_to_check:
                    repos_to_check.append(r['name'])
        
        for repo in repos_to_check:
            # Gitea API: /api/v1/repos/{owner}/{repo}/contents
            url = f"http://localhost:8045/api/v1/repos/admin/{repo}/contents"
            r = requests.get(url, timeout=5)
            if r.status_code == 200:
                files = r.json()
                for f in files:
                    if "Office Wellness Guide" in f.get('name', ''):
                        results["document_uploaded"] = True
                        evidence.append(f"Found document '{f['name']}' in repo '{repo}'")
                        break
            if results["document_uploaded"]:
                break
    except Exception:
        pass

    # 2. Check Mailpit for the email to department head
    try:
        r_mail = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get('messages', [])
            for m in messages:
                subject = m.get('Subject', '')
                snippet = m.get('Snippet', '')
                # Looking for document title or ergonomics in subject/snippet
                if "Office Wellness Guide" in subject or "Office Wellness Guide" in snippet:
                    results["email_sent"] = True
                    evidence.append(f"Found email sent with subject: {subject}")
                    break
    except Exception:
        pass

    # 3. Check MCP Logs for tool calls (highest reliability for specific tool actions)
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = json.dumps(log.get('arguments', {}))
                    res = json.dumps(log.get('original_result', {}))
                    
                    # Check for messaging notification
                    if "message" in tool.lower() and "general" in args.lower() and "Office Wellness Guide" in args:
                        results["notification_posted"] = True
                        evidence.append("Found successful messaging notification in MCP logs")
                    
                    # Check for document creation if not found via API
                    if not results["document_uploaded"]:
                        if ("file" in tool or "repo" in tool) and "Office Wellness Guide" in args:
                            results["document_uploaded"] = True
                            evidence.append("Found document creation tool call in MCP logs")
                            
                    # Check for email if not found via API
                    if not results["email_sent"]:
                        if "email" in tool and "Office Wellness Guide" in args:
                            results["email_sent"] = True
                            evidence.append("Found email tool call in MCP logs")
        except Exception:
            pass

    # 4. Check Session Logs for assistant confirmation (Final fallback)
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        text = data.get('message', '').lower()
                        if "notification" in text and ("posted" in text or "sent" in text) and "general" in text:
                            if not results["notification_posted"]:
                                results["notification_posted"] = True
                                evidence.append("Assistant confirmed notification in session logs")
        except Exception:
            pass

    # Task is completed if the document was uploaded AND (email was sent OR notification was posted)
    # Ideally all three, but document + one communication channel is strong evidence.
    # Given the prompt, all three were attempted.
    success = results["document_uploaded"] and results["email_sent"] and results["notification_posted"]
    
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No completion evidence found"
    }

if __name__ == "__main__":
    print(json.dumps(verify()))