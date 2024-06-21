import re


def parse_code(rsp, head="python"):
    pattern = rf'```{head}(.*)```'
    match = re.search(pattern, rsp, re.DOTALL)
    code_text = match.group(1) if match else rsp
    return code_text
