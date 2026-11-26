# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Turn a validated field mapping into a pinned, local benchmark."""

import csv
import io
import json
from pathlib import Path
from string import Template
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

_FORMATS = {".json", ".jsonl", ".ndjson", ".csv", ".tsv"}
_PUBLIC_FILE_HOSTS = {"raw.githubusercontent.com", "huggingface.co"}
_LIMIT = 20_000_000
_SCORE = {
    "exact": ("Accuracy", "文本答案完全匹配"),
    "json": ("Accuracy", "结构化 JSON 完全匹配"),
    "function_call": ("ToolCallAcc", "单函数名称和参数匹配"),
}


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _remote(url):
    value = urlsplit(url)
    return (
        value.scheme == "https"
        and value.netloc in _PUBLIC_FILE_HOSTS
        and not (value.query or value.fragment)
        and Path(value.path).suffix.lower() in _FORMATS
    )


def _supports_source(source, local):
    return local.is_file() and local.suffix.lower() in _FORMATS if local else _remote(source)


def supports(staged, source, local):
    return (
        _supports_source(source, local)
        and (staged / "src/corsi/agents/miniagent/miniagent-runtime.yaml").is_file()
    )


def read_sample(source, local):
    """Read bounded JSON, JSON lines, CSV or TSV for structured mapping.

    Accept a checked local file or a direct HTTPS file from a supported host.
    ValueError indicates unsupported or invalid input and OSError indicates a
    read failure. Either lets the caller fall back to custom adaptation.
    """
    if not _supports_source(source, local):
        raise ValueError("快速接入需要受支持的本地文件或公开原始数据链接")
    try:
        return _read(source, local)
    except csv.Error as exc:
        raise ValueError("无法解析表格数据") from exc


def _read(source, local):
    if local:
        suffix = local.suffix.lower()
        with local.open("rb") as stream:
            payload = stream.read(_LIMIT + 1)
    else:
        if not _remote(source):
            raise ValueError("快速接入需要公开的原始数据文件链接")
        suffix = Path(urlsplit(source).path).suffix.lower()
        with build_opener(_NoRedirect()).open(
            Request(source, headers={"User-Agent": "RSI-Lab"}), timeout=20
        ) as response:
            payload = response.read(_LIMIT + 1)
    if len(payload) > _LIMIT:
        raise ValueError("数据文件超过快速接入的大小限制")
    text = payload.decode("utf-8-sig")
    if suffix in (".csv", ".tsv"):
        return list(csv.DictReader(io.StringIO(text), delimiter="\t" if suffix == ".tsv" else ","))
    if suffix != ".json":
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    try:
        return json.loads(text)
    except json.JSONDecodeError as error:
        if error.msg != "Extra data":
            raise
        return [json.loads(line) for line in text.splitlines() if line.strip()]


def _shape(value, depth=0):
    if depth == 7:
        return type(value).__name__
    if isinstance(value, dict):
        return {key: _shape(item, depth + 1) for key, item in list(value.items())[:24]}
    if isinstance(value, list):
        return [_shape(item, depth + 1) for item in value[:1]]
    return type(value).__name__


_MAPPING_REQUEST = Template("""把自然语言需求转成数据映射。插件将按映射生成 Harness 实验配置并校验。

## 映射要求

根据下方实际数据结构选取记录。rows 为记录数组路径，根数组用 []。路径中字符串取对象键，整数取数组下标，null 取恰好一个元素的数组的唯一元素，其他记录自动跳过。

公开字段和私有答案分开。prompt 是标签到路径的对象，answer 是单个路径数组。评分 exact 匹配去除首尾空白后的文本，json 匹配 JSON 结构，function_call 匹配 {工具名:{参数名:[允许值]}} 与输出 {name,arguments}。

- expand 可并行展开一条记录，如 "expand":{"instruction":["row","instructions"],"gold":["row","answers"]}。展开后可用 ["item","instruction"] 和 ["item","gold",null,"operation"]，row 仍指父记录。
- join 可按键关联同目录或子目录中的独立答案文件。例如 "join":{"file":"answers/source.json","rows":[],"left":["row","id"],"right":["id"]}。答案从 reference 取。
- 用户未要求划分大小时使用 4/4/4，种子 42。

## 交付

只写工作区根目录的 import-plan.json，写完立即结束。不要运行命令、读取项目代码或写适配器。需要自定义评分、状态环境或其他优化目标时写 {"custom":true}。

以下示例说明结构，字段名须使用实际数据中的键。

```json
{"train":4,"validation":4,"test":4,"seed":42,"score":"exact","rows":[],"prompt":{"任务":["row","instruction"]},"answer":["row","answer"]}
```

## 输入数据

来源：$source
数据结构（数组仅展示首个元素）：$shape
用户需求：$notes
""")


