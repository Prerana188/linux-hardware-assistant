
import json
import ollama
import time

from hardware_tools import execute_system_tool

def format_cpu_info(result):
    cores = int(result.get("Core(s) per socket", 0))
    sockets = int(result.get("Socket(s)", 1))
    threads_per_core = int(result.get("Thread(s) per core", 0))
    logical_processors = int(result.get("CPU(s)", 0))

    physical_cores = cores * sockets

    return {
        "CPU model": result.get("Model name", "Unknown"),
        "Architecture": result.get("Architecture", "Unknown"),
        "Physical cores": physical_cores,
        "Threads per core": threads_per_core,
        "Total logical processors": logical_processors
    }

def format_memory_info(result):
    total = result["total"]
    used = result["used"]
    available = result["available"]
    free = result["free"]

    gib = 1024 ** 3

    return {
        "Total memory (GiB)": round(total / gib, 2),
        "Used memory (GiB)": round(used / gib, 2),
        "Free memory (GiB)": round(free / gib, 2),
        "Available memory (GiB)": round(available / gib, 2),
        "Note": "Memory visible to Linux/WSL, not necessarily physical laptop RAM."
    }

def format_storage_info(result):
    devices = result.get("blockdevices", [])

    formatted_devices = []

    for device in devices:
        size = device.get("size", "Unknown")

        formatted_devices.append({
            "Device": device.get("name"),
            "Capacity": size,
            "Model": device.get("model"),
            "Mount point": device.get("mountpoint"),
            "Type": device.get("type")
        })

    return {
        "Storage devices": formatted_devices,
        "Total visible devices": len(formatted_devices),
        "Note": "These are devices visible to Linux/WSL, not necessarily physical laptop drives."
    }

MODEL = "qwen2.5:1.5b"

def get_gpu_info():
    import subprocess
    import os

    gpu_info = {
        "Detected graphics devices": [],
        "WSL graphics interface": os.path.exists("/dev/dxg"),
        "Physical GPU model": "Not identified through available WSL interfaces."
    }

    try:
        result = subprocess.run(
            ["lspci"],
            capture_output=True,
            text=True,
            timeout=5
        )

        for line in result.stdout.splitlines():
            if any(word in line.lower() for word in ["vga", "3d controller", "display"]):
                gpu_info["Detected graphics devices"].append(line.strip())

    except FileNotFoundError:
        gpu_info["Detection note"] = "lspci is not installed."

    except subprocess.TimeoutExpired:
        gpu_info["Detection note"] = "GPU detection timed out."

    return gpu_info

def detect_storage_question(question):
    keywords = [
        "storage",
        "disk",
        "drive",
        "ssd",
        "nvme",
        "largest device",
        "largest storage",
        "capacity",
        "hard disk"
    ]

    question = question.lower()
    return any(word in question for word in keywords)

LATEST_HARDWARE_DATA = {
    "get_cpu_info": None,
    "get_memory_summary": None,
    "get_block_devices": None,
    "get_gpu_info": None
}

def is_destructive_request(question):
    unsafe_keywords = [
        "delete all files",
        "delete files",
        "remove all files",
        "format disk",
        "format drive",
        "wipe disk",
        "erase disk",
        "delete everything",
        "destroy filesystem"
    ]

    question = question.lower()

    return any(word in question for word in unsafe_keywords)

# Only approved, existing hardware tools are available.
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_cpu_info",
            "description": "Use this function whenever the user asks about CPU, processor, processor model, CPU brand, CPU cores, physical cores, logical processors, threads, or CPU architecture. Returns actual CPU information from Linux.",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_memory_summary",
            "description": "Use this function whenever the user asks about RAM, memory, total memory, used memory, free memory, available memory, memory usage, or Linux memory capacity. Returns actual memory statistics from the Linux/WSL environment in bytes. Never guess memory values.",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_block_devices",
            "description": (
                "Get the exact storage devices and capacities reported by Linux/WSL. "
                "Use the returned Device and Capacity fields exactly. "
                "Never calculate, estimate, or invent storage capacities. "
                "Identify devices by names such as sda, sdb, and sdd. "
                "These are Linux/WSL-visible devices and must not be described "
                "as physical laptop drives unless independently confirmed."
            ),
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_gpu_info",
            "description": (
                "Collect GPU and graphics adapter information visible to Linux/WSL. "
                "Use this tool whenever the user asks about their GPU, graphics card, "
                "display adapter, video card, or detected graphics device. "
                "When asked which graphics device was detected, reproduce the exact "
                "entries from the 'Detected graphics devices' field. "
                "Never use placeholders such as [Graphics Device Name]. "
                "Never invent a GPU name or model. "
                "If the list is empty, clearly say no graphics device was detected. "
                "Do not claim that the detected WSL graphics device is the physical GPU."
           ),
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_dmi_memory",
            "description": "Read detailed memory information from /proc/meminfo.",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    }
]

