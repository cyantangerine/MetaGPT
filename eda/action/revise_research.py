import re
import asyncio
from metagpt.actions import Action

PROMPT_TEMPLATE = """You are a good reporter. You should revise an original report (in the section 2), and response a WHOLE report base on original report which can not loss any information which revised by the FOLLOWING suggestions (in the section 1).

===== Section 1. Suggestions =====
{suggestions}

===== Section 2. Original Report Begin =====
{search_results}
"""


class ReviseResearchByEva(Action):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    async def run(self, topic, suggestions: str, research: str, system_msg):
        prompt = PROMPT_TEMPLATE.format(suggestions=suggestions,search_results=research)
        rsp = await self._aask(prompt, [system_msg])
        return rsp

