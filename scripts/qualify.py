"""Exercise the installed wheel and source distribution and record their identities."""

import argparse
import hashlib
import json
import subprocess
import sys
import tomllib
from pathlib import Path
from tempfile import TemporaryDirectory
from venv import EnvBuilder

_ROOT = Path(__file__).resolve().parents[1]
_SPEC_REQUIREMENTS = tomllib.loads((_ROOT / "pyproject.toml").read_text(encoding="utf-8"))[
    "dependency-groups"
]["spec"]


def run(*command: str, directory: Path) -> None:
    subprocess.run(command, cwd=directory, check=True)


def qualify(artifact: Path, *, with_engl: bool) -> None:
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
        EnvBuilder(with_pip=True).create(environment)
        requirement = (
            f"machine-techniques[engl] @ {artifact.as_uri()}"
            if with_engl
            else str(artifact)
        )
        run(
            str(python),
            "-m",
            "pip",
            "--disable-pip-version-check",
            "install",
            requirement,
            directory=directory,
        )
        run(str(python), "-m", "pip", "check", directory=directory)
        if with_engl:
            run(
                str(python), "-c", "import machine_techniques.engl", directory=directory
            )
        output = subprocess.check_output(
            [cli, "run", 'Find 5 in "2 5 5 8".'], cwd=directory, text=True
        )
        if json.loads(output) != 1:
            raise SystemExit(
                f"Unexpected installed CLI output from {artifact.name}: {output!r}"
            )
        run(
            str(python),
            "-m",
            "pip",
            "--disable-pip-version-check",
            "install",
            *_SPEC_REQUIREMENTS,
            directory=directory,
        )
        run(
            str(python),
            "-m",
            "unittest",
            "discover",
            "-s",
            str(_ROOT / "tests"),
            directory=directory,
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument(
        "--with-engl", action="store_true", help="install and exercise the Engl extra"
    )
    args = parser.parse_args()
    if args.with_engl and sys.version_info < (3, 14):
        parser.error("--with-engl requires Python 3.14+")
    records = []
    for suffix in ("*.whl", "*.tar.gz"):
        files = list(args.directory.resolve().glob(suffix))
        if len(files) != 1:
            raise SystemExit(f"Expected exactly one {suffix} in {args.directory}")
        (artifact,) = files
        qualify(artifact, with_engl=args.with_engl)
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
