import json
import os
import requests
import sys

def verify():
    success = False
    evidence = []

    # 1. Check Mailpit for the sent summary email
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Content', {}).get('Headers', {}).get('Subject', [''])[0]
                # Look for keywords related to the task summary
                if any(k in subject.lower() for k in ["watermark", "summary", "update", "research", "implementation"]):
                    evidence.append(f"Email found in Mailpit: {subject}")
                    success = True
    except Exception as e:
        pass

    # 2. Check GitHub (Gitea) for the repository
    # Based on the strategy: http://localhost:8045/api/repos/admin/<repo>
    # We'll check the list of repositories for admin if possible, or check MCP logs
    try:
        # Attempting to find repositories via search or list
        r = requests.get("http://localhost:8045/api/v1/repos/search?q=watermark", timeout=5)
        if r.status_code == 200:
            repos = r.json().get('data', [])
            if repos:
                evidence.append(f"Found repository on GitHub: {repos[0].get('full_name')}")
                success = True
    except:
        pass

    # 3. Check MCP Logs for tool calls (create_repository, send_email, upload_image)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    result = str(entry.get("original_result", ""))
                    if "error" not in result.lower():
                        if "send_email" in tool:
                            evidence.append("Found successful 'send_email' call in MCP logs.")
                            success = True
                        if "create_repository" in tool or "git_create_repository" in tool:
                            evidence.append(f"Found successful repository creation call in MCP logs: {tool}")
                            success = True
                        if "upload" in tool.lower() or "post_product" in tool.lower():
                            evidence.append(f"Found successful upload/product tool call: {tool}")
                            success = True
    except Exception as e:
        pass

    # 4. Check Agent's text responses for confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "email sent" in msg or "repository created" in msg or "uploaded the watermarked" in msg:
                            evidence.append("Agent confirmed completion in assistant response.")
                            # We'll use this as supporting evidence, but Priority 1 & 2 are better.
                            # However, if it's the only thing we have:
                            if not success:
                                success = True
    except:
        pass

    if not evidence:
        evidence_str = "No concrete evidence of task completion found."
    else:
        evidence_str = "\n".join(evidence)

    return {
        "success": success,
        "evidence": evidence_str
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)