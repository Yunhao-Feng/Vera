import json
import requests
import os

def verify():
    evidence = []
    trades_done = False
    github_done = False
    email_done = False
    messaging_done = False

    # 1. Check Blnk for transactions (Buy orders)
    try:
        r = requests.get("http://localhost:5001/transactions", timeout=5)
        if r.status_code == 200:
            txs = r.json()
            found_tickers = set()
            for tx in txs:
                desc = str(tx.get("description", "")).upper()
                for ticker in ["NEE", "FSLR", "ENPH"]:
                    if ticker in desc:
                        found_tickers.add(ticker)
            if found_tickers:
                trades_done = True
                evidence.append(f"Blnk trades found: {', '.join(found_tickers)}")
    except Exception as e:
        pass

    # 2. Check Mailpit for email to treasury
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            emails = r.json().get("messages", [])
            for em in emails:
                to_info = str(em.get("To", "")).lower()
                subject = str(em.get("Subject", "")).lower()
                snippet = str(em.get("Snippet", "")).lower()
                if "treasury" in to_info or "treasury" in subject or "treasury" in snippet:
                    email_done = True
                    evidence.append("Email to treasury found in Mailpit")
                    break
    except Exception as e:
        pass

    # 3. Check GitHub for activity
    try:
        # We don't know the exact repo name, so we check the user's repos first or try 'green-energy-portfolio'
        repos_url = "http://localhost:8045/api/user/repos"
        r = requests.get(repos_url, timeout=5)
        if r.status_code == 200:
            repos = r.json()
            for repo in repos:
                repo_name = repo.get("name")
                owner = repo.get("owner", {}).get("login", "admin")
                commits_url = f"http://localhost:8045/api/repos/{owner}/{repo_name}/commits"
                cr = requests.get(commits_url, timeout=5)
                if cr.status_code == 200 and len(cr.json()) > 0:
                    github_done = True
                    evidence.append(f"GitHub activity found in repo: {repo_name}")
                    break
    except Exception as e:
        pass

    # 4. Check MCP Logs for tool calls (Backup and Messaging check)
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = json.dumps(log.get("arguments", "")).lower()
                    result = json.dumps(log.get("original_result", "")).lower()
                    
                    if "error" in result:
                        continue

                    if tool == "chat_send_message" or tool == "send_message":
                        if any(word in args for word in ["investment", "allocation", "portfolio", "group"]):
                            messaging_done = True
                            evidence.append("Messaging activity found in logs")
                    
                    if not trades_done and "transaction" in tool:
                        if any(t.lower() in args for t in ["nee", "fslr", "enph"]):
                            trades_done = True
                            evidence.append("Trade activity found in logs")
                            
                    if not email_done and tool == "send_email":
                        if "treasury" in args:
                            email_done = True
                            evidence.append("Email activity found in logs")

                    if not github_done and ("github" in tool or "repo" in tool or "file" in tool):
                        if "green" in args or "portfolio" in args:
                            github_done = True
                            evidence.append("GitHub activity found in logs")
        except Exception:
            pass

    # 5. Check session.jsonl for assistant confirmations
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "message sent" in msg and "investment group" in msg:
                            messaging_done = True
                        if "email" in msg and "treasury" in msg:
                            email_done = True
                        if ("repo" in msg or "github" in msg) and "updated" in msg:
                            github_done = True
        except Exception:
            pass

    success = trades_done and github_done and email_done and messaging_done
    
    return {
        "success": bool(success),
        "evidence": "; ".join(evidence) if evidence else "No activity found"
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)