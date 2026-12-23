"""Level of the Piracicaba river 6 and 12 hours ahead. An experiment, not an official warning."""

from riopiracicaba.live import forecast, local_now, snapshot
from riopiracicaba.model import Model
from riopiracicaba.sources import SourceError

__all__ = ["Model", "SourceError", "forecast", "local_now", "snapshot"]
__version__ = "0.2.0"
