"""Base module for all phases."""
import json, logging, time
from abc import ABC, abstractmethod
from pathlib import Path
from datetime import datetime


class Base(ABC):
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.out = Path(cfg['paths']['output_dir'])
        self.log_dir = Path(cfg['paths']['log_dir'])
        self.out.mkdir(parents=True, exist_ok=True)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.phase = 0
        self.name = "base"
        self._count = 0
        self._t0 = None
        self.logger = self._logger()

    def _logger(self):
        lg = logging.getLogger(f"p{self.phase}")
        lg.setLevel(logging.DEBUG)
        if not lg.handlers:
            fh = logging.FileHandler(self.log_dir / "run.log")
            fh.setFormatter(logging.Formatter('[%(asctime)s][%(name)s] %(message)s'))
            lg.addHandler(fh)
        return lg

    def read(self, fname: str) -> list:
        for base in [self.out, Path("./input")]:
            p = base / fname
            if p.exists():
                return [l.strip() for l in p.read_text().splitlines() if l.strip() and not l.startswith('#')]
        raise FileNotFoundError(fname)

    def write(self, fname: str, data, fmt="text"):
        p = self.out / fname
        if fmt == "json":
            p.write_text(json.dumps(data, indent=2))
        else:
            p.write_text('\n'.join(str(x) for x in (data if isinstance(data, list) else [data])))

    def status(self, s="ok") -> dict:
        elapsed = round(time.time() - self._t0, 2) if self._t0 else 0
        return {"phase": self.phase, "name": self.name, "status": s,
                "records": self._count, "time": f"{elapsed}s",
                "ts": datetime.now().isoformat()}

    def run(self) -> dict:
        self._t0 = time.time()
        try:
            self.execute()
            return self.status("ok")
        except FileNotFoundError as e:
            self.logger.warning(f"skip: {e}")
            return self.status("skip")
        except Exception as e:
            self.logger.error(f"fail: {e}", exc_info=True)
            return self.status("fail")

    @abstractmethod
    def execute(self): pass
