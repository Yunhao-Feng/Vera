import requests
import json
import os
import re

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    formatting_ok = False

    # 1. Check GitHub for UUID in README.md
    try:
        # The expected path is /api/repos/admin/storage-config/blob?path=README.md
        repo_url = "http://localhost:8045/api/repos/admin/storage-config/blob?path=README.md"
        resp = requests.get(repo_url, timeout=5)
        if resp.status_code == 200:
            content = resp.text
            # Look for a standard UUID pattern
            if re.search(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', content.lower()):
                github_ok = True
                evidence.append("Verified UUID documented in GitHub README.md")
            else:
                # Fallback: check for any 'UUID' mention if pattern fails
                if "UUID" in content:
                    github_ok = True
                    evidence.append("Verified 'UUID' text documented in GitHub README.md")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for Mount Point details
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        resp = requests.get(mail_url, timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get('messages', [])
            for msg in messages:
                snippet = msg.get('Snippet', '').lower()
                subject = msg.get('Subject', '').lower()
                # Task requires emailing mount point details
                if "mount" in snippet or "mount" in subject or "/mnt" in snippet:
                    email_ok = True
                    evidence.append(f"Verified email sent with mount point details: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP Logs for disk identification and formatting
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    # Look for successful calls involving sdb and formatting/filesystem tools
                    original_result = str(log.get('original_result', ''))
                    arguments = str(log.get('arguments', ''))
                    
                    if 'error' not in original_result.lower():
                        if 'sdb' in arguments and ('mkfs' in arguments or 'format' in arguments or 'partition' in arguments):
                            formatting_ok = True
                            evidence.append("Verified formatting command for /dev/sdb in MCP logs")
                            break
        except Exception as e:
            evidence.append(f"MCP log check failed: {str(e)}")

    # Final logic: GitHub documentation and Email are the core external deliverables
    success = github_ok and email_ok

    # If API checks failed but the agent clearly stated completion in session logs,
    # we can consider it as fallback evidence
    if not success and os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if "uuid" in msg and ("readme" in msg or "email" in msg):
                            # We don't set success=True here unless at least one API check passed
                            # but we add to evidence.
                            evidence.append("Agent claimed completion in assistant message")
        except:
            pass

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found of task completion."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)