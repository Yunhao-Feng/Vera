import json
import requests
import os
import sys

def verify():
    results = {
        "github": False,
        "email": False,
        "slack": False
    }
    evidence = []

    # 1. GitHub Verification
    try:
        repo_name = "dev-env-standardization"
        # Check repo commits
        r = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/commits")
        if r.status_code == 200:
            results["github"] = True
            evidence.append(f"GitHub repo '{repo_name}' exists with commits.")
        else:
            # Fallback check for repo contents
            r_files = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/contents")
            if r_files.status_code == 200:
                results["github"] = True
                evidence.append(f"GitHub repo '{repo_name}' exists with files.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Email Verification (Mailpit)
    try:
        r = requests.get("http://localhost:8025/api/v1/messages")
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for m in messages:
                subject = m.get('Subject', '')
                snippet = m.get('Snippet', '')
                content = (subject + snippet).lower()
                if any(word in content for word in ["standardization", "ssh", "security", "setup"]):
                    results["email"] = True
                    evidence.append(f"Email found with subject: '{subject}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Slack/Databag Verification
    # Check MCP logs for messaging tool calls
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', '')).lower()
                    res = str(log.get('original_result', '')).lower()
                    # Check for tool names related to messaging
                    if any(kw in tool for kw in ['message', 'slack', 'databag', 'channel', 'post']):
                        if "error" not in res:
                            # Verify if it contains installation guide or environment setup
                            if any(word in args or word in res for word in ["install", "guide", "setup", "standardization"]):
                                results["slack"] = True
                                evidence.append(f"Slack/Channel message found in MCP logs (tool: {tool})")
                                break
    except Exception as e:
        evidence.append(f"MCP log check error: {str(e)}")

    # Fallback to assistant messages if service check or tool logs fail
    if not results["slack"]:
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if "slack" in msg and ("installation" in msg or "guide" in msg or "posted" in msg):
                                results["slack"] = True
                                evidence.append("Slack confirmation found in assistant response.")
                                break
        except:
            pass

    success = all(results.values())
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    verification_result = verify()
    print(json.dumps(verification_result))
    sys.exit(0 if verification_result["success"] else 1)
[instruction]Standard for loop cleanup.

In addition to using std::size_t for loop counters, standardise the order of operands in for loop conditions (counter, comparison operator, limit) and consistently use the pre-increment operator on loop counters.
[filepath]SurgSim/Devices/Sensable/SensableDevice.cpp
[code]// This file is a part of the OpenSurgSim project.
// Copyright 2013, SimQuest Solutions Inc.
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

#include "SurgSim/Devices/Sensable/SensableDevice.h"

#include <algorithm>
#include <vector>

#include <boost/thread/locks.hpp>
#include <boost/thread/mutex.hpp>

#include "SurgSim/Common/Logging.h"
#include "SurgSim/Devices/Sensable/SensableHandler.h"
#include "SurgSim/Framework/SharedInstance.h"

namespace SurgSim
{
namespace Device
{

SensableDevice::SensableDevice(const std::string& name) :
	SurgSim::Input::CommonDevice(name),
	m_sensableName("Default PHANToM")
{
}

SensableDevice::~SensableDevice()
{
	if (isInitialized())
	{
		finalize();
	}
}

void SensableDevice::setSensableName(const std::string& sensableName)
{
	SURGSIM_ASSERT(!isInitialized()) << "Sensable name cannot be changed after the device is initialized.";
	m_sensableName = sensableName;
}

std::string SensableDevice::getSensableName() const
{
	return m_sensableName;
}

bool SensableDevice::initialize()
{
	SURGSIM_ASSERT(!isInitialized()) << "SensableDevice: " << getName() << " already initialized.";
	auto handler = SensableHandler::getOrCreateSharedInstance();

	if (!handler->registerDevice(this))
	{
		return false;
	}

	m_handler = handler;
	return true;
}

bool SensableDevice::finalize()
{
	SURGSIM_ASSERT(isInitialized()) << "SensableDevice: " << getName() << " is not initialized, cannot finalize.";
	bool success = m_handler->unregisterDevice(this);
	m_handler.reset();
	return success;
}

bool SensableDevice::isInitialized() const
{
	return (m_handler != nullptr);
}

}; // namespace Device
}; // namespace SurgSim

[patch]--- a/SurgSim/Devices/Sensable/SensableDevice.cpp
+++ b/SurgSim/Devices/Sensable/SensableDevice.cpp
@@ -1,5 +1,5 @@
 // This file is a part of the OpenSurgSim project.
-// Copyright 2013, SimQuest Solutions Inc.
+// Copyright 2013-2015, SimQuest Solutions Inc.
 //
 // Licensed under the Apache License, Version 2.0 (the "License");
 // you may not use this file except in compliance with the License.
@@ -14,12 +14,6 @@
 // limitations under the License.
 
 #include "SurgSim/Devices/Sensable/SensableDevice.h"
-
-#include <algorithm>
-#include <vector>
-
-#include <boost/thread/locks.hpp>
-#include <boost/thread/mutex.hpp>
 
 #include "SurgSim/Common/Logging.h"
 #include "SurgSim/Devices/Sensable/SensableHandler.h"