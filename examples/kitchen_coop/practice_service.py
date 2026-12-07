"""Kitchen bindings for hosted practice and the self-play optimizer."""
import dataclasses

from adapters.benchmarks.games.kitchen.benchmark import Benchmark
from adapters.benchmarks.games.kitchen.rules import ROLES, SHIFT_TICKS
from adapters.targets.games.kitchen import KitchenGame, SelfPlayGame
from adapters.targets.games.practice import GamePracticeService
from library.common.operators.optimize.artifact import ArtifactAgent

HELDOUT = (*Benchmark.validation_seeds, *Benchmark.test_seeds)


class PracticeService(GamePracticeService):
    roles = ROLES
    game_type = KitchenGame
    max_ticks = SHIFT_TICKS
    match_timeout = 600
    heldout_seeds = HELDOUT

    def instructions(self):
        training_seed = Benchmark.training_seed(self.ctx.config.get('group_round', 0))
        while training_seed in self.heldout_seeds:
            training_seed += 1000000
        return (
            "Group practice: the other three seats keep "
            "their frozen parent policies and only your own "
            "agents/<role>/policy.js is swapped in, so measure "
            "your parent and candidate under identical settings. "
            f"This round's suggested training seed is {training_seed}; use it "
            f"for exploration and compare parent/candidate on the same seed. "
            "Seed 17 is the fixed public self-validation seed, not an unbiased held-out result. "
            "Use seed 17, seat 0 and max_ticks 6300 for "
            "the delivery comparison; keep optimizing until "
            f"self-tested improvement. At most {self.maximum} requests. "
            f"Do not use Validation/Test seeds {self.heldout_seeds}. "
            "The response contains only your own observations, actions and the team standing."
        )


class SelfPlayPracticeService(PracticeService):
    policy_path = "agents/team/policy.js"
    game_type = SelfPlayGame

    def __init__(self, workspace, state, candidate, ctx, config, **limits):
        ctx = dataclasses.replace(ctx, config=dict(ctx.config, agent_id=ROLES[0]))
        # The isolated launcher owns this UID even though ArtifactAgent does not chown.
        limits["uid"] = int(config.get("worker_uid", "21000"))
        super().__init__(workspace, state, candidate, ctx, config, **limits)

    def instructions(self):
        return (
            "Self-play practice: every seat runs your submitted agents/team/policy.js, "
            "with independent JS memory and its own seat "
            "observation. There are no frozen baseline teammates. "
            "Use seed 17, seat 0 and max_ticks 6300 for the delivery comparison. "
            "Compare parent and candidate under identical settings; "
            "continue optimizing until self-tested improvement. "
            f"At most {self.maximum} requests. Forbidden held-out seeds: {self.heldout_seeds}. "
            "The response includes team score and the requested seat's actual observations/actions."
        )



class SelfPlayArtifactAgent(ArtifactAgent):
    # Practice receipts are private training evidence, not candidate changes.
    benchmark_tools_for_filter = False
