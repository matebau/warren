"""Keep source-checkout invocation compatible with the packaged finance module."""

from importlib.util import spec_from_file_location
from pathlib import Path
from sys import modules

_directory = Path(__file__).resolve().parents[1] / "extension" / "src" / __name__
_spec = spec_from_file_location(__name__, _directory / "__init__.py",
                               submodule_search_locations=[str(_directory)])
if _spec is None or _spec.loader is None:
    raise ImportError(f"Could not load the packaged {__name__} module")
__file__ = str(_directory / "__init__.py")
__path__ = [str(_directory)]
__spec__ = _spec
_spec.loader.exec_module(modules[__name__])
