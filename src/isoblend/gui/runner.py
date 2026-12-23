"""Run ``isoblend render`` as a subprocess and stream its output."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, QProcessEnvironment, Signal

FRAME_RE = re.compile(r"\[isoblend\] frame (\d+)/(\d+) rendered")
RUN_DIR_RE = re.compile(r"\[isoblend\] run folder: (.+)$")
DONE_RE = re.compile(r"\[isoblend\] done: (.+)$")


class RenderRunner(QObject):
    line = Signal(str)
    progress = Signal(int, int)          # frame, total
    frame_written = Signal(str)          # png path
    finished = Signal(int, str)          # exit code, result path

    def __init__(self, parent=None):
        super().__init__(parent)
        self.proc: QProcess | None = None
        self.run_dir: Path | None = None
        self.result = ""
        self._buf = ""

    @property
    def running(self) -> bool:
        return self.proc is not None and self.proc.state() != QProcess.NotRunning

    def start(self, config_path: Path, quick: bool = False, blender: str | None = None) -> None:
        if self.running:
            return
        self.run_dir, self.result, self._buf = None, "", ""
        proc = QProcess(self)
        env = QProcessEnvironment.systemEnvironment()
        env.insert("PYTHONUNBUFFERED", "1")
        env.insert("PYTHONIOENCODING", "utf-8")
        proc.setProcessEnvironment(env)
        proc.setProcessChannelMode(QProcess.MergedChannels)
        proc.readyReadStandardOutput.connect(self._read)
        proc.finished.connect(self._done)
        args = ["-m", "isoblend.cli", "render", str(config_path)]
        if quick:
            args.append("--quick")
        if blender:
            args += ["--blender", blender]
        self.proc = proc
        proc.start(sys.executable, args)

    def cancel(self) -> None:
        if not self.running:
            return
        if self.run_dir is not None:
            abort = self.run_dir / ".exchange" / "abort"
            try:
                abort.parent.mkdir(parents=True, exist_ok=True)
                abort.write_text("cancelled from the GUI", encoding="utf-8")
            except OSError:
                pass
        pid = self.proc.processId()
        if sys.platform.startswith("win"):
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        else:
            self.proc.kill()

    def _read(self) -> None:
        self._buf += bytes(self.proc.readAllStandardOutput()).decode("utf-8", errors="replace")
        *lines, self._buf = self._buf.split("\n")
        for ln in lines:
            ln = ln.rstrip("\r")
            self.line.emit(ln)
            if m := RUN_DIR_RE.search(ln):
                self.run_dir = Path(m.group(1).strip())
            elif m := FRAME_RE.search(ln):
                k, n = int(m.group(1)), int(m.group(2))
                self.progress.emit(k, n)
                if self.run_dir is not None:
                    self.frame_written.emit(str(self.run_dir / f"frame_{k - 1:04d}.png"))
            elif m := DONE_RE.search(ln):
                self.result = m.group(1).strip()

    def _done(self, code: int, _status) -> None:
        if self.proc is not None:
            self._read()
            if self._buf:
                self.line.emit(self._buf)
                self._buf = ""
        self.proc = None
        self.finished.emit(code, self.result)