def request(job_root, notes, source, data):
    prompt = _MAPPING_REQUEST.substitute(
        source=json.dumps(source, ensure_ascii=False),
        shape=json.dumps(_shape(data), ensure_ascii=False),
        notes=json.dumps(notes, ensure_ascii=False),
    )
    (job_root / "request.txt").write_text(prompt, encoding="utf-8")


def _path(path):
    return (
        isinstance(path, list)
        and len(path) <= 12
        and all(
            part is None
            or isinstance(part, str)
            and bool(part)
            or type(part) is int
            and 0 <= part < 10000
            for part in path
        )
    )


def _select(value, path):
    for part in path:
        if part is None:
            if not isinstance(value, list) or len(value) != 1:
                raise LookupError("需要唯一的数组元素")
            value = value[0]
        elif (
            type(part) is int
            and isinstance(value, list)
            or isinstance(part, str)
            and isinstance(value, dict)
        ):
            value = value[part]
        else:
            raise LookupError("数据字段的类型与映射不一致")
    return value


def _overlap(left, right):
    # A compatible prefix covers the longer path and could expose a private answer.
    for a, b in zip(left, right, strict=False):
        if a != b and not (a is None and type(b) is int or b is None and type(a) is int):
            return False
    return True


def _plan(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 64_000:
        raise ValueError("WorkSwarm 没有返回有效的通用接入配置")
    plan = json.loads(path.read_text(encoding="utf-8"))
    if plan == {"custom": True}:
        return None
    required = {"train", "validation", "test", "seed", "score", "rows", "prompt", "answer"}
    if (
        not isinstance(plan, dict)
        or set(plan) - required - {"join", "expand"}
        or required - set(plan)
        or not all(
            type(plan[k]) is int and 1 <= plan[k] <= 400 for k in ("train", "validation", "test")
        )
        or type(plan["seed"]) is not int
        or not 0 <= plan["seed"] <= 2**32 - 1
        or not isinstance(plan["score"], str)
        or plan["score"] not in _SCORE
        or not _path(plan["rows"])
        or not _path(plan["answer"])
    ):
        raise ValueError("通用接入配置的评分、字段路径、划分或种子无效")
    prompt, expand, join = plan["prompt"], plan.get("expand", {}), plan.get("join")
    if not isinstance(prompt, dict) or not prompt or not isinstance(expand, dict):
        raise ValueError("需要有效的公开字段映射")
    if not all(
        _path(path) and path for path in (*prompt.values(), *expand.values(), plan["answer"])
    ):
        raise ValueError("公开字段与私有答案必须指向具体字段")
    if any(path[0] != "row" for path in expand.values()):
        raise ValueError("展开字段必须指向原始记录")
    if join is not None and (
        not isinstance(join, dict)
        or set(join) != {"file", "rows", "left", "right"}
        or not all(_path(join[k]) for k in ("rows", "left", "right"))
    ):
        raise ValueError("答案文件的关联映射无效")

    def source_path(path):
        if path[0] == "item" and len(path) > 1 and isinstance(path[1], str) and path[1] in expand:
            return [*expand[path[1]], None, *path[2:]]
        if path[0] in ("row", "reference"):
            return path
        raise ValueError("映射必须从 row、reference 或展开的 item 取字段")

    answer = source_path(plan["answer"])
    for public in prompt.values():
        path = source_path(public)
        if path[0] == "reference" or _overlap(path, answer):
            raise ValueError("公开提示包含私有答案")
    return plan


def _companion(source, local, name):
    if (
        not isinstance(name, str)
        or not name
        or any(part in ("", ".", "..") for part in name.split("/"))
        or any(c in name for c in "\\:?#%")
        or Path(name).suffix.lower() not in _FORMATS
    ):
        raise ValueError("答案文件必须是同目录或子目录下的受支持相对路径")
    if local:
        path = local.parent / name
        if not path.resolve().is_relative_to(local.parent.resolve()):
            raise ValueError("答案文件不在数据目录内")
        return _read(source, path)
    return _read(urljoin(source, name), None)


def _collection(value, path):
    rows = _select(value, path)
    if not isinstance(rows, list):
        raise ValueError("记录路径应指向数组")
    return rows


def _samples(data, source, local, plan):
    join = plan.get("join")
    references = {}
    if join:
        companion = _companion(source, local, join["file"])
        for row in _collection(companion, join["rows"]):
            key = _select(row, join["right"])
            if not isinstance(key, (str, int)) or key in references:
                raise ValueError("独立答案文件的关联键无效或重复")
            references[key] = row

    expand = plan.get("expand", {})
    for index, row in enumerate(_collection(data, plan["rows"])):
        entry = {"row": row}
        try:
            if join:
                entry["reference"] = references[_select(entry, join["left"])]
            series = [_collection(entry, path) for path in expand.values()]
        except LookupError:
            continue
        if not series:
            yield str(index), entry
            continue
        if len({len(items) for items in series}) != 1:
            raise ValueError("同一条记录的各展开数组长度不一致")
        for subindex, values in enumerate(zip(*series, strict=True)):
            yield f"{index}:{subindex}", {**entry, "item": dict(zip(expand, values, strict=True))}


def _render(data, source, local, plan):
    inputs, answers, seen = {}, {}, set()
    suffix = {
        "exact": "Respond with only the requested answer.",
        "json": "Respond with only valid JSON.",
        "function_call": 'Return one JSON object with the keys "name" and "arguments".',
    }[plan["score"]]
    for task, entry in _samples(data, source, local, plan):
        try:
            answer = _select(entry, plan["answer"])
            fields = {label: _select(entry, path) for label, path in plan["prompt"].items()}
        except LookupError:
            continue
        if plan["score"] == "exact":
            if not isinstance(answer, str) or not answer.strip():
                continue
            answer = answer.strip()
        elif plan["score"] == "function_call":
            if (
                not isinstance(answer, dict)
                or len(answer) != 1
                or not all(
                    isinstance(args, dict) and all(isinstance(v, list) for v in args.values())
                    for args in answer.values()
                )
            ):
                continue
        prompt = (
            "\n\n".join(
                f"{label}: "
                + (
                    value
                    if isinstance(value, str)
                    else json.dumps(value, ensure_ascii=False, sort_keys=True)
                )
                for label, value in fields.items()
            )
            + "\n\n"
            + suffix
        )
        if prompt not in seen:
            seen.add(prompt)
            inputs[task], answers[task] = prompt, answer
    return inputs, answers


def _insert(path, marker, text):
    content = path.read_text(encoding="utf-8")
    if content.count(marker) != 1:
        raise ValueError(f"无法识别当前平台的导入模板：{path.name}")
    path.write_text(content.replace(marker, text + marker, 1), encoding="utf-8")


def _install_local_data_plan(staged, registry, legacy):
    if not legacy:
        hook = '        local_data_plan = getattr(import_module(self.data), "data_plan", None)\n'
        registry_source = registry.read_text(encoding="utf-8")
        if "        return self.definition()\n" in registry_source or hook in registry_source:
            return
        if hook not in registry_source:
            _insert(
                registry,
                "        from corsi.adapters._support import load_json_strict\n",
                hook
                + "        if local_data_plan is not None:\n            return local_data_plan()\n",
            )
        return

    experiment = staged / "src/corsi/run/experiment.py"
    body = experiment.read_text(encoding="utf-8")
    hook = '    local_data_plan = getattr(import_module(data.data), "data_plan", None)\n'
    if hook in body:
        return
    anchor = '    name = benchmark["name"]\n'
    start = body.index(anchor) + len(anchor)
    end = body.index("    generated =", start)
    fallback = "".join("    " + line for line in body[start:end].splitlines(keepends=True))
    experiment.write_text(
        body[:start]
        + "    from importlib import import_module\n"
        + hook
        + "    if local_data_plan is not None:\n        definition = local_data_plan()\n    else:\n"
        + fallback
        + body[end:],
        encoding="utf-8",
    )


def mapped(job_root, source, local, dataset):
    plan = _plan(job_root / "workspace" / "import-plan.json")
    if plan is None:
        return None
    inputs, answers = _render(dataset, source, local, plan)
    if sum(plan[key] for key in ("train", "validation", "test")) > len(inputs):
        raise ValueError(f"映射后可用的独立题目不足，最多可使用 {len(inputs)} 条")
    return plan, inputs, answers


def build(core, root, staged, dataset, slug, source, local, mapping):
    plan, inputs, answers = mapping
    registry = staged / "src/corsi/adapters/benchmarks/registry.py"
    legacy = "def data_plan(self, config" not in registry.read_text(encoding="utf-8")
    splits = ("train", "gate", "sealed") if legacy else ("train", "val", "test")
    counts = dict(zip(splits, (plan["train"], plan["validation"], plan["test"]), strict=True))
    data = staged / dataset / "data"
    data.mkdir(parents=True)
    for name, value in (
        ("inputs", inputs),
        ("answers", answers),
        ("source", local.name if local else source),
    ):
        (data / f"{name}.json").write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
    (data.parent / "mapping.yaml").write_text(
        json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    package = registry.parent / slug
    package.mkdir()
    (package / "__init__.py").write_text("", encoding="utf-8")
    templates = Path(__file__).with_name("rsi_lab_dataset_templates")
    for name, destination in (
        ("structured_data.py.txt", package / "data.py"),
        ("structured_benchmark.py.txt", package / "benchmark.py"),
    ):
        content = (templates / name).read_text(encoding="utf-8")
        if not (registry.parent / "reference_answer.py").is_file():
            content = (
                content.replace("corsi.substrate.json_io", "corsi.adapters._support")
                .replace(
                    "corsi.adapters.benchmarks.reference_answer",
                    "corsi.adapters.benchmarks.harness_smoke",
                )
                .replace("ReferenceAnswerBenchmark", "HarnessSmoke")
            )
        destination.write_text(
            content.replace("@SLUG@", slug)
            .replace("@SPLITS@", repr(splits))
            .replace("@SCORE@", repr(plan["score"]))
            .replace("@DATA@", repr(dataset.as_posix())),
            encoding="utf-8",
        )
    marker = '    "aime": Benchmark('
    profile_argument = f', "{slug}/baseline.yaml"' if legacy else ""
    _insert(
        registry,
        marker,
        f'    "{slug}": Benchmark("corsi.adapters.benchmarks.{slug}.data", '
        f'"corsi.adapters.benchmarks.{slug}.benchmark", {{None: "StructuredCall"}}{profile_argument}),\n',
    )
    report_marker = (
        "    if name == 'aime'" if legacy else "    if scoring is None and (registered.module"
    )
    label, description = _SCORE[plan["score"]]
    reading = staged / "src/corsi/views/reading.py"
    if not reading.is_file():
        reading = staged / "src/corsi/reports/reading.py"
    _insert(
        reading,
        report_marker,
        f"    if name == {slug!r} and scoring is None:\n"
        f"        return key, {label!r}, {description!r}\n",
    )
    _install_local_data_plan(staged, registry, legacy)
    experiment = staged / dataset / "baseline.yaml"
    config = f"benchmark:\n  name: {slug}\n  seed: {plan['seed']}\n  counts: {json.dumps(counts)}\n"
    name = f"name: {slug.replace('_', '-')}-baseline\n"
    if legacy:
        experiment.write_text(
            "extends: builtin:_base/miniagent.yaml\n"
            + name
            + config
            + "agent:\n  backend: miniagent\nloop:\n  max_attempts: 0\n"
            "system_prompt: Follow the requested answer format.\n",
            encoding="utf-8",
        )
    else:
        runtime = staged / "src/corsi/agents/miniagent/miniagent-runtime.yaml"
        baseline = core._framework_json(
            root,
            _FLAT_BASELINE,
            runtime,
            payload={
                "name": slug.replace("_", "-") + "-baseline",
                "benchmark": {"name": slug, "seed": plan["seed"], "counts": counts},
            },
        )
        experiment.write_text(
            json.dumps(baseline, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )


_FLAT_BASELINE = """
import json
import sys
from pathlib import Path
from string import Template
from corsi.run.experiment_composition import read_document, _paths, _limits

runtime = Path(sys.argv[1]).resolve()
config = _paths(read_document(runtime)[1]["config"], runtime, [])
config.update(json.load(sys.stdin), schema_version=3, mode="baseline")
config["orchestrator"] = dict(use="evaluation", config={}, operators={})
config["training"] = None
config["loop"]["max_attempts"] = 0
_limits(config)
print(json.dumps(config))
"""
