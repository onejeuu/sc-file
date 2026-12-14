from pathlib import Path

from scfile import __author__ as AUTHOR
from scfile import __version__ as SEMVER


# Project

project = "scfile"
copyright = "%Y"
author = AUTHOR
version = SEMVER


# General

extensions = [
    "sphinx.ext.autodoc",
    "sphinx.ext.napoleon",
    "sphinx.ext.viewcode",
    "sphinx.ext.intersphinx",
    "sphinx_autodoc_typehints",
]

rst_epilog = (Path(__file__).parent / "_references.inc").read_text(encoding="utf-8")


# Localization

language = "en"
locale_dirs = ["locale"]
gettext_compact = False
gettext_location = False


# HTML

html_title = f"{project} {version}"
html_theme = "sphinx_book_theme"
html_static_path = ["assets"]
html_css_files = ["style.css"]


# API Reference

autodoc_member_order = "bysource"
add_module_names = False
