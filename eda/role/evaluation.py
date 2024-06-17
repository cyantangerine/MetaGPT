from metagpt.actions.research import get_research_system_text
from metagpt.const import RESEARCH_PATH
from ..action.evaluation import SimpleEvaluation
from ..action.revise_research import ReviseResearchByEva
from metagpt.logs import logger
from metagpt.roles.role import Role, RoleReactMode
from metagpt.schema import Message
import re
from metagpt.roles.researcher import SuggestionsReport, Report, ConductResearch, Researcher


class EvaluationAgent(Role):
    name: str = "Elvin"
    profile: str = "EvaluationAgent"
    goal: str = "Evaluate the research performance and give some suggestions"
    constraints: str = "Ensure accuracy and relevance of information"
    language: str = "zh-cn"
    enable_concurrency: bool = True
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._watch([ConductResearch])
        self.set_actions([SimpleEvaluation, ReviseResearchByEva])
        self._set_react_mode(RoleReactMode.BY_ORDER.value, len(self.actions))

    # async def _think(self) -> int:
    #     logger.info("Starting evaluation think")
    #     m = self.rc.memory.get(k=1)[0]
    #     if m is None:
    #         return False
    #     if isinstance(m.instruct_content, Report) or isinstance(m.instruct_content, SuggestionsReport):
    #         return super()._think()
    #     return False

    async def _act(self) -> Message:
        logger.info(f"{self._setting}: to do {self.rc.todo}({self.rc.todo.name})")
        todo = self.rc.todo
        msg = self.rc.memory.get(k=1)[0]
        logger.debug("actlog-message:" + str(self.rc.memory.get()))
        if isinstance(msg.instruct_content, Report):
            instruct_content = msg.instruct_content
            content = instruct_content.content
            topic = instruct_content.topic
        elif isinstance(msg.instruct_content, SuggestionsReport):
            pass
        else:
            raise Exception("错误的顺序调用")

        # research_system_text = self.research_system_text(topic, todo)
        if isinstance(todo, SimpleEvaluation):
            eva_res = await todo.run(topic, content)
            ret = Message(
                content=topic, instruct_content=SuggestionsReport(suggestions=eva_res, report=content,  topic=topic), role=self.profile, cause_by=todo
            )
        elif isinstance(todo, ReviseResearchByEva):  # ReviseResearchByEva
            if isinstance(msg.instruct_content, SuggestionsReport):
                instruct_content = msg.instruct_content
                topic = instruct_content.topic
            else:
                logger.warning("暂时不需要做该动作")
                # raise Exception("暂时不需要做该动作")
                return None
            suggestions = instruct_content.suggestions
            research = instruct_content.report
            content = await todo.run(topic, suggestions, research, get_research_system_text(topic, "zh-cn"))
            ret = Message(
                content="",
                instruct_content=Report(topic=topic, content=content),
                role=self.profile,
                cause_by=self.rc.todo,
            )
            Researcher.write_report(topic, content, 1, True)
        else:
            raise Exception("未知动作")
        self.rc.memory.add(ret)
        logger.debug(f"{self._setting}: done {self.rc.todo}({self.rc.todo.name})" + "-actlog-result:" + str(ret))
        return ret

    async def react(self) -> Message:
        msg = await super().react()
        # report = msg.instruct_content
        # self.write_report(report.topic, report.content)
        return msg



if __name__ == "__main__":
    import fire
    async def main(topic: str = "1+1=3", language: str = "zh-cn", enable_concurrency: bool = True):
        role = EvaluationAgent(language=language, enable_concurrency=enable_concurrency)
        await role.run(topic)

    fire.Fire(main)