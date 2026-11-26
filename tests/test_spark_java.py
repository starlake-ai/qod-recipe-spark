"""Spark's JDK detection, including the macOS path (/usr/libexec/java_home)."""

import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _fake_jdk(path: Path, version: str) -> Path:
    (path / "bin").mkdir(parents=True)
    java = path / "bin" / "java"
    java.write_text(f'#!/usr/bin/env bash\necho \'openjdk version "{version}" 2026-01-01\' >&2\n')
    java.chmod(0o755)
    return path


def _path_without_java(*front):
    """PATH with the given dirs first, then a shim dir holding only the tools
    the function needs, so no system java can be found."""
    import shutil
    shim = Path(front[0]).parent.parent / "shim"
    shim.mkdir(exist_ok=True)
    for tool in ("bash", "sed", "head", "dirname", "uname", "env", "tr", "seq"):
        found = shutil.which(tool)
        if found and not (shim / tool).exists():
            (shim / tool).symlink_to(found)
    return os.pathsep.join([*map(str, front), str(shim)])


def _spark_java_home(env):
    script = ('set -euo pipefail; source lib/recipe.sh; '
              'eval "$(sed -n "/^java_major() {/,/^}/p;/^spark_java_home() {/,/^}/p" run.sh)"; '
              'spark_java_home')
    return subprocess.run([shutil.which("bash"), "-c", script], cwd=ROOT, env=env, capture_output=True, text=True)


def test_macos_uses_java_home_tool(tmp_path):
    jdk21 = _fake_jdk(tmp_path / "jdk21", "21.0.4")
    java25 = _fake_jdk(tmp_path / "path-java", "25.0.1")
    tool = tmp_path / "java_home"
    tool.write_text(f'#!/usr/bin/env bash\n[ "$2" = 21 ] && echo {jdk21} && exit 0\nexit 1\n')
    tool.chmod(0o755)
    env = {k: v for k, v in os.environ.items() if k != "JAVA_HOME"}
    env.update(RECIPE_OS="Darwin", JAVA_HOME_TOOL=str(tool), PATH=_path_without_java(java25 / "bin"))
    r = _spark_java_home(env)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == str(jdk21)


def test_refuses_without_supported_jdk(tmp_path):
    java25 = _fake_jdk(tmp_path / "path-java", "25.0.1")
    env = {k: v for k, v in os.environ.items() if k != "JAVA_HOME"}
    env.update(RECIPE_OS="Linux", PATH=_path_without_java(java25 / "bin"))
    assert _spark_java_home(env).returncode != 0
