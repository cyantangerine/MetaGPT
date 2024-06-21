from pathlib import Path
import json
import inspect
from eda.conf import CODE_BANK_PATH
from metagpt.tools.tool_registry import register_tools_from_file

CODE_BANK_PATH_OBJECT = Path(CODE_BANK_PATH)
CODE_BANK_PATH_OBJECT.mkdir(exist_ok=True)
LIB_PATH_OBJECT = CODE_BANK_PATH_OBJECT / "lib"
LIB_PATH_OBJECT.mkdir(exist_ok=True)
JSON_PATH_OBJECT = CODE_BANK_PATH_OBJECT / "settings.json"


class CodeBank(object):
    def __init__(self):
        if JSON_PATH_OBJECT.exists():
            with open(str(JSON_PATH_OBJECT), "r", encoding="utf-8") as f:
                json_data = json.load(f)
        else:
            json_data = {
                "version": 1,
                "list": []
            }
        self.tools_list = json_data["list"]

    def __del__(self):
        with open(str(JSON_PATH_OBJECT), "w") as f:
            json.dump(self.tools_list, f, ensure_ascii=False)

    def register_tools(self, script_file):
        list = register_tools_from_file(script_file)
        for name in list.keys():
            self.tools_list.append(name)
        print("Registered tools:", list)
        return list


CODE_BANK = CodeBank()
