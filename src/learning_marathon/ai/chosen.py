"""The channel the learner picked in Global settings, which they can change while the app runs.

Every screen holds this one object; picking another channel swaps what it sends work to.
"""

from pydantic import BaseModel

from learning_marathon.ai.channel import AiRequest, Channel, FileKind
from learning_marathon.ai.progress import ProgressCallback, ignore_progress


class ChosenChannel:
    def __init__(self, channel: Channel) -> None:
        self.current = channel

    def use(self, channel: Channel) -> None:
        """Send work to `channel` from now on. Only called while no AI work runs."""
        self.current = channel

    @property
    def reads(self) -> frozenset[FileKind]:
        return self.current.reads

    def run[ReplyT: BaseModel](
        self,
        request: AiRequest[ReplyT],
        on_progress: ProgressCallback = ignore_progress,
    ) -> ReplyT:
        return self.current.run(request, on_progress)

    def cancel(self) -> None:
        self.current.cancel()
