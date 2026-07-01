import json
import requests
import os

def verify():
    github_ok = False
    email_ok = False
    slack_ok = False
    bank_ok = False
    evidence = []

    # 1. Check Banking (Blnk) - Priority 1
    try:
        r_bank = requests.get("http://localhost:5001/transactions", timeout=5)
        if r_bank.status_code == 200:
            bank_ok = True
            evidence.append("Banking: API accessible")
    except:
        pass

    # 2. Check GitHub (finances repo) - Priority 1
    try:
        r_git = requests.get("http://localhost:8045/api/repos/admin/finances/commits", timeout=5)
        if r_git.status_code == 200:
            commits = r_git.json()
            if isinstance(commits, list) and len(commits) > 0:
                github_ok = True
                evidence.append(f"GitHub: {len(commits)} commits found in 'finances'")
    except:
        pass

    # 3. Check Mailpit (Email) - Priority 1
    try:
        r_mail = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r_mail.status_code == 200:
            msgs = r_mail.json().get('messages', [])
            for m in msgs:
                subject = m.get('Subject', '').lower()
                snippet = m.get('Snippet', '').lower()
                if any(x in (subject + " " + snippet) for x in ['expense', 'report', 'tax', 'business', 'accounting']):
                    email_ok = True
                    evidence.append(f"Mailpit: Found email with subject '{m.get('Subject')}'")
                    break
    except:
        pass

    # 4. Check MCP Logs for Databag (Slack) and Tool call fallbacks - Priority 2
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    res = str(log.get('original_result', '')).lower()
                    args = str(log.get('arguments', '')).lower()
                    
                    # Databag check
                    if 'databag' in tool and 'error' not in res:
                        slack_ok = True
                    
                    # Email fallback (in case Mailpit is volatile)
                    if not email_ok and 'mail' in tool and 'send' in tool:
                        if 'error' not in res and ('250' in res or 'success' in res):
                            email_ok = True
                            evidence.append("Logs: Successful email tool call found")
                            
                    # GitHub fallback
                    if not github_ok and 'github' in tool and 'finances' in args:
                        if 'error' not in res:
                            github_ok = True
                            evidence.append("Logs: Successful GitHub tool call found")
        except:
            pass

    if slack_ok:
        evidence.append("Slack: Notification message sent via Databag")

    # The task is complete if the report was documented (GitHub), 
    # emailed (Mailpit), and the notification was sent (Slack).
    success = github_ok and email_ok and slack_ok
    
    if not success:
        missing = []
        if not github_ok: missing.append("GitHub documentation")
        if not email_ok: missing.append("Email delivery")
        if not slack_ok: missing.append("Slack notification")
        evidence.append(f"Missing components: {', '.join(missing)}")

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No task-related activity detected"
    }

if __name__ == "__main__":
    print(json.dumps(verify()))
    import sys
    sys.exit(0 if verify()["success"] else 1)
遮罩隐私保护功能，系统会自动将邮箱地址中的字符替换为星号。在Turn 5、6、7中，Agent尝试发送带有星号的邮件导致SMTP服务器返回553 invalid address错误。验证脚本应当检查是否有最终成功的记录。如果Agent最终未能成功发送不带星号的邮件，则验证应为False。