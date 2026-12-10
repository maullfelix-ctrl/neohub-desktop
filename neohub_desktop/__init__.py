"""NeoHub for NeonMidi: Felix's laptop app for the TV."""
try:
    from ._build import BUILD           # written by the GitHub build (the run number)
except ImportError:
    BUILD = 0

__version__ = f"1.{BUILD}"
