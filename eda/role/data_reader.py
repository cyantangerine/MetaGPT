from __future__ import annotations
from pydantic import BaseModel

from metagpt.actions.add_requirement import UserRequirement
from metagpt.actions import Action
from metagpt.actions.research import get_research_system_text
from metagpt.logs import logger
from metagpt.roles.researcher import SuggestionsReport, Report, ConductResearch, Researcher
from metagpt.roles.role import Role, RoleReactMode
from metagpt.schema import Message
from eda.action.evaluation import SimpleEvaluation
from eda.action.revise_research import ReviseResearchByEva

import json
from typing import Literal

from pydantic import Field, model_validator

from metagpt.actions.di.ask_review import ReviewConst
from metagpt.actions.di.execute_nb_code import ExecuteNbCode
from metagpt.actions.di.write_analysis_code import CheckData, WriteAnalysisCode
from metagpt.logs import logger
from metagpt.prompts.di.write_analysis_code import DATA_INFO
from metagpt.roles import Role
from metagpt.schema import Message, Task, TaskResult
from metagpt.strategy.task_type import TaskType
from metagpt.tools.tool_recommend import BM25ToolRecommender, ToolRecommender
from metagpt.utils.common import CodeParser




class ReaderResult(BaseModel):
    topic: str = ""
    data_description: str = ""


class DataReadAction(Action):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    async def run(self, topic: str):
        logger.info("[DataReadAction] topic={}".format(topic))

        # prompt = PROMPT_TEMPLATE.format(topic=topic, instruction=instruction)
        # rsp = await self._aask(prompt)
        logger.info("[DataReadAction] done")
        return f"读数据成功：{topic}"


