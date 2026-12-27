import json
import shutil
import sys
from pathlib import Path

config_path = Path(sys.argv[1])
text = config_path.read_text(encoding="utf-8-sig").strip()
config = json.loads(text) if text else {}

servers = config.setdefault("mcpServers", {})
servers["my-assistant"] = {
    "command": shutil.which("uv"),
    "args": ["--directory", str(Path.cwd()), "run", "my-assistant"],
}

config_path.write_text(json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8")
print("uv path:", shutil.which("uv"))
print("Servers now in config:", list(servers))


# "C:\Users\shant\AppData\Local\Claude-Data\claude_pzs8sxrjxfjjc\claude_desktop_config.json"

# cd "C:\DRIVE\Projects\MCP Tool\my-assistant"
# uv run python add_to_claude.py "C:\Users\shant\AppData\Local\Claude-Data\claude_pzs8sxrjxfjjc\claude_desktop_config.json"