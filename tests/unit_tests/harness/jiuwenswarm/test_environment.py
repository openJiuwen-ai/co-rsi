# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Portable, model-free public CLI and packaged scenario behavior."""

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from corsi.cli import main
from corsi.harness.jiuwenswarm.environment import (
    PYPI_PACKAGE,
    PYPI_SPEC,
    PYPI_VERSION,
    REQUIRED_EXECUTABLES,
    _fetch_source,
    _inputs,
    _source_cache_checkout,
    _source_inputs,
    check_environment,
    load_environment,
    setup_environment,
)


class SourceFetchTests(unittest.TestCase):
    def test_source_cache_prefers_component_checkouts_for_shared_upstream(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            mirror = root / "agent-protocol"
            mirror.mkdir()
            for role, path in (("a4p", "agent-protocol-a4p"), ("intelli-router", "agent-protocol-router")):
                reference = dict(path=f"RSI/code/{path}", url="https://example.test/agent-protocol.git")
                component = root / path
                component.mkdir()
                with self.subTest(role=role):
                    self.assertEqual(_source_cache_checkout(root, role, reference), component)
                    component.rmdir()
                    self.assertEqual(_source_cache_checkout(root, role, reference), mirror)

    def test_timeout_removes_its_shallow_lock_before_retry(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary)
            lock = source / ".git/shallow.lock"
            lock.parent.mkdir()
            attempts = []

            def fetch(*args, **kwargs):
                self.assertFalse(lock.exists())
                attempts.append(args)
                if len(attempts) == 1:
                    lock.touch()
                    raise TimeoutError()

            with patch("corsi.harness.jiuwenswarm.environment._git", side_effect=fetch):
                with redirect_stderr(io.StringIO()):
                    _fetch_source(source, "jiuwenswarm", "https://example.test/repo", "pinned", cancelled=lambda: False)
            self.assertEqual(len(attempts), 2)
            self.assertFalse(lock.exists())

    def test_fetch_preserves_preexisting_lock(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary)
            lock = source / ".git/shallow.lock"
            lock.parent.mkdir()
            lock.touch()
            with patch("corsi.harness.jiuwenswarm.environment._git") as git:
                with self.assertRaisesRegex(RuntimeError, "pre-existing Git shallow lock"):
                    _fetch_source(source, "jiuwenswarm", "https://example.test/repo", "pinned", cancelled=lambda: False)
                git.assert_not_called()
            self.assertTrue(lock.exists())


class AgentDeliveryTests(unittest.TestCase):
    def cli(self, *arguments):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = main(list(arguments))
        return code, stdout.getvalue(), stderr.getvalue()

    def test_missing_backend_is_an_offline_diagnostic(self):
        code, output, _ = self.cli("agent", "check", "--backend", "jiuwenswarm", "--format", "json")
        self.assertEqual(code, 1)
        self.assertIn("managed --environment", " ".join(json.loads(output)["issues"]))

    def test_pypi_spec_reads_from_upstream_manifest(self):
        from corsi.harness.assets import asset

        manifest = json.loads(asset("jiuwen-upstream").read_text(encoding="utf-8"))
        self.assertEqual(PYPI_PACKAGE, manifest["package"])
        self.assertEqual(PYPI_VERSION, manifest["version"])
        self.assertEqual(PYPI_SPEC, f"{PYPI_PACKAGE}=={PYPI_VERSION}")

    def _create_fake_venv(self, root, *, python_version="3.12"):
        venv = root / "venv"
        binaries = venv / "bin"
        binaries.mkdir(parents=True, exist_ok=True)
        for name in REQUIRED_EXECUTABLES:
            executable = binaries / name
            executable.touch()
            executable.chmod(0o755)
        source_dir = venv / f"lib/python{python_version}/site-packages/jiuwenswarm"
        source_dir.mkdir(parents=True, exist_ok=True)
        openjiuwen_dir = venv / f"lib/python{python_version}/site-packages/openjiuwen"
        openjiuwen_dir.mkdir(parents=True, exist_ok=True)
        return binaries / "python", source_dir, openjiuwen_dir

    def _fake_probe(
        self, source_dir, openjiuwen_dir, *, python_version="3.12", version=PYPI_VERSION, openjiuwen="0.1.23.post1"
    ):
        major, minor = (int(part) for part in python_version.split("."))
        return dict(
            python=[major, minor],
            packages={PYPI_PACKAGE: version, "openjiuwen": openjiuwen},
            origins={
                "jiuwenswarm": str(source_dir / "__init__.py"),
                "openjiuwen": str(openjiuwen_dir / "__init__.py"),
            },
        )

    def test_backend_metadata_loads_without_probe_and_rejects_redirected_interpreter(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            py_ver = f"{sys.version_info[0]}.{sys.version_info[1]}"
            interpreter, source_dir, _ = self._create_fake_venv(root, python_version=py_ver)
            data = dict(
                inputs=_inputs(),
                backend="jiuwenswarm",
                packages={PYPI_PACKAGE: PYPI_VERSION, "openjiuwen": "0.1.23.post1"},
                python_executable=str(interpreter),
                source_dir=str(source_dir),
            )
            metadata = root / "backend.json"
            metadata.write_text(json.dumps(data))
            with patch(
                "corsi.harness.jiuwenswarm.environment._probe",
                side_effect=AssertionError("probe started"),
            ):
                self.assertEqual(load_environment(root), data)
                metadata.write_text(json.dumps(dict(data, python_executable="/another/python")))
                with self.assertRaisesRegex(ValueError, "paths changed"):
                    load_environment(root)
                metadata.write_text(json.dumps(dict(data, inputs=_source_inputs())))
                with self.assertRaisesRegex(ValueError, "Backend definition changed"):
                    load_environment(root)
                metadata.write_text(json.dumps(dict(data, source_dir=str(root / "sources/jiuwenswarm"))))
                with self.assertRaisesRegex(ValueError, "paths changed"):
                    load_environment(root)
                metadata.write_text(json.dumps(data))
                (root / "venv/bin/jiuwenswarm-acp").unlink()
                with self.assertRaisesRegex(ValueError, "executables are missing"):
                    load_environment(root)

    def test_setup_environment_installs_pypi_package_without_git_and_reuses_metadata(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve() / "managed"
            py_ver = f"{sys.version_info[0]}.{sys.version_info[1]}"
            commands = []
            source_dir = root / f"venv/lib/python{py_ver}/site-packages/jiuwenswarm"
            openjiuwen_dir = root / f"venv/lib/python{py_ver}/site-packages/openjiuwen"

            def fake_run(cmd, **_kwargs):
                commands.append([str(part) for part in cmd])
                if cmd[:2] == ["uv", "venv"]:
                    self._create_fake_venv(root, python_version=py_ver)
                return ""

            probe = self._fake_probe(source_dir, openjiuwen_dir, python_version=py_ver)
            with (
                patch("corsi.harness.jiuwenswarm.environment.sys.platform", "darwin"),
                patch("corsi.harness.jiuwenswarm.environment.shutil.which", return_value="/usr/bin/uv"),
                patch("corsi.harness.jiuwenswarm.environment.run_supervised", side_effect=fake_run),
                patch("corsi.harness.jiuwenswarm.environment._probe", return_value=probe),
            ):
                created = setup_environment(root, source_cache=root.parent / "wheels", offline=True)
                reused = setup_environment(root)

            self.assertFalse(created["reused"])
            self.assertTrue(reused["reused"])
            self.assertTrue(created["ready"])
            self.assertEqual(created["package"], PYPI_PACKAGE)
            self.assertEqual(created["version"], PYPI_VERSION)
            self.assertEqual(created["source_dir"], str(source_dir))
            self.assertFalse(any(cmd[0] == "git" for cmd in commands))
            install_cmds = [cmd for cmd in commands if cmd[:3] == ["uv", "pip", "install"]]
            self.assertEqual(len(install_cmds), 1)
            self.assertIn("--offline", install_cmds[0])
            self.assertIn("--find-links", install_cmds[0])
            self.assertIn(PYPI_SPEC, install_cmds[0])

    def test_setup_environment_platform_and_python_guards(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            with (
                patch("corsi.harness.jiuwenswarm.environment.sys.platform", "win32"),
                patch("corsi.harness.jiuwenswarm.environment.shutil.which", return_value="/usr/bin/uv"),
            ):
                with self.assertRaisesRegex(ValueError, "Linux or macOS"):
                    setup_environment(root / "win")
            for bad_version in ((3, 10, 12), (3, 14, 0)):
                with (
                    patch("corsi.harness.jiuwenswarm.environment.sys.platform", "linux"),
                    patch("corsi.harness.jiuwenswarm.environment.sys.version_info", bad_version),
                    patch("corsi.harness.jiuwenswarm.environment.shutil.which", return_value="/usr/bin/uv"),
                ):
                    with self.assertRaisesRegex(ValueError, "Python 3.11–3.13"):
                        setup_environment(root / f"py-{bad_version[1]}")
            with (
                patch("corsi.harness.jiuwenswarm.environment.sys.platform", "linux"),
                patch("corsi.harness.jiuwenswarm.environment.shutil.which", return_value=None),
            ):
                with self.assertRaisesRegex(ValueError, "requires uv"):
                    setup_environment(root / "no-uv")
            for platform_name in ("linux", "darwin"):
                for good_version in ((3, 11, 8), (3, 12, 4), (3, 13, 1)):
                    py_ver = f"{good_version[0]}.{good_version[1]}"
                    env_root = root / f"{platform_name}-{py_ver}"
                    source_dir = env_root / f"venv/lib/python{py_ver}/site-packages/jiuwenswarm"
                    openjiuwen_dir = env_root / f"venv/lib/python{py_ver}/site-packages/openjiuwen"
                    probe = self._fake_probe(source_dir, openjiuwen_dir, python_version=py_ver)

                    def make_run(target_root, target_py):
                        def fake_run(cmd, **_kwargs):
                            if cmd[:2] == ["uv", "venv"]:
                                self._create_fake_venv(target_root, python_version=target_py)
                            return ""

                        return fake_run

                    with (
                        patch("corsi.harness.jiuwenswarm.environment.sys.platform", platform_name),
                        patch("corsi.harness.jiuwenswarm.environment.sys.version_info", good_version),
                        patch("corsi.harness.jiuwenswarm.environment.shutil.which", return_value="/usr/bin/uv"),
                        patch(
                            "corsi.harness.jiuwenswarm.environment.run_supervised",
                            side_effect=make_run(env_root, py_ver),
                        ),
                        patch("corsi.harness.jiuwenswarm.environment._probe", return_value=probe),
                    ):
                        result = setup_environment(env_root)
                    self.assertTrue(result["ready"])

    def test_check_environment_rejects_drifted_packages_and_origins(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            py_ver = f"{sys.version_info[0]}.{sys.version_info[1]}"
            interpreter, source_dir, openjiuwen_dir = self._create_fake_venv(root, python_version=py_ver)
            data = dict(
                inputs=_inputs(),
                backend="jiuwenswarm",
                packages={PYPI_PACKAGE: PYPI_VERSION, "openjiuwen": "0.1.23.post1"},
                python_executable=str(interpreter),
                source_dir=str(source_dir),
            )
            (root / "backend.json").write_text(json.dumps(data))
            with patch("corsi.harness.jiuwenswarm.environment.run_supervised", return_value=""):
                with patch(
                    "corsi.harness.jiuwenswarm.environment._probe",
                    return_value=self._fake_probe(source_dir, openjiuwen_dir, python_version=py_ver, version="0.2.3"),
                ):
                    with self.assertRaisesRegex(ValueError, "pinned release"):
                        check_environment(root)
                with patch(
                    "corsi.harness.jiuwenswarm.environment._probe",
                    return_value=self._fake_probe(
                        source_dir, openjiuwen_dir, python_version=py_ver, openjiuwen="0.1.16"
                    ),
                ):
                    with self.assertRaisesRegex(ValueError, "openjiuwen"):
                        check_environment(root)
                outside = root.parent / "outside/jiuwenswarm"
                with patch(
                    "corsi.harness.jiuwenswarm.environment._probe",
                    return_value=self._fake_probe(outside, openjiuwen_dir, python_version=py_ver),
                ):
                    with self.assertRaisesRegex(ValueError, "origin changed: jiuwenswarm"):
                        check_environment(root)

    def test_backend_probe_ignores_runner_pythonpath(self):
        from corsi.harness.jiuwenswarm.environment import _probe

        with tempfile.TemporaryDirectory() as temporary:
            metadata = Path(temporary) / "corsi_foreign_test-1.0.dist-info"
            metadata.mkdir()
            (metadata / "METADATA").write_text("Name: corsi-foreign-test\nVersion: 1.0\n")
            with patch.dict(os.environ, PYTHONPATH=temporary):
                observed = _probe(sys.executable)
            self.assertNotIn("corsi-foreign-test", observed["packages"])


class AsyncManagedBackendTests(unittest.IsolatedAsyncioTestCase):
    async def test_managed_preflight_completes_before_credentials_are_read(self):
        from corsi.adapters.worker.client import AgentClient
        from corsi.harness.jiuwenswarm.environment import _probe

        with tempfile.TemporaryDirectory() as temporary:
            client = AgentClient(
                backend="jiuwenswarm",
                environment=temporary,
                source_dir=temporary,
                python_executable=sys.executable,
            )

            def preflight(directory):
                self.assertEqual(_probe(sys.executable)["python"], list(sys.version_info[:2]))
                return client.config

            with (
                patch(
                    "corsi.harness.jiuwenswarm.environment.check_environment", side_effect=preflight
                ) as check_environment,
                patch.dict(os.environ, OPENAI_API_KEY=""),
            ):
                with self.assertRaisesRegex(ValueError, "api_key_env"):
                    await client.invoke(instruction="no model call")
            check_environment.assert_called_once_with(client.config["environment"])


if __name__ == "__main__":
    unittest.main()
