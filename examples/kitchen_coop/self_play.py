"""Generate the initial shared-policy workspace for the Kitchen case."""
import json
import shutil
from pathlib import Path

from adapters.benchmarks.games.kitchen.rules import ROLES

POLICY = 'agents/team/policy.js'


def materialize_task(destination):
    """Generate case resources; the Recipe captures the shared engine separately."""
    destination = Path(destination)
    original = Path(__file__).with_name('task')
    shutil.copytree(original/'context', destination/'context',
                    ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    policy = destination/POLICY
    policy.parent.mkdir(parents=True)
    shutil.copyfile(original/'agents/player_1/policy.js', policy)
    (policy.parent/'metadata.json').write_text(json.dumps(dict(display_name='初始共享策略')),encoding='utf-8')
    objective = Path(__file__).with_name('SELF_PLAY_OBJECTIVE.md').read_text(encoding='utf-8')
    (destination/'context/OBJECTIVE.md').write_text(objective,encoding='utf-8')
    (destination / "context/KNOWLEDGE.md").write_text(
        "One optimizer edits agents/team/policy.js. Every formal and practice match loads this "
        "same source into four independent chef instances, each with its own seat, observation "
        "and JS memory. There are no baseline teammates. Read context/ACTION_GUIDE.md first "
        "for actions, preconditions and success checks; then OBJECTIVE.md, PUBLIC_RULES.md "
        "and LOCAL_RULES.md. Generic default orchestration and strict hillclimb compare mean "
        "team.score on three held-out seeds; any chef fault makes that match score zero. "
        "Self-test against your parent with four copies of each respective policy before delivery. "
        "Only agents/team/** is editable. Do not tune on seeds 101, 211, 307 or 1009.\n",
        encoding="utf-8",
    )
    (destination/'context/task.json').write_text(json.dumps(dict(mode='joint',objective=objective)),encoding='utf-8')
    path = destination/'context/game.json'
    descriptor = json.loads(path.read_text())
    descriptor['implementation'] = 'adapters.targets.games.kitchen:SelfPlayGame'
    descriptor['players'] = [dict(id=role,policy=POLICY) for role in ROLES]
    path.write_text(json.dumps(descriptor,ensure_ascii=False,indent=2),encoding='utf-8')
