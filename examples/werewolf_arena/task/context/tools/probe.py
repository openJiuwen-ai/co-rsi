# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Optional local feedback; never calls platform formal evaluation or Gate."""
import asyncio
import json
import os
from pathlib import Path
import secrets
import tempfile
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from match import match


if __name__ == '__main__':
    runtime = json.loads(Path('context/runtime.json').read_text(encoding='utf-8'))
    order = [lane['id'] for lane in runtime['lanes']]
    with tempfile.TemporaryDirectory(prefix='werewolf-local-probe-') as output:
        value = asyncio.run(match(dict(group=dict(order=order, seed=secrets.randbits(32)), cohort=0,
            mode='native', decision_seconds=runtime['decision_seconds'], game_seconds=runtime['game_seconds'],
            output=output)))
        value.update(kind='local_training_only', agent=os.environ['CORSI_ACTIVE_AGENT'])
        replay = json.loads(Path(value['replay']).read_text(encoding='utf-8'))
        value['training_record'] = {key: replay[key] for key in ('seed', 'roles', 'lineup', 'winner', 'reason')}
        value['training_record']['events'] = [{key: item for key, item in event.items() if key != 'evidence'}
                                            for event in replay['events']]
        value.pop('replay', None)  # Never hand a native session tree to the optimizer.
    print(json.dumps(value), flush=True)
