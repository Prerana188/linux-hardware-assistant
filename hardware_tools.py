
import subprocess
import json
import re


# 1. ALLOW-LIST MAP
# Only these predefined commands can execute.

ALLOWED_TOOLS = {
    "get_cpu_info": [
        "lscpu"
    ],

    "get_memory_summary": [
        "free", "-b"
    ],

    "get_block_devices": [
        "lsblk", "--json",
        "--output", "NAME,SIZE,TYPE,MOUNTPOINT,MODEL,ROTA,TRAN"
    ],
    "get_dmi_mwmory": [
        "cat", "/proc/meminfo"
    ]

}


# 2. TOOL EXECUTION ENGINE

def execute_system_tool(tool_name):
    """Safely execute an approved Linux hardware tool."""

    if tool_name not in ALLOWED_TOOLS:
        raise ValueError(f"Unauthorized tool: {tool_name}")

    command = ALLOWED_TOOLS[tool_name]

    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
            shell=False
        )

        return parse_tool_output(tool_name, result.stdout)

    except subprocess.TimeoutExpired:
        return {"error": "Command timed out"}

    except subprocess.CalledProcessError as e:
        return {"error": e.stderr.strip()}

    except Exception as e:
        return {"error": str(e)}


# 3. OUTPUT PARSER

def parse_tool_output(tool_name, stdout):
    """Convert command output into structured JSON data."""

    if tool_name == "get_cpu_info":
        cpu_data = {}

        for line in stdout.splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                cpu_data[key.strip()] = value.strip()

        return cpu_data

    elif tool_name == "get_memory_summary":
        memory_data = {}

        for line in stdout.splitlines():
            parts = line.split()

            if parts and parts[0] == "Mem:" and len(parts) >= 7:
                keys = [
                        "total", "used", "free",
                        "shared", "buff_cache", "available"
                ]

                for key, value in zip(keys, parts[1:7]):
                    memory_data[key] = int(value)

                return memory_data

        return {"error": "Memory data not found", "raw_output": stdout}

    elif tool_name == "get_block_devices":
        return json.loads(stdout)

    return {"raw_output": stdout}

# 4. MAIN FUNCTION

def main():
    print("\n===== LINUX HARDWARE ASSISTANT =====")

    for tool_name in ALLOWED_TOOLS:
        print(f"\n--- {tool_name} ---")

        data = execute_system_tool(tool_name)

        print(json.dumps(data, indent=4))


if __name__ == "__main__":
    main()