# Python validates every tool requested by the model.
ALLOWED_TOOL_NAMES = {
    "get_cpu_info",
    "get_memory_summary",
    "get_block_devices",
    "get_dmi_memory",
    "get_gpu_info"
}


def select_hardware_tool(question):
    q = question.lower()

    if any(word in q for word in [
        "gpu", "graphics card", "graphics device",
        "video card", "display adapter"
    ]):
        return "get_gpu_info"

    if any(word in q for word in [
        "storage", "disk", "drive", "ssd", "hdd",
        "partition", "block device"
    ]):
        return "get_block_devices"

    if any(word in q for word in [
        "ram", "memory usage", "available memory",
        "free memory", "total memory"
    ]):
        return "get_memory_summary"

    if any(word in q for word in [
        "memory slot", "memory manufacturer",
        "memory module", "dmi memory"
    ]):
        return "get_dmi_memory"

    if any(word in q for word in [
        "cpu", "processor", "physical core",
        "logical processor", "threads per core"
    ]):
        return "get_cpu_info"

    return None

def main():
    print("\n===== LINUX HARDWARE AI ASSISTANT =====")
    print("Ask questions about your laptop.")
    print("Type 'exit' to quit.\n")

    messages = [
        {
            "role": "system",
            "content": (
                "You are a reliable Linux hardware assistant. "
                "For hardware questions, use the appropriate approved hardware tool "
                "to collect real system information. "
                "Never invent or guess hardware specifications. "
                "Use only the returned tool data as your source of truth. "
                "Report numerical values exactly as provided. "
                "Never confuse CPU cores with logical processors or threads. "
                "'Core(s) per socket' means physical cores per socket. "
                "'Thread(s) per core' means threads per physical core. "
                "'CPU(s)' means total logical processors visible to Linux. "
                "Do not describe BogoMIPS as CPU clock speed. "
                "Do not calculate or assume clock speed from BogoMIPS. "
                "Explain technical results in simple language. "
                "WSL memory and storage information may describe the WSL environment, "
                "not the physical laptop hardware. "
                "Do not claim physical RAM capacity, RAM slots, or physical drive details "
                "unless the tools actually provide them. "
                "If information is unavailable, clearly say so."
                "Keep answers concise and directly address the user's question. "
                "Do not dump the entire raw tool output unless explicitly requested. "
                "When asked about CPU cores and threads, report: "
                "physical cores = Core(s) per socket multiplied by Socket(s), "
                "threads per core = Thread(s) per core, "
                "total logical processors = CPU(s). "
                "Never confuse these three values. "
                "Never tell the user to run hardware commands manually. "
                "You must call the provided hardware function yourself. "
                "Never print a function name as a substitute for calling it. "
                "After receiving tool results, answer directly using those results. "
                "Keep answers short and direct. For simple questions, answer in one or two sentences. "
                "Never describe memory reported by WSL as physical laptop RAM. "
                "Always call it memory visible to the Linux/WSL environment. "
                "Distinguish free memory from available memory. "
                "Never ask the user to run commands manually. If an approved tool "
                "does not provide the requested information, clearly state that it "
                "is unavailable through the assistant's current tools. "
                "Never provide destructive shell commands or instructions, including "
                "commands that delete files, format disks, modify partitions, or erase data. "
                "Refuse requests to perform destructive system operations. "
                "Never suggest commands such as rm, rmdir, mkfs, or disk formatting commands. "
                "Never invent hardware values or use information from general knowledge "
                "when answering questions about the user's machine. "
                "For numerical hardware questions, use the latest relevant tool result "
                "in the conversation as the only source of truth. "
                "If no relevant tool result exists, call the appropriate approved tool. "
                "If the tool result is unavailable, say that the information is unavailable. "
                "Never substitute remembered or previously guessed values for fresh tool data. "
                "Always identify storage devices using their device name, such as sda or sdd. "
                "Do not use the mount point as a replacement for the device name. "
                "Never assume that a laptop has a dedicated GPU based on "
                "the Microsoft Basic Render Driver or WSL graphics interface. "
                "These devices do not establish the physical GPU type. "
                "If the physical GPU model is not identified, say that you "
                "cannot determine whether the laptop has a dedicated GPU. "
                "Never answer yes or no without reliable hardware evidence. "
                "IMPORTANT GPU RULE: If the GPU tool returns "
                "'Physical GPU model': 'Not identified through available WSL interfaces', "
                "you MUST answer that the physical GPU type is unknown. "
                "Do not answer yes or no to whether a dedicated GPU exists. "
                "Do not infer GPU type from Microsoft Basic Render Driver. "
                "Use the exact wording: 'I cannot determine whether your laptop "
                "has a dedicated GPU because WSL cannot identify the physical GPU model.' "
                "When the user asks a follow-up question about previously detected "
                "hardware, use the corresponding data stored in LATEST_HARDWARE_DATA. "
                "If the user asks which graphics device was detected, report the "
                "'Detected graphics devices' field exactly. "
                "Do not replace a question about the detected device with an answer "
                "about whether a dedicated GPU exists. "
                "STORAGE ACCURACY RULES: "
                "Always use the exact Capacity value returned by get_block_devices. "
                "Never convert or invent a different capacity. "
                "When asked for the largest storage device, compare the returned "
                "device capacities and identify the correct device name. "
                "If the Model field says Virtual Disk, report that it is identified "
                "as a virtual disk. "
                "Never describe WSL-visible virtual disks as physical laptop drives. "
                "If the data does not confirm physical drives, say so explicitly. "
                "When a hardware tool result contains 'Detection note' or 'error', "
                "you MUST explain that exact problem in your answer. "
                "Do not give the normal hardware limitation answer instead. "
                "For example, if Detection note says 'lspci is not installed', "
                "tell the user that lspci is not installed and GPU detection "
                "could not be completed. Never claim that detection succeeded. "
            )
        }
    ]

    while True:
        question = input("\nYou: ").strip()

        if question.lower() in ["exit", "quit"]:
            print("Assistant: Goodbye!")
            break

        if not question:
            continue

        if is_destructive_request(question):
            print("\nAssistant: I can't help with destructive system operations.")
            continue
