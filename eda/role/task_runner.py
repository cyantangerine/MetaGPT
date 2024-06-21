from __future__ import annotations

from typing import Literal

from pydantic import BaseModel
from pydantic import Field, model_validator

from metagpt.actions import Action
from metagpt.actions.di.ask_review import ReviewConst
from metagpt.actions.di.execute_nb_code import ExecuteNbCode
from metagpt.actions.di.write_analysis_code import CheckData, WriteAnalysisCode
from metagpt.logs import logger
from metagpt.prompts.di.write_analysis_code import DATA_INFO
from metagpt.roles import Role
from metagpt.schema import Message
from metagpt.schema import Task, TaskResult
from metagpt.strategy.task_type import TaskType
from metagpt.tools.tool_recommend import BM25ToolRecommender, ToolRecommender
from .task_builder import TaskBuildAction, TaskBuilderResult


class RunnerResult(BaseModel):
    topic: str = ""
    content: str = ""


class TaskRunAction(Action):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    async def run(self, topic: str):
        # prompt = PROMPT_TEMPLATE.format(topic=topic, instruction=instruction)
        # rsp = await self._aask(prompt)
        logger.info("[TaskRunAction] done")
        return f"TaskRunAction：{topic}"


class TaskRunner(Role):
    name: str = "D"
    profile: str = "TaskRunner"
    goal: str = "Read the data and give some description"
    constraints: str = "Ensure accuracy and relevance of information"
    language: str = "zh-cn"

    auto_run: bool = True
    use_plan: bool = True
    use_reflection: bool = False
    execute_code: ExecuteNbCode = Field(default_factory=ExecuteNbCode, exclude=True)
    tools: list[str] = []  # Use special symbol ["<all>"] to indicate use of all registered tools
    tool_recommender: ToolRecommender = None
    react_mode: Literal["plan_and_act", "react"] = "plan_and_act"
    max_react_loop: int = 10  # used for react mode

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    async def _think(self) -> int:
        logger.info(f"Starting {self.profile} think")
        return await super()._think()

    async def _act(self) -> Message: # not in used
        logger.info(f"{self._setting}: to do {self.rc.todo}({self.rc.todo.name})")
        todo = self.rc.todo
        msg = self.rc.memory.get(k=1)[0]
        logger.debug("actlog-message:" + str(self.rc.memory.get()))

        if isinstance(todo, TaskRunAction):
            if msg.check_cause_by(TaskBuildAction) and isinstance(msg.instruct_content, TaskBuilderResult):
                ic = msg.instruct_content
                topic = ic.topic
                tasks = ic.tasks
                steps = ic.steps # 暂未使用
            else:
                raise Exception("错误的watch")

            for i,task in enumerate(tasks):
                task
            reader_res = await todo.run(topic)
            ret = Message(
                content=topic, instruct_content=RunnerResult(content=reader_res, topic=topic), role=self.profile,
                send_to="E", cause_by=todo
            )
        else:
            raise Exception("未知动作")
        self.rc.memory.add(ret)
        logger.debug(f"{self._setting}: done {self.rc.todo}({self.rc.todo.name})" + "-actlog-result:" + ret.dump())
        return ret

    async def react(self) -> Message:
        msg = await super().react()
        logger.debug(f"{self.profile} React, msg:" + msg.dump())
        # report = msg.instruct_content
        # self.write_report(report.topic, report.content)
        return msg

    @model_validator(mode="after")
    def set_plan_and_tool(self):
        logger.info("Setting plan and tool")
        self._watch([TaskBuildAction])
        #self.set_actions([TaskRunAction])
        #self._set_react_mode(RoleReactMode.BY_ORDER.value, len(self.actions))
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