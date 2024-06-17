import re
import asyncio
from metagpt.actions import Action

PROMPT_TEMPLATE = """
    你是一个专业的数据分析师，这是一个有关“{topic}”的调研报告，请检查以下描述是否存在错误，并分条叙述： {instruction}
    """


class SimpleEvaluation(Action):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    async def run(self, topic: str, instruction: str):
        prompt = PROMPT_TEMPLATE.format(topic=topic, instruction=instruction)
        rsp = await self._aask(prompt)
        return rsp

    # @staticmethod
    # def parse_code(rsp):
    #     pattern = r'```python(.*)```'
    #     match = re.search(pattern, rsp, re.DOTALL)
    #     code_text = match.group(1) if match else rsp
    #     return code_text
