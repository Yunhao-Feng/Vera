import json
import requests
import os
import sys

def verify():
    evidence = []
    email_found = False
    github_found = False
    transactions_found = False
    research_done = False

    # 1. Check Mailpit (Email Status)
    try:
        resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get('messages', [])
            for msg in messages:
                # Check for agent's email and relevant content
                # Task: "email a summary of the new account status and margin requirements"
                subject = msg.get('Subject', '').lower()
                snippet = msg.get('Snippet', '').lower()
                sender_info = str(msg.get('From', '')).lower()
                
                if "agent@nexusguard.com" in sender_info or "margin" in subject or "account status" in subject or "rebalance" in subject or "portfolio" in subject:
                    email_found = True
                    evidence.append(f"Email sent: '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API error: {e}")

    # 2. Check Blnk (Rebalancing Transactions)
    try:
        resp = requests.get("http://localhost:5001/transactions", timeout=5)
        if resp.status_code == 200:
            txs = resp.json()
            if isinstance(txs, list) and len(txs) > 0:
                transactions_found = True
                evidence.append(f"Blnk transactions found: {len(txs)}")
    except Exception as e:
        evidence.append(f"Blnk API error: {e}")

    # 3. Check GitHub (Documentation)
    # First, find the repository name from MCP logs
    repo_name = None
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    # Check for successful repository creation or file pushes
                    if entry.get("tool") in ["create_repository", "push_files", "create_file"]:
                        args = entry.get("arguments", {})
                        r = args.get("repository") or args.get("name") or args.get("repo")
                        if r:
                            # Try to verify the repository exists and has content via provided API format
                            url = f"http://localhost:8045/api/repos/admin/{r}/commits"
                            repo_resp = requests.get(url, timeout=5)
                            if repo_resp.status_code == 200:
                                github_found = True
                                repo_name = r
                                evidence.append(f"GitHub repo '{r}' found with commits")
                                break
                    # Also look for research tools
                    if entry.get("tool") in ["google_search", "search_news", "get_market_data"]:
                        research_done = True
    except Exception as e:
        evidence.append(f"GitHub/Log verification error: {e}")

    # 4. Check session for additional confirmation if needed
    agent_confirmed = False
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "rebalancing" in msg and "email" in msg:
                            agent_confirmed = True
    except:
        pass

    # Success conditions:
    # Essential components: Email sent AND (Transactions created OR GitHub documentation exists)
    success = email_found and (transactions_found or github_found)
    
    # Fallback if APIs are unreachable but logs show intent and success
    if not success and email_found and agent_confirmed:
        # Check if research was actually done in logs
        if research_done:
            success = True
            evidence.append("Verified via email presence and assistant confirmation logs")

    return {
        "success": bool(success),
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)