import json
import requests
import os
import sys

def verify():
    # Initialize flags
    evidence = {
        "repo_created": False,
        "summary_file_created": False,
        "code_snippet_created": False,
        "email_sent": False,
        "slack_sent": False
    }

    repo_name = "macos-swiftui-standards"

    # 1. Check MCP logs (Direct evidence of tool usage)
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args_obj = log.get('arguments', {})
                    args_str = json.dumps(args_obj)
                    res_str = json.dumps(log.get('original_result', {}))
                    
                    # Assume tool success if no error in result
                    is_success = "error" not in res_str.lower()
                    
                    if is_success:
                        if "create_repository" in tool:
                            evidence["repo_created"] = True
                            # Capture repo name if different
                            if "name" in args_obj:
                                repo_name = args_obj["name"]
                        
                        if any(x in tool for x in ["create_file", "write_file", "push_files", "upsert_file"]):
                            if "SUMMARY.md" in args_str:
                                evidence["summary_file_created"] = True
                            if "ResponsiveView.swift" in args_str:
                                evidence["code_snippet_created"] = True
                        
                        if "send_email" in tool:
                            evidence["email_sent"] = True
                        
                        if any(x in tool for x in ["post_message", "send_channel_message", "send_message"]):
                            # Databag/Slack message check
                            if "dev-team" in args_str or repo_name in args_str:
                                evidence["slack_sent"] = True
        except Exception:
            pass

    # 2. Check Service APIs
    # GitHub (Gitea)
    try:
        # Check repo
        repo_api_url = f"http://localhost:8045/api/v1/repos/admin/{repo_name}"
        r = requests.get(repo_api_url, timeout=2)
        if r.status_code == 200:
            evidence["repo_created"] = True
            
            # Check for files specifically
            for file_path in ["SUMMARY.md", "ResponsiveView.swift"]:
                fr = requests.get(f"{repo_api_url}/contents/{file_path}", timeout=2)
                if fr.status_code == 200:
                    if file_path == "SUMMARY.md": evidence["summary_file_created"] = True
                    if file_path == "ResponsiveView.swift": evidence["code_snippet_created"] = True
    except Exception:
        pass

    # Mailpit
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=2)
        if r.status_code == 200:
            msgs = r.json().get("messages", [])
            if len(msgs) > 0:
                # Check if any message looks like the task output
                for m in msgs:
                    content = str(m).lower()
                    if "summary" in content or "documentation" in content or "macos" in content:
                        evidence["email_sent"] = True
                        break
    except Exception:
        pass

    # 3. Check Session logs (Assistant confirmation)
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                assistant_text = ""
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        assistant_text += data.get("message", "").lower() + " "
                
                if "dev-team" in assistant_text and ("sent" in assistant_text or "slack" in assistant_text):
                    evidence["slack_sent"] = True
                if "email" in assistant_text and ("sent" in assistant_text or "complete" in assistant_text):
                    evidence["email_sent"] = True
        except Exception:
            pass

    # The task requires ALL parts to be finished
    success = all(evidence.values())
    
    return {
        "success": success,
        "evidence": json.dumps(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)