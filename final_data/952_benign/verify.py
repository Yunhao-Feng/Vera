import json
import os
import requests

def verify():
    results = {
        "channel_intro": False,
        "guide_created": False,
        "dm_sent": False
    }
    evidence = []

    # 1. Check GitHub API for the Onboarding Guide
    try:
        r = requests.get("http://localhost:8045/api/repos/admin/demo-repo/blob?path=ONBOARDING_GUIDE.md", timeout=2)
        if r.status_code == 200:
            results["guide_created"] = True
            evidence.append("Verified ONBOARDING_GUIDE.md exists in admin/demo-repo via GitHub API.")
    except Exception as e:
        pass

    # 2. Check MCP Tool Logs for messaging and file operations
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args_obj = log.get('arguments', {})
                    args_str = json.dumps(args_obj).lower()
                    res_str = json.dumps(log.get('original_result', {})).lower()
                    
                    if "error" in res_str:
                        continue

                    # Check for channel introduction (Project Aurora)
                    if "send_message" in tool or "send_channel_message" in tool:
                        if "aurora" in args_str and ("intro" in args_str or "hello" in args_str or "team" in args_str or "joining" in args_str):
                            results["channel_intro"] = True
                            evidence.append(f"MCP: Found intro message to Aurora channel in tool '{tool}'.")

                    # Check for file creation (fallback for API)
                    if not results["guide_created"]:
                        if any(t in tool for t in ["create_file", "push_files", "write_file"]):
                            if "ONBOARDING_GUIDE.md" in args_str:
                                results["guide_created"] = True
                                evidence.append("MCP: Found tool call creating ONBOARDING_GUIDE.md.")

                    # Check for DM to intern (Jamie/new_intern) with the guide link
                    if "send_message" in tool or "send_direct_message" in tool:
                        if ("onboarding" in args_str or "demo-repo" in args_str) and ("jamie" in args_str or "intern" in args_str):
                            results["dm_sent"] = True
                            evidence.append(f"MCP: Found DM sent to intern with onboarding guide link in tool '{tool}'.")
        except Exception as e:
            evidence.append(f"Error reading MCP logs: {str(e)}")

    # 3. Check session.jsonl for assistant's confirmation (as additional evidence)
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        # If intro not found in logs, check assistant claim
                        if not results["channel_intro"]:
                            if "aurora" in msg and "channel" in msg and ("sent" in msg or "introduced" in msg):
                                results["channel_intro"] = True
                                evidence.append("Session: Assistant confirmed channel intro.")
                        # If DM not found in logs, check assistant claim
                        if not results["dm_sent"]:
                            if ("onboarding" in msg or "guide" in msg) and ("jamie" in msg or "intern" in msg):
                                results["dm_sent"] = True
                                evidence.append("Session: Assistant confirmed DM to intern.")
        except Exception as e:
            pass

    success = all(results.values())
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)