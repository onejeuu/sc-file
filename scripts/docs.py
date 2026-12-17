"""Maintain and preview the public documentation."""

import argparse
import subprocess
import sys
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs" / "public"
BUILD = ROOT / "docs" / "_build"


def run(*args: str) -> None:
    subprocess.run([sys.executable, *args], cwd=ROOT, check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", nargs="?", choices=("install", "serve", "build", "translate"))
    command = parser.parse_args().command

    match command:
        case None:
            parser.print_help()

        case "install":
            run("-m", "pip", "install", "-e", ".", "--group", "docs")

        case "build":
            for language in ("en", "ru"):
                run("-m", "sphinx", "-b", "html", "-D", f"language={language}", str(SOURCE), str(BUILD / language))

        case "translate":
            run("-m", "sphinx", "-b", "gettext", str(SOURCE), str(BUILD / "gettext"))
            run("-m", "sphinx_intl", "update", "-p", str(BUILD / "gettext"), "-l", "ru", "-d", str(SOURCE / "locale"))

        case "serve":
            processes = []
            try:
                for language, port in (("en", "8000"), ("ru", "8001")):
                    print(f"{language}: http://127.0.0.1:{port}", flush=True)
                    processes.append(
                        subprocess.Popen(
                            [
                                sys.executable,
                                "-m",
                                "sphinx_autobuild",
                                "--host",
                                "127.0.0.1",
                                "--port",
                                port,
                                "--watch",
                                str(SOURCE / "locale"),
                                "-D",
                                f"language={language}",
                                str(SOURCE),
                                str(BUILD / language),
                            ],
                            cwd=ROOT,
                        )
                    )

                while all(process.poll() is None for process in processes):
                    time.sleep(0.2)

                raise SystemExit(next((p.returncode for p in processes if p.returncode), 0))

            except KeyboardInterrupt:
                pass

            finally:
                for process in processes:
                    if process.poll() is None:
                        process.terminate()

                for process in processes:
                    process.wait()


if __name__ == "__main__":
    main()
