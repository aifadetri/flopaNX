"""Build both offline distributions in the specified output directory."""

import hashlib
import os
import subprocess
import sys
import zipfile
from pathlib import Path

src = Path(__file__).resolve().parent
out = Path(sys.argv[1]).resolve()
out.mkdir(parents=True, exist_ok=True)
os.chdir(src)
os.environ["CGO_ENABLED"] = "0"


def go(*args, **env):
    return subprocess.check_output(
        ["go", *args], env=dict(os.environ, **env), text=True
    )


go("generate")
print(go("mod", "verify").strip())
print(go("test", "-count=1", "./...").strip())
notice = ["Go\n" + (Path(go("env", "GOROOT").strip()) / "LICENSE").read_text()]
for line in go(
    "list",
    "-m",
    "-f",
    "{{if not .Main}}{{.Path}} {{.Version}} {{.Dir}}{{end}}",
    "github.com/sergeymakinen/go-crypt",
    "golang.org/x/sys",
    "golang.org/x/term",
).splitlines():
    name, version, path = line.split(" ", 2)
    notice.append(f"{name} {version}\n" + (Path(path) / "LICENSE").read_text())
checks = []
for system, launcher in [("Windows", "Setup.cmd"), ("Linux", "Setup.sh")]:
    folder = out / ("flopaNX-Owner-" + system)
    folder.mkdir(exist_ok=True)
    files = [folder / x for x in (launcher, "README.md", "NOTICES.txt")]
    data = (src.parent / launcher).read_bytes().replace(b"\r\n", b"\n")
    files[0].write_bytes(data.replace(b"\n", b"\r\n") if system == "Windows" else data)
    files[0].chmod(0o755)
    files[1].write_bytes((src / "README.md").read_bytes())
    files[2].write_text("\n\n".join(notice), encoding="utf-8")
    for arch, suffix in [("amd64", "x64"), ("arm64", "arm64")]:
        exe = folder / (
            "flopaNX-Owner-" + suffix + (".exe" if system == "Windows" else "")
        )
        print("Building", exe.name, flush=True)
        go(
            "build",
            "-mod=readonly",
            "-buildvcs=false",
            "-trimpath",
            "-ldflags=-s -w",
            "-o",
            str(exe),
            ".",
            GOOS=system.lower(),
            GOARCH=arch,
        )
        files.append(exe)
    archive = folder.with_suffix(".zip")
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for path in files:
            z.write(path, path.relative_to(out))
    checks.append(
        hashlib.file_digest(archive.open("rb"), "sha256").hexdigest()
        + "  "
        + archive.name
    )
(out / "SHA256SUMS").write_text("\n".join(checks) + "\n", encoding="ascii")
