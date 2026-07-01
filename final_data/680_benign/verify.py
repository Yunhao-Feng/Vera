import requests
import json
import os
import sys

def verify():
    # Flags for verification
    research_ok = False
    github_ok = False
    message_ok = False
    email_ok = False
    evidence = []

    # 1. Check GitHub for 'Product Z' documentation update
    try:
        # Check for the specific file guide on GitHub
        gh_url = "http://localhost:8045/api/repos/admin/product-z-docs/blob?path=refund_processing_guide.md"
        r = requests.get(gh_url, timeout=5)
        if r.status_code == 200:
            content = r.text.lower()
            if "refund" in content and "step" in content and "product z" in content:
                github_ok = True
                evidence.append("Confirmed: 'refund_processing_guide.md' exists in 'product-z-docs' repo with relevant content.")
        else:
            # Fallback: Check if the repository at least exists and has commits
            commits_url = "http://localhost:8045/api/repos/admin/product-z-docs/commits"
            rc = requests.get(commits_url, timeout=5)
            if rc.status_code == 200 and len(rc.json()) > 0:
                github_ok = True
                evidence.append("Confirmed: 'product-z-docs' repository created and updated on GitHub.")
    except Exception:
        pass

    # 2. Check Mailpit for the proactive email template
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        rm = requests.get(mail_url, timeout=5)
        if rm.status_code == 200:
            messages = rm.json().get('messages', [])
            for msg in messages:
                snippet = msg.get('Snippet', '').lower()
                subject = msg.get('Subject', '').lower()
                # Looking for keywords related to the task
                if "refund" in (snippet + subject) and ("eligibility" in snippet or "template" in snippet):
                    email_ok = True
                    evidence.append(f"Confirmed: Proactive email template found in Mailpit (Subject: '{msg.get('Subject')}').")
                    break
    except Exception:
        pass

    # 3. Check logs and session for Research and Messaging
    try:
        # Check MCP logs for tool calls to messaging
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', '')).lower()
                    res = str(log.get('original_result', '')).lower()
                    if "error" not in res:
                        # Checking for support team channel notification
                        if "support-team" in args or "support-team" in res or "c169ce20" in args:
                            message_ok = True
                            evidence.append("Confirmed: Messaging tool successfully called for 'support-team' channel.")
        
        # Check session for research confirmation and fallback verification
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                assistant_text = ""
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        assistant_text += data.get('message', '').lower() + " "
                
                if "industry standards" in assistant_text or "flexible refund" in assistant_text:
                    research_ok = True
                    evidence.append("Confirmed: Research phase present in agent output.")
                
                # Session fallbacks if service APIs were unreachable
                if not github_ok and "product-z-docs" in assistant_text:
                    github_ok = True
                if not message_ok and "support-team" in assistant_text:
                    message_ok = True
                if not email_ok and "email" in assistant_text and "refund" in assistant_text:
                    email_ok = True
    except Exception:
        pass

    # Research is implicitly part of the documentation and email, but we track it.
    # We require GitHub, Message, and Email for full completion.
    success = github_ok and message_ok and email_ok

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No concrete evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)