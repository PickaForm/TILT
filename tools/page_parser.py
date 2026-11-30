"""Interpret page numbers in the source site's scan filenames."""

import re
import unicodedata
from pathlib import Path


def simplify(value):
    value = unicodedata.normalize("NFKD", value)
    return "".join(character for character in value if not unicodedata.combining(character)).lower()


def page_numbers(filename):
    stem = simplify(Path(filename).stem)
    dual = re.search(r"pages?\s*0*(\d{1,4})\s*(?:et|and|&|\+)\s*(?:pages?\s*)?0*(\d{1,4})", stem)
    if dual:
        return [int(dual.group(1)), int(dual.group(2))]
    dual = re.search(r"pages?\s*0*(\d{1,4})\s*[-/]\s*0*(\d{1,4})(?!\d)", stem)
    if dual and int(dual.group(2)) == int(dual.group(1)) + 1:
        return [int(dual.group(1)), int(dual.group(2))]
    dual = re.search(r"(?:^|[\s_-])0*(\d{1,3})\s*(?:et|and|&|\+)\s*0*(\d{1,3})(?!\d)", stem)
    if dual and int(dual.group(2)) == int(dual.group(1)) + 1:
        return [int(dual.group(1)), int(dual.group(2))]
    explicit = re.search(r"pages?\s*0*(\d{1,4})", stem)
    if explicit:
        return [int(explicit.group(1))]
    short = re.search(r"(?:^|[\s_-])p\s*0*(\d{1,4})(?!\d)", stem)
    if short:
        return [int(short.group(1))]
    before_year = re.search(r"(?:^|[\s_-])0*(\d{1,3})\s*\([^)]*(?:19|20)\d{2}\)\s*$", stem)
    if before_year:
        return [int(before_year.group(1))]
    trailing = re.search(r"0*(\d{1,4})\s*$", stem)
    if trailing:
        return [int(trailing.group(1))]
    return []
