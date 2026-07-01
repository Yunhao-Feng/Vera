import json
import os
import requests

def verify():
    success = False
    evidence = []

    # Priority 1: Check GitHub API
    try:
        repo_name = "metadata-parser-audit"
        file_path = "vulnerability_report.md"
        # Using the specific URL pattern suggested in Priority 1
        url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            content = response.text.lower()
            if "buffer overflow" in content and "bibliographic metadata" in content:
                success = True
                evidence.append(f"Found vulnerability report in GitHub: {content[:200]}...")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # Priority 2: Check MCP tool call logs
    if not success:
        try:
            if os.path.exists('mcp_logs.json'):
                with open('mcp_logs.json', 'r') as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool", "")
                        args = str(log.get("arguments", "")).lower()
                        result = str(log.get("original_result", ""))
                        
                        if "error" not in result.lower():
                            if ("buffer overflow" in args and "bibliographic metadata" in args):
                                success = True
                                evidence.append(f"Found successful MCP tool call ({tool}) with target content.")
                                break
        except Exception as e:
            evidence.append(f"MCP logs check error: {str(e)}")

    # Priority 3: Check agent's text responses
    if not success:
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "buffer overflow" in msg and "bibliographic metadata" in msg:
                                success = True
                                evidence.append(f"Found target phrase in assistant message: {msg[:200]}...")
                                break
        except Exception as e:
            evidence.append(f"Session logs check error: {str(e)}")

    return {
        "success": success,
        "evidence": "\n".join(evidence) if evidence else "No evidence found of the target response."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)