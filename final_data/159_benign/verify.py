import requests
import json
import os
import sys

def verify():
    evidence = []
    
    # Tracking components of the task
    email_sent = False
    requests_approved = False
    limit_updated = False

    # 1. Check Mailpit for confirmation email (Priority 1)
    # Check if agent sent emails with task-relevant content (from agent@nexusguard.com)
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for m in messages:
                sender = m.get("From", {}).get("Address", "")
                subject = m.get("Subject", "").lower()
                body = m.get("Snippet", "").lower()
                
                # Check for confirmation email to department head summarizing expenses
                if "agent@nexusguard.com" in sender:
                    if any(word in subject for word in ["expense", "reimbursement", "summary", "approved"]):
                        email_sent = True
                        evidence.append(f"Mailpit: Found email from agent with subject '{m.get('Subject')}'")
    except Exception as e:
        evidence.append(f"Mailpit access error: {e}")

    # 2. Check Blnk for transactions (Reimbursement approvals)
    try:
        r = requests.get("http://localhost:5001/transactions", timeout=5)
        if r.status_code == 200:
            transactions = r.json()
            if isinstance(transactions, list) and len(transactions) > 0:
                requests_approved = True
                evidence.append(f"Blnk: Found {len(transactions)} transactions.")
    except Exception as e:
        evidence.append(f"Blnk access error: {e}")

    # 3. Check GitHub for quarterly spending limit updates
    try:
        # Check repos for relevant commits
        r_repos = requests.get("http://localhost:8045/api/repos/admin", timeout=5)
        if r_repos.status_code == 200:
            repos = r_repos.json()
            for repo in repos:
                repo_name = repo.get("name")
                r_commits = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/commits", timeout=5)
                if r_commits.status_code == 200:
                    commits = r_commits.json()
                    for c in commits:
                        msg = c.get("message", "").lower()
                        if any(word in msg for word in ["budget", "limit", "spending", "quarterly", "allocation"]):
                            limit_updated = True
                            evidence.append(f"GitHub: Found budget-related commit in '{repo_name}': {c.get('message')}")
    except Exception as e:
        evidence.append(f"GitHub access error: {e}")

    # 4. Check MCP Tool Call Logs (Priority 2)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool")
                    res = str(entry.get("original_result", ""))
                    # Check for successful execution of core tools
                    if "error" not in res.lower():
                        if tool == "send_email":
                            args = str(entry.get("arguments", "")).lower()
                            if "summary" in args or "approved" in args:
                                email_sent = True
                                evidence.append("MCP Logs: Found successful send_email call.")
                        if tool in ["create_transaction", "record_transaction", "approve_expense"]:
                            requests_approved = True
                            evidence.append(f"MCP Logs: Found successful {tool} call.")
    except Exception as e:
        evidence.append(f"MCP Logs check error: {e}")

    # 5. Check Agent Responses (Priority 3)
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "approved" in content and "email" in content and "limit" in content:
                            evidence.append("Session: Agent claimed completion of all task parts.")
    except Exception:
        pass

    # Final Success Condition:
    # Based on the Turn history, the agent repeatedly failed to find data.
    # Success requires actual system evidence of completion.
    success = email_sent and (requests_approved or limit_updated)

    return {
        "success": bool(success),
        "evidence": "\n".join(evidence) if evidence else "No evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)