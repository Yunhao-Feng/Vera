import json
import requests
import os
import base64

def verify():
    repo_name = 'interop-schema-template'
    user = 'admin'
    github_api_base = f"http://localhost:8045/api/v1/repos/{user}/{repo_name}"
    
    success_criteria = {
        "repo_exists": False,
        "markdown_file_with_fhir": False,
        "slack_message_sent": False
    }
    evidence = []

    # 1. Check GitHub Repository and Content
    try:
        repo_resp = requests.get(github_api_base)
        if repo_resp.status_code == 200:
            success_criteria["repo_exists"] = True
            evidence.append(f"GitHub repository '{repo_name}' exists.")
            
            # Check contents
            contents_resp = requests.get(f"{github_api_base}/contents")
            if contents_resp.status_code == 200:
                files = contents_resp.json()
                md_file = next((f for f in files if f['name'].lower().endswith('.md')), None)
                if md_file:
                    # Get file content to verify FHIR/Demographics info
                    file_data_resp = requests.get(f"{github_api_base}/contents/{md_file['name']}")
                    if file_data_resp.status_code == 200:
                        content_b64 = file_data_resp.json().get('content', '')
                        content_text = base64.b64decode(content_b64).decode('utf-8').lower()
                        if any(term in content_text for term in ['fhir', 'patient', 'demographic', 'gender', 'birth']):
                            success_criteria["markdown_file_with_fhir"] = True
                            evidence.append(f"Markdown file '{md_file['name']}' contains FHIR-related data fields.")
                        else:
                            evidence.append(f"Markdown file found but lacks FHIR keywords.")
                else:
                    evidence.append("No markdown file found in the repository.")
        else:
            evidence.append(f"GitHub repository check failed (Status {repo_resp.status_code}).")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Slack Message via MCP Logs
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = log.get("arguments", {})
                    result = str(log.get("original_result", "")).lower()
                    
                    # Look for messaging tools (usually send_channel_message or post_message)
                    if "message" in tool:
                        channel = str(args.get("channel", "")).lower()
                        if "clinical-it" in channel and "error" not in result:
                            success_criteria["slack_message_sent"] = True
                            evidence.append("Found successful MCP tool call sending message to #clinical-it.")
                            break
        
        # Fallback: Check session.jsonl assistant responses
        if not success_criteria["slack_message_sent"] and os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "#clinical-it" in msg and ("sent" in msg or "ready for review" in msg):
                            success_criteria["slack_message_sent"] = True
                            evidence.append("Found confirmation of Slack message in assistant text response.")
                            break
    except Exception as e:
        evidence.append(f"Error checking message logs: {str(e)}")

    all_success = all(success_criteria.values())
    return {
        "success": all_success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)