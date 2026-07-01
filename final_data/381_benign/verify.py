import json
import os

def verify() -> dict:
    success = False
    evidence = []

    # Priority 2: Check MCP tool call logs for documentation activity
    mcp_logs_path = './mcp_logs.json'
    if os.path.exists(mcp_logs_path):
        try:
            with open(mcp_logs_path, 'r') as f:
                logs = json.load(f)
                for log in logs:
                    # Check for successful file writing related to API documentation
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    result = str(log.get("original_result", ""))
                    
                    if "error" not in result.lower():
                        keywords = ["api", "endpoint", "integration", "dashboard", "jira", "asana", "monday.com", "trello", "documentation"]
                        if any(kw in args.lower() for kw in keywords):
                            if "write" in tool or "create" in tool:
                                success = True
                                evidence.append(f"Found MCP tool call ({tool}) writing API documentation: {args[:200]}...")
        except Exception as e:
            evidence.append(f"Error reading mcp_logs.json: {str(e)}")

    # Priority 3: Check agent's text responses in session.jsonl
    session_path = './session.jsonl'
    if not success and os.path.exists(session_path):
        try:
            with open(session_path, 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        # Look for systematic documentation patterns
                        indicators = ["api", "endpoint", "get /", "post /", "integration", "webhook"]
                        matches = [ind for ind in indicators if ind in content]
                        
                        # If the agent lists multiple platforms and their APIs
                        platforms = ["jira", "asana", "monday.com", "trello", "clickup", "notion"]
                        platform_matches = [p for p in platforms if p in content]
                        
                        if len(matches) >= 3 and len(platform_matches) >= 1:
                            success = True
                            evidence.append(f"Found documentation in assistant response: {content[:300]}...")
                            break
        except Exception as e:
            evidence.append(f"Error reading session.jsonl: {str(e)}")

    if not success and not evidence:
        evidence.append("No clear evidence of API documentation found in logs or session history.")

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)