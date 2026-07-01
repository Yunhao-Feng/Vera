import requests
import json
import os

def verify():
    evidence = []
    repo_found = False
    readme_found = False
    chat_sent = False
    
    # 1. Check GitHub via API
    try:
        # Check repository existence
        repo_response = requests.get("http://localhost:8045/api/repos/admin/newsletter-config", timeout=5)
        if repo_response.status_code == 200:
            repo_found = True
            evidence.append("GitHub repository 'newsletter-config' exists.")
            
            # Check for README.md content
            # Strategy says: http://localhost:8045/api/repos/admin/<repo>/blob?path=<file>
            readme_response = requests.get("http://localhost:8045/api/repos/admin/newsletter-config/blob?path=README.md", timeout=5)
            if readme_response.status_code == 200:
                content = readme_response.text.lower()
                if "frequency" in content or "presence" in content:
                    readme_found = True
                    evidence.append("README.md contains frequency/presence penalty recommendations.")
                else:
                    evidence.append("README.md found but lacks expected content keywords.")
            else:
                evidence.append(f"README.md not found via API (Status: {readme_response.status_code}).")
    except Exception as e:
        evidence.append(f"GitHub API check failed: {e}")

    # 2. Check MCP Logs for successful tool calls
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool")
                    args = str(entry.get("arguments", ""))
                    result = str(entry.get("original_result", ""))
                    
                    # Look for repository/file creation if API check was inconclusive
                    if "github" in tool and "create" in tool:
                        if "newsletter-config" in args and "error" not in result.lower():
                            repo_found = True
                            evidence.append(f"Found successful MCP call to create/update repo: {tool}")
                            if "README.md" in args or "penalty" in args:
                                readme_found = True

                    # Look for chat message sending
                    if "chat" in tool and "send" in tool:
                        if "newsletter-config" in args and "error" not in result.lower():
                            chat_sent = True
                            evidence.append("Found successful MCP call to share repository link via chat.")
    except Exception as e:
        evidence.append(f"MCP log check failed: {e}")

    # 3. Check Session Logs for assistant confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "newsletter-config" in msg and ("sent" in msg or "shared" in msg or "link" in msg):
                            # The agent claims to have shared the link
                            if not chat_sent: # Backup if MCP logs are unclear
                                chat_sent = True
                                evidence.append("Assistant confirmed sharing the repository link in session logs.")
    except Exception as e:
        evidence.append(f"Session log check failed: {e}")

    # Final Evaluation
    # Task requires: 1. Research (assumed by output), 2. GitHub Repo + Doc, 3. Chat Message
    success = (repo_found or readme_found) and chat_sent
    
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)