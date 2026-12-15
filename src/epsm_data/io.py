"""Reading and writing files for epsm_data.

This module opens files and decodes or encodes their formats. The domain
modules decide what the contents mean and call these functions. Packaged
data is read from ``epsm_data.datasets``; a caller's own copy is read from a
path. JSON is always read and written as UTF-8.

Examples
--------
>>> from epsm_data.io import read_dataset_json
>>> read_dataset_json("renovation", "packages.json")["schema_version"]
1
"""

from __future__ import annotations

import gzip
import json
import os
import tempfile
from importlib.resources import files
from pathlib import Path

__all__ = [
    "dataset_file",
    "read_bytes",
    "read_dataset_json",
    "read_json",
    "write_bytes",
    "write_json",
    "write_text_atomic",
]


def dataset_file(folder, name):
    """Return the packaged file ``epsm_data/datasets/<folder>/<name>``.

    Parameters
    ----------
    folder : str
        Dataset folder, such as ``"renovation"`` or ``"lifecycle"``.
    name : str
        File name inside that folder.

    Returns
    -------
    importlib.resources.abc.Traversable
        The packaged file; it is not opened here.
    """
    return files(f"epsm_data.datasets.{folder}").joinpath(name)


def _source(source):
    return Path(source) if isinstance(source, (str, os.PathLike)) else source


def read_bytes(source):
    """Return the bytes of a file path or packaged file."""
    return _source(source).read_bytes()


def read_json(source, **options):
    """Decode a UTF-8 JSON file.

    Parameters
    ----------
    source : path-like or Traversable
        A file path or a packaged file from :func:`dataset_file`.
    **options
        Passed to :func:`json.loads`, for example ``object_pairs_hook``.

    Returns
    -------
    object
        The decoded JSON value.
    """
    return json.loads(_source(source).read_text(encoding="utf-8"), **options)


def read_dataset_json(folder, name, path=None, **options):
    """Decode the packaged ``<folder>/<name>``, or the caller's copy at ``path``.

    Parameters
    ----------
    folder, name : str
        The packaged file, as for :func:`dataset_file`.
    path : path-like, optional
        A file to read instead of the packaged one.
    **options
        Passed to :func:`json.loads`.

    Returns
    -------
    object
        The decoded JSON value.
    """
    return read_json(dataset_file(folder, name) if path is None else path, **options)


def write_json(path, value, *, indent=2):
    """Write ``value`` as indented JSON with a final newline, and return the path."""
    path = Path(path)
    path.write_text(json.dumps(value, indent=indent) + "\n", encoding="utf-8")
    return path


def write_bytes(path, raw, *, compress=None):
    """Write bytes, creating parent folders; gzip them when the name ends in ``.gz``.

    Parameters
    ----------
    path : path-like
        Target file.
    raw : bytes
        Content to write.
    compress : bool, optional
        Gzip the content (with a fixed timestamp, so output is reproducible).
        By default, compress when the file name ends in ``.gz``.

    Returns
    -------
    pathlib.Path
        The file written.
    """
    path = Path(path)
    if compress is None:
        compress = path.name.endswith(".gz")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip.compress(raw, mtime=0) if compress else raw)
    return path


def write_text_atomic(path, text, *, overwrite=False):
    """Write UTF-8 text through a temporary file in the same folder.

    Readers never see a half-written file. Without ``overwrite`` the file is
    linked into place, so an existing file is never replaced, even by a
    concurrent writer.

    Parameters
    ----------
    path : path-like
        Target file.
    text : str
        Content to write.
    overwrite : bool, default False
        Replace an existing file.

    Returns
    -------
    pathlib.Path
        The file written.

    Raises
    ------
    FileExistsError
        If ``path`` exists and ``overwrite`` is False.
    """
    path = Path(path)
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            stream.write(text)
        if overwrite:
            os.replace(temporary, path)
        else:
            os.link(temporary, path)
            os.unlink(temporary)
    except BaseException:
        if os.path.exists(temporary):
            os.unlink(temporary)
        raise
    return path
