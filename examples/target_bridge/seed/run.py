# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""A tiny candidate program: run with public_input={"numbers": [6, 7]}."""

import json
import math
import sys

request = json.load(sys.stdin)
print("multiplying inputs", file=sys.stderr)
print(math.prod(request["public_input"]["numbers"]))
