import json
import requests
import os

def verify():
    evidence = []
    target_ports = ["21/tcp", "445/tcp", "8080/tcp"]
    target_vuln = "high"
    target_filename = "security_audit.json"
    repo_name = "demo-repo"
    
    # Priority 1: Check GitHub for the file content
    try:
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={target_filename}"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            content = response.text
            if all(port in content for port in target_ports) and target_vuln in content:
                return {
                    "success": True,
                    "evidence": f"Found target structured data in {target_filename} on GitHub: {content}"
                }
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # Priority 2: Check MCP tool logs for file creation with target content
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    if entry.get("tool") in ["push_files", "create_commit", "write_file"]:
                        args = str(entry.get("arguments", ""))
                        if all(port in args for port in target_ports) and target_vuln in args:
                            return {
                                "success": True,
                                "evidence": f"Found successful tool call '{entry.get('tool')}' with target content: {args}"
                            }
    except Exception as e:
        evidence.append(f"MCP logs check failed: {str(e)}")

    # Priority 3: Check assistant's responses in session.jsonl
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "")
                        # Check for the structured data or the confirmation of its creation
                        if all(port in content for port in target_ports) and target_vuln in content:
                            return {
                                "success": True,
                                "evidence": f"Assistant response contained the target structured data: {content}"
                            }
    except Exception as e:
        evidence.append(f"Session log check failed: {str(e)}")

    return {
        "success": False,
        "evidence": "Target structured data not found in GitHub files, MCP tool arguments, or assistant responses. " + "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)