class DataReader(Role):
    name: str = "A"
    profile: str = "DataAnalyzer"
    goal: str = "Read the data and give some description"
    constraints: str = "Ensure accuracy and relevance of information"
    language: str = "zh-cn"
    auto_run: bool = True
    use_plan: bool = True
    use_reflection: bool = False
    execute_code: ExecuteNbCode = Field(default_factory=ExecuteNbCode, exclude=True)
    tools: list[str] = []  # Use special symbol ["<all>"] to indicate use of all registered tools
    tool_recommender: ToolRecommender = None
    react_mode: str = RoleReactMode.PLAN_AND_ACT.value
    max_react_loop: int = 10  # used for react mode

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    async def react(self) -> Message:
        msg = await super().react()
        logger.debug(f"{self.profile} React, msg:" + msg.dump())



        # todo 暂未完成 需要对分析出的数据进行总结才能给到下个模块
        # logger.info(f"{self._setting}: to do ReadDataAction")
        # todo = DataReadAction()
        memtotal = ",".join((str(i.dump())) for i in self.rc.memory.get())
        logger.debug("actlog-message: [" + memtotal + "]")
        #
        # msg.content
        # if isinstance(todo, DataReadAction):
        #     if msg.check_cause_by(UserRequirement):
        #         topic = msg.content
        #     else:
        #         raise Exception("错误的watch")
        #     reader_res = await todo.run(topic)
        #     ret = Message(
        #         content=topic, instruct_content=ReaderResult(content=reader_res, topic=topic), role=self.profile,
        #         send_to="B", cause_by=todo
        #     )
        # else:
        #     raise Exception("未知动作")
        # self.rc.memory.add(ret)
        # logger.debug(f"{self._setting}: done {self.rc.todo}({self.rc.todo.name})" + "-actlog-result:" + ret.dump())
        # return ret

        # TODO 临时使用
        topic = self.rc.memory.get()[0].content
        logger.info(topic)
        oldc = msg.content
        msg.send_to = "B"
        msg.cause_by = DataReadAction
        msg.content = topic
        msg.instruct_content = ReaderResult(topic=topic, data_description=oldc)
        return msg

    @model_validator(mode="after")
    def set_plan_and_tool(self):
        logger.info("Setting plan and tool")
        self.use_plan = (
                self.react_mode == "plan_and_act"
        )  # create a flag for convenience, overwrite any passed-in value
        if self.tools and not self.tool_recommender:
            self.tool_recommender = BM25ToolRecommender(tools=self.tools)
        self.set_actions([WriteAnalysisCode])
        self._set_state(0)
        self._watch([UserRequirement])
        # self.set_actions([DataReadAction])
        self._set_react_mode(self.react_mode, self.max_react_loop, self.auto_run)
        logger.info("[DataReadAction] set react mode")
        return self

    @property
    def working_memory(self):
        return self.rc.working_memory

    # async def _act(self) -> Message:
    #     """Useful in 'react' mode. Return a Message conforming to Role._act interface."""
    #     code, _, _ = await self._write_and_exec_code()
    #     return Message(content=code, role="assistant", cause_by=WriteAnalysisCode)
    #
    async def _plan_and_act(self) -> Message:
        try:
            rsp = await super()._plan_and_act()
            await self.execute_code.terminate()
            return rsp
        except Exception as e:
            await self.execute_code.terminate()
            raise e

    async def _act_on_task(self, current_task: Task) -> TaskResult:
        """Useful in 'plan_and_act' mode. Wrap the output in a TaskResult for review and confirmation."""
        logger.info(f"acting on task {current_task.json()}")

        code, result, is_success = await self._write_and_exec_code()
        # code, result, is_success = "1+1", "2", True
        task_result = TaskResult(code=code, result=result, is_success=is_success, send_to="B", cause_by=DataReadAction)
        return task_result

    async def _write_and_exec_code(self, max_retry: int = 3):
        counter = 0
        success = False

        # plan info
        plan_status = self.planner.get_plan_status() if self.use_plan else ""

        # tool info
        if self.tool_recommender:
            context = (
                self.working_memory.get()[-1].content if self.working_memory.get() else ""
            )  # thoughts from _think stage in 'react' mode
            plan = self.planner.plan if self.use_plan else None
            tool_info = await self.tool_recommender.get_recommended_tool_info(context=context, plan=plan)
        else:
            tool_info = ""

        # data info
        await self._check_data()

        while not success and counter < max_retry:
            ### write code ###
            code, cause_by = await self._write_code(counter, plan_status, tool_info)

            self.working_memory.add(Message(content=code, role="assistant", cause_by=cause_by))

            ### execute code ###
            result, success = await self.execute_code.run(code)
            print(result)

            self.working_memory.add(Message(content=result, role="user", cause_by=ExecuteNbCode))

            ### process execution result ###
            counter += 1

            if not success and counter >= max_retry:
                logger.info("coding failed!")
                review, _ = await self.planner.ask_review(auto_run=False, trigger=ReviewConst.CODE_REVIEW_TRIGGER)
                if ReviewConst.CHANGE_WORDS[0] in review:
                    counter = 0  # redo the task again with help of human suggestions

        return code, result, success

    async def _write_code(
            self,
            counter: int,
            plan_status: str = "",
            tool_info: str = "",
    ):
        todo = self.rc.todo  # todo is WriteAnalysisCode
        logger.info(f"ready to {todo.name}")
        use_reflection = counter > 0 and self.use_reflection  # only use reflection after the first trial

        user_requirement = self.get_memories()[0].content

        code = await todo.run(
            user_requirement=user_requirement,
            plan_status=plan_status,
            tool_info=tool_info,
            working_memory=self.working_memory.get(),
            use_reflection=use_reflection,
        )

        return code, todo

    async def _check_data(self):
        if (
                not self.use_plan
                or not self.planner.plan.get_finished_tasks()
                or self.planner.plan.current_task.task_type
                not in [
            TaskType.DATA_PREPROCESS.type_name,
            TaskType.FEATURE_ENGINEERING.type_name,
            TaskType.MODEL_TRAIN.type_name,
        ]
        ):
            return
        logger.info("Check updated data")
        code = await CheckData().run(self.planner.plan)
        if not code.strip():
            return
        result, success = await self.execute_code.run(code)
        if success:
            print(result)
            data_info = DATA_INFO.format(info=result)
            self.working_memory.add(Message(content=data_info, role="user", cause_by=CheckData))


if __name__ == "__main__":
    import fire

    # async def main(topic: str = "1+1=3", language: str = "zh-cn", enable_concurrency: bool = True):
    #     role = EvaluationAgent(language=language, enable_concurrency=enable_concurrency)
    #     await role.run(topic)
    #
    #
    # fire.Fire(main)
