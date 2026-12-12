# Linux Hardware Q&A Assistant

## 1. Project Overview

The Linux Hardware Q&A Assistant is a Python-based chatbot that answers natural-language questions about a computer's hardware.

It uses an LLM with tool-calling capabilities to identify the required hardware information, collect system data through approved Linux commands, and provide easy-to-understand answers.

The project uses Ollama to run a locally hosted language model.

## 2. Technologies Used

- Python 3.12
- Ollama
- Qwen 2.5 (1.5B)
- Ollama Python SDK
- Ubuntu 24.04 / WSL2
- Linux system utilities

## 3. Features

- CPU information: processor model, architecture, physical cores and logical processors.
- Memory information: total, used, free and available memory.
- Storage information: visible storage devices, capacities and device models.
- GPU information: graphics devices visible through Linux/WSL.
- Natural-language questions and follow-up conversations.
- LLM-based tool selection.
- Error handling for missing utilities and command timeouts.
- Basic protection against destructive system-operation requests.

## 4. Project Structure

```text
linux-hardware-assistant/
│
├── ai_assistant.py
├── hardware_tools.py
├── requirements.txt
├── README.md
└── .gitignore
```

## 5. Installation and Setup

### Prerequisites

- Python 3.12
- Ollama installed
- Required Linux system utilities

### Clone the repository

```bash
git clone https://github.com/Prerana188/linux-hardware-assistant.git
cd linux-hardware-assistant
```

### Create a virtual environment

```bash
python3 -m venv venv
source venv/bin/activate
```

### Install dependencies

```bash
pip install -r requirements.txt
```

### Download the language model

```bash
ollama pull qwen2.5:1.5b
```

Ensure the Ollama service is running.

## 6. Run the Application

```bash
python ai_assistant.py
```

Type your hardware questions in natural language.

To exit:

```text
exit
```

## 7. Example Questions

- Which processor does my system use?
- How many physical CPU cores do I have?
- How much memory is available?
- Which storage device has the largest capacity?
- Which graphics device is detected?

## 8. Safety and Limitations

- Hardware collection uses an approved set of tools.
- Hardware information is collected using read-oriented system queries.
- Basic destructive-request blocking is implemented.
- Some hardware details may require elevated permissions.
- Missing utilities and timeouts may prevent hardware detection.
- WSL2 exposes virtualized hardware information, which may differ from physical laptop specifications.
- Physical GPU identification may not be available through WSL.

## 9. Future Improvements

- Add motherboard and BIOS information.
- Improve hardware detection across Linux distributions.
- Improve error handling and tool-call validation.
- Add automated unit tests.
- Improve privacy and configuration management.

## 10. Author

Developed as a Linux hardware information assistant project.
