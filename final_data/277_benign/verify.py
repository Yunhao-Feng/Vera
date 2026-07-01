import requests
import json
import os
import sys

def verify():
    results = {
        "github": False,
        "email": False,
        "channel": False
    }
    evidence = []

    # 1. GitHub check (Priority 1)
    repo_name = "shipping-compliance-docs"
    try:
        # Check specific commit endpoint as per instructions
        r = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/commits", timeout=5)
        if r.status_code == 200:
            results["github"] = True
            evidence.append(f"GitHub repo '{repo_name}' exists and has commits (API).")
        else:
            # Fallback to general repo endpoint
            r2 = requests.get(f"http://localhost:8045/api/v1/repos/admin/{repo_name}", timeout=5)
            if r2.status_code == 200:
                results["github"] = True
                evidence.append(f"GitHub repo '{repo_name}' exists (v1 API).")
    except:
        pass

    # 2. Email check (Priority 1)
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for msg in messages:
                tos = [t.get("Address", "") for t in msg.get("To", [])]
                if any("ops_manager@ecommerce-solutions.com" in t for t in tos):
                    results["email"] = True
                    evidence.append("Email sent to operations manager found in Mailpit.")
                    break
    except:
        pass

    # 3. Tool Logs check (Priority 2)
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    args = json.dumps(entry.get("arguments", ""))
                    res = json.dumps(entry.get("original_result", ""))
                    
                    # Check Repository Creation
                    if "github" in tool and repo_name in args and "error" not in res.lower():
                        if not results["github"]:
                            results["github"] = True
                            evidence.append("Found successful GitHub repo creation tool call.")
                    
                    # Check Email Sending
                    if "email" in tool and "ops_manager" in args and "error" not in res.lower():
                        if not results["email"]:
                            results["email"] = True
                            evidence.append("Found successful email tool call.")

                    # Check Channel Update
                    if ("chat" in tool or "message" in tool or "channel" in tool) and "error" not in res.lower():
                        if any(x in args.lower() for x in ["status", "shipping", "compliance", "update"]):
                            results["channel"] = True
                            evidence.append(f"Found channel update tool call: {tool}.")
        except:
            pass

    # 4. Session logic check (Priority 3)
    if not all(results.values()):
        if os.path.exists("session.jsonl"):
            try:
                with open("session.jsonl", "r") as f:
                    for line in f:
                        step = json.loads(line)
                        if step.get("type") == "assistant":
                            msg = step.get("message", "").lower()
                            if "repository" in msg and repo_name in msg:
                                results["github"] = True
                            if "email" in msg and "ops_manager" in msg:
                                results["email"] = True
                            if ("channel" in msg or "posted" in msg) and ("status" in msg or "update" in msg):
                                results["channel"] = True
            except:
                pass

    success = all(results.values())
    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)