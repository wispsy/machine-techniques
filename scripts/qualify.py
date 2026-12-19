"""Exercise the installed wheel and source distribution and record their identities."""

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

_ROOT = Path(__file__).resolve().parents[1]


def run(*command: str, directory: Path) -> None:
    subprocess.run(command, cwd=directory, check=True)


def qualify(artifact: Path) -> None:
    with TemporaryDirectory(prefix="machine-techniques-") as temporary:
        directory = Path(temporary)
        environment = directory / "environment"
        scripts = environment / ("Scripts" if sys.platform == "win32" else "bin")
        python = scripts / ("python.exe" if sys.platform == "win32" else "python")
        cli = scripts / (
            "machine-techniques.exe"
            if sys.platform == "win32"
            else "machine-techniques"
        )
        run(
            "uv",
            "venv",
            "--python",
            sys.executable,
            str(environment),
            directory=directory,
        )
        run(
            "uv",
            "pip",
            "install",
            "--python",
            str(python),
            str(artifact),
            directory=directory,
        )
        run("uv", "pip", "check", "--python", str(python), directory=directory)
        run(
            str(python),
            "-m",
            "unittest",
            "discover",
            "-s",
            str(_ROOT / "tests"),
            directory=directory,
        )
        output = subprocess.check_output(
            [cli, "run", 'Find 5 in "2 5 5 8".'], cwd=directory, text=True
        )
        if json.loads(output) != 1:
            raise SystemExit(
                f"Unexpected installed CLI output from {artifact.name}: {output!r}"
            )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    records = []
    for suffix in ("*.whl", "*.tar.gz"):
        files = list(args.directory.resolve().glob(suffix))
        if len(files) != 1:
            raise SystemExit(f"Expected exactly one {suffix} in {args.directory}")
        (artifact,) = files
        qualify(artifact)
        with artifact.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        records.append(
            {
                "filename": artifact.name,
                "bytes": artifact.stat().st_size,
                "sha256": digest,
            }
        )
    args.receipt.write_text(
        json.dumps({"artifacts": records}, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
