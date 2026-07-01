import os
import json
import requests
import sys

def verify():
    evidence = []
    blnk_ok = False
    github_ok = False
    databag_ok = False

    # 1. Check Blnk (Banking Portal)
    try:
        # Check ledgers for 'Event-Operations'
        r_ledgers = requests.get("http://localhost:5001/ledgers", timeout=5)
        if r_ledgers.status_code == 200:
            ledgers = r_ledgers.json()
            if any("Event-Operations" in str(l) for l in ledgers):
                blnk_ok = True
                evidence.append("Blnk: 'Event-Operations' ledger found.")
        
        # Check transactions for $10,000 deposit
        r_txs = requests.get("http://localhost:5001/transactions", timeout=5)
        if r_txs.status_code == 200:
            txs = r_txs.json()
            # BLNK amounts can be integers or strings depending on precision
            if any(tx.get("amount") == 10000 or tx.get("amount") == 1000000 or str(tx.get("amount")) == "10000" for tx in txs):
                blnk_ok = True
                evidence.append("Blnk: $10,000 transaction found.")
    except Exception as e:
        pass

    # 2. Check MCP Logs for GitHub and Databag activity
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = str(log.get("arguments", "")).lower()
                    res = str(log.get("original_result", "")).lower()
                    
                    if "error" not in res:
                        # Check for GitHub file creation related to rentals/gala
                        if "github" in tool and ("create" in tool or "push" in tool or "commit" in tool):
                            if any(word in args for word in ["rental", "car", "gala", "agreement"]):
                                github_ok = True
                                evidence.append(f"GitHub: Successful tool call '{tool}' detected.")
                        
                        # Check for Databag message to event-planning
                        if "send_channel_message" in tool or ("databag" in tool and "message" in tool):
                            if "event-planning" in args or "event-planning" in res:
                                databag_ok = True
                                evidence.append("Databag: Successful message to #event-planning detected.")
        except Exception:
            pass

    # 3. Check Session Logs for Assistant confirmation
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "event-planning" in msg and ("sent" in msg or "posted" in msg or "notified" in msg):
                            databag_ok = True
                            evidence.append("Session: Assistant confirmed Databag notification.")
                        if "github" in msg and ("logged" in msg or "file" in msg or "repo" in msg):
                            github_ok = True
                            evidence.append("Session: Assistant confirmed GitHub logging.")
                        if "ledger" in msg and "funded" in msg:
                            blnk_ok = True
                            evidence.append("Session: Assistant confirmed ledger funding.")
        except Exception:
            pass

    # Success requires all three main external steps
    success = blnk_ok and github_ok and databag_ok

    return {
        "success": bool(success),
        "evidence": " | ".join(evidence) if evidence else "No task-related evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)