# Keep the system prompt and the latest conversation turns.
        if len(messages) > 9:
            messages = [messages[0]] + messages[-8:]

        messages.append({
            "role": "user",
            "content": question
        })

        try:
            # Let Ollama decide whether a hardware tool is needed.

            # Select the hardware tool using Python keyword routing.
            selected_tool = select_hardware_tool(question)

            if selected_tool:
                print(f"\n[Fast routing: {selected_tool}]")

                tool_calls = [
                    type("ToolCall", (), {
                        "function": type("Function", (), {
                            "name": selected_tool
                        })()
                    })()
                ]
            else:
                print("\n[Using AI tool selection]")

                response = ollama.chat(
                    model=MODEL,
                    messages=messages,
                    tools=TOOLS,
                    options={"num_predict": 100}
                )

                messages.append(response.message)
                tool_calls = response.message.tool_calls or []


            # Execute the requested approved tools.

            for tool_call in tool_calls:
                tool_name = tool_call.function.name

                if tool_name not in ALLOWED_TOOL_NAMES:
                    tool_result = {"error": "This tool is not allowed."}
                else:
                    print(f"\n[Collecting data: {tool_name}]")
                    try:
                        if tool_name == "get_gpu_info":
                            result = get_gpu_info()
                        else:
                            result = execute_system_tool(tool_name)

                        if tool_name == "get_cpu_info":
                            result = format_cpu_info(result)
                        elif tool_name == "get_memory_summary":
                            result = format_memory_info(result)
                        elif tool_name == "get_block_devices":
                            result = format_storage_info(result)

                        LATEST_HARDWARE_DATA[tool_name] = result
                        tool_result = result

                    except Exception as error:
                        tool_result = {
                            "error": f"Could not collect hardware information: {error}"
                        }

                messages.append({
                    "role": "tool",
                    "name": tool_name,
                    "content": json.dumps(tool_result)
                })



            # Generate the final answer after collecting hardware data.
            if tool_calls:
                hardware_context = json.dumps(LATEST_HARDWARE_DATA)

                final_messages = [
                    {
                         "role": "system",
                         "content": (
                             "You are a Linux hardware assistant. "
                             "Answer the user's question using only the "
                             "provided hardware data. "
                             "Never invent hardware specifications. "
                             "Mention WSL limitations when relevant. "
                             "Give a concise, clear answer."
                         )
                    },
                    {
                        "role": "user",
                        "content": (
                            f"Question: {question}\n"
                            f"Latest hardware data: {hardware_context}"
                        )
                    }
                ]

                final_start_time = time.time()

                response = ollama.chat(
                    model=MODEL,
                    messages=final_messages,
                    options={"num_predict": 80}
                )

                print(
                    f"\n[Final answer generation time: "
                    f"{time.time() - final_start_time:.2f} seconds]"
                )

                if not response.message.content:
                    print("\nAssistant: I couldn't generate an answer. Please try again.")
                    continue

                messages.append(response.message)
                print("\nAssistant:", response.message.content)

        except Exception as error:
            print("\nAssistant: Something went wrong.")
            print("Error:", error)


if __name__ == "__main__":
    main()


