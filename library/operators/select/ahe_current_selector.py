# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
from corsi.contracts.models import Selection
from library.operators.select.greedy_best import GreedyBest


class AHECurrentSelector(GreedyBest):
    def select(self, versions, history, ctx):
        return Selection(versions[-1].snapshot_id)
