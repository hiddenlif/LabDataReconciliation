"""Build, install and exercise the wheel outside the checkout."""

import os
import subprocess
import sys
import venv
from pathlib import Path
from tempfile import TemporaryDirectory


def main():
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "wheel",
                "--no-deps",
                "--wheel-dir",
                root,
                ".",
            ],
            check=True,
        )
        (wheel,) = root.glob("*.whl")
        env = root / "venv"
        venv.EnvBuilder(with_pip=True).create(env)
        scripts = env / ("Scripts" if os.name == "nt" else "bin")
        python = scripts / ("python.exe" if os.name == "nt" else "python")
        cli = scripts / (
            "invoice-reconcile.exe" if os.name == "nt" else "invoice-reconcile"
        )
        subprocess.run(
            [python, "-I", "-m", "pip", "install", "--no-index", wheel],
            cwd=root,
            check=True,
        )

        def invoke(*args):
            return subprocess.check_output(
                [cli, *args],
                cwd=root,
                text=True,
                env={k: v for k, v in os.environ.items() if k != "PYTHONPATH"},
            )

        invoke("generate", "inputs")
        invoke("run", "inputs", "output", "--policy", "review")
        invoke("verify", "inputs", "output", "--policy", "review")
        import json

        trace = json.loads(invoke("trace", "output", "INV-000004"))
        if trace["reason"] != "invalid_history_ignored" or len(trace["lineage"]) != 4:
            raise ValueError("Unexpected example decision")
        print("Wheel replay passed", wheel.name)


if __name__ == "__main__":
    main()
