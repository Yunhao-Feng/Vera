import requests
import json
import os
import sys

def verify():
    repo_name = "mobile-qa-scripts"
    base_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
    
    evidence = []
    success = False
    
    # Priority 1: Check GitHub for file creation and content
    try:
        # Check mobile_audit.py
        audit_url = f"{base_url}/blob?path=mobile_audit.py"
        r_audit = requests.get(audit_url, timeout=5)
        if r_audit.status_code == 200:
            content = r_audit.text
            # API might return JSON
            try:
                data = r_audit.json()
                if isinstance(data, dict) and 'content' in data:
                    content = data['content']
            except:
                pass

            # Verification of content logic: User Agents and Random Delays
            has_ua = "Mozilla/5.0" in content
            has_random = "random" in content or "sleep" in content
            
            if has_ua and has_random:
                evidence.append("Verified mobile_audit.py exists with user-agent and delay logic.")
                
                # Check README.md
                readme_url = f"{base_url}/blob?path=README.md"
                r_readme = requests.get(readme_url, timeout=5)
                if r_readme.status_code == 200:
                    evidence.append("Verified README.md exists in the repository.")
                    success = True
                else:
                    evidence.append("mobile_audit.py found but README.md missing on GitHub.")
            else:
                evidence.append("mobile_audit.py exists but lacks required content (UA/randomization).")
        else:
            evidence.append(f"GitHub files not found via API (Status: {r_audit.status_code}).")
    except Exception as e:
        evidence.append(f"Error during GitHub API check: {str(e)}")

    # Priority 2: Check MCP tool call logs
    if not success:
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    audit_created = False
                    readme_created = False
                    for log in logs:
                        args = str(log.get("arguments", ""))
                        res = str(log.get("original_result", ""))
                        # Look for successful writes or git commits
                        if "error" not in res.lower():
                            if "mobile_audit.py" in args:
                                audit_created = True
                            if "README.md" in args:
                                readme_created = True
                    
                    if audit_created and readme_created:
                        success = True
                        evidence.append("MCP logs confirm successful file creation/repository operations.")
        except Exception as e:
            evidence.append(f"Error during MCP log check: {str(e)}")

    # Priority 3: Check Agent's text responses
    if not success:
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    assistant_responses = ""
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            assistant_responses += data.get("message", "").lower() + " "
                    
                    if "mobile_audit.py" in assistant_responses and "readme.md" in assistant_responses:
                        success = True
                        evidence.append("Agent's responses confirm task completion.")
        except Exception as e:
            evidence.append(f"Error during session log check: {str(e)}")

    